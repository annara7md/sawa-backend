"""Wallet domain models.

Design decisions:
- Wallet scope: per user + currency (not per channel)
  Rationale: A user's wallet balance should be usable across all channels
  that support the same currency. This provides better UX and aligns with
  how real stored-value accounts work. Channel-specific restrictions can
  be enforced at the business logic layer if needed.

- Balance calculation: Maintained as a denormalized field with transactional
  consistency. All balance mutations go through service layer with proper
  locking to prevent race conditions.

- Audit trail: Immutable WalletEntry records provide complete ledger history.
  Balance can be reconstructed from entries if needed for verification.
"""

import uuid
from decimal import Decimal

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models
from django.db.models import JSONField, Q
from django.utils import timezone

from ..app.models import App
from ..core.db.fields import MoneyField
from ..core.models import ModelWithMetadata
from ..core.utils.json_serializer import CustomJsonEncoder
from ..permission.enums import PaymentPermissions
from . import WalletEvents, WalletTopUpStatus


class WalletQueryset(models.QuerySet):
    """Custom queryset for Wallet."""

    def for_user_and_currency(self, user, currency):
        """Get wallet for specific user and currency."""
        return self.filter(user=user, currency=currency)


WalletManager = models.Manager.from_queryset(WalletQueryset)


class Wallet(ModelWithMetadata):
    """Customer wallet for stored-value account.
    
    A wallet belongs to a user and holds balance in a specific currency.
    Balance can be topped up via bank transfer approval flow and spent
    against checkouts/orders.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="wallets",
        db_index=True,
    )
    currency = models.CharField(
        max_length=settings.DEFAULT_CURRENCY_CODE_LENGTH,
    )
    
    # Balance fields - maintained with transactional consistency
    current_balance_amount = models.DecimalField(
        max_digits=settings.DEFAULT_MAX_DIGITS,
        decimal_places=settings.DEFAULT_DECIMAL_PLACES,
        default=Decimal("0.00"),
    )
    current_balance = MoneyField(
        amount_field="current_balance_amount",
        currency_field="currency",
    )
    
    # Reserved balance (held during checkout)
    reserved_balance_amount = models.DecimalField(
        max_digits=settings.DEFAULT_MAX_DIGITS,
        decimal_places=settings.DEFAULT_DECIMAL_PLACES,
        default=Decimal("0.00"),
    )
    reserved_balance = MoneyField(
        amount_field="reserved_balance_amount",
        currency_field="currency",
    )
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Search support
    search_vector = SearchVectorField(blank=True, null=True)
    search_index_dirty = models.BooleanField(default=True)

    objects = WalletManager()

    class Meta(ModelWithMetadata.Meta):
        ordering = ("-created_at",)
        unique_together = [["user", "currency"]]
        permissions = (
            (
                PaymentPermissions.HANDLE_PAYMENTS.codename,
                "Can handle wallet payments.",
            ),
        )
        indexes = [
            models.Index(fields=["user", "currency"]),
            models.Index(fields=["user", "is_active"]),
            GinIndex(name="wallet_tsearch", fields=["search_vector"]),
        ]
        indexes.extend(ModelWithMetadata.Meta.indexes)

    def __str__(self):
        return f"Wallet {self.id} - {self.user.email} ({self.currency})"

    @property
    def spendable_balance(self):
        """Available balance that can be spent (current - reserved)."""
        return self.current_balance - self.reserved_balance

    @property
    def spendable_balance_amount(self):
        """Available balance amount that can be spent."""
        return self.current_balance_amount - self.reserved_balance_amount


class WalletEntry(models.Model):
    """Immutable ledger entry for wallet balance changes.
    
    Every wallet operation creates an entry for full audit trail.
    Entries are never modified or deleted.
    """

    ENTRY_TYPE_CREDIT = "credit"
    ENTRY_TYPE_DEBIT = "debit"
    ENTRY_TYPE_RESERVE = "reserve"
    ENTRY_TYPE_RELEASE = "release"
    ENTRY_TYPE_REFUND = "refund"
    ENTRY_TYPE_ADJUSTMENT = "adjustment"

    ENTRY_TYPE_CHOICES = [
        (ENTRY_TYPE_CREDIT, "Credit"),
        (ENTRY_TYPE_DEBIT, "Debit"),
        (ENTRY_TYPE_RESERVE, "Reserve"),
        (ENTRY_TYPE_RELEASE, "Release"),
        (ENTRY_TYPE_REFUND, "Refund"),
        (ENTRY_TYPE_ADJUSTMENT, "Adjustment"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    wallet = models.ForeignKey(
        Wallet,
        on_delete=models.CASCADE,
        related_name="entries",
        db_index=True,
    )
    
    entry_type = models.CharField(
        max_length=20,
        choices=ENTRY_TYPE_CHOICES,
        db_index=True,
    )
    
    amount_value = models.DecimalField(
        max_digits=settings.DEFAULT_MAX_DIGITS,
        decimal_places=settings.DEFAULT_DECIMAL_PLACES,
    )
    amount = MoneyField(
        amount_field="amount_value",
        currency_field="wallet__currency",
    )
    
    # Balance snapshots after this entry
    balance_after_amount = models.DecimalField(
        max_digits=settings.DEFAULT_MAX_DIGITS,
        decimal_places=settings.DEFAULT_DECIMAL_PLACES,
    )
    reserved_after_amount = models.DecimalField(
        max_digits=settings.DEFAULT_MAX_DIGITS,
        decimal_places=settings.DEFAULT_DECIMAL_PLACES,
        default=Decimal("0.00"),
    )
    
    # Actor information
    created_by_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_by_app = models.ForeignKey(
        App,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    
    # Related objects
    order = models.ForeignKey(
        "order.Order",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="wallet_entries",
    )
    checkout = models.ForeignKey(
        "checkout.Checkout",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="wallet_entries",
    )
    topup_request = models.ForeignKey(
        "WalletTopUpRequest",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="entries",
    )
    
    # Metadata
    reason = models.TextField(blank=True)
    note = models.TextField(blank=True)
    idempotency_key = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text="Unique key to prevent duplicate operations",
    )
    
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=["wallet", "-created_at"]),
            models.Index(fields=["entry_type", "-created_at"]),
            models.Index(fields=["order"]),
            models.Index(fields=["checkout"]),
            models.Index(fields=["idempotency_key"]),
        ]

    def __str__(self):
        return f"{self.entry_type} {self.amount_value} - {self.wallet}"


class WalletTopUpRequest(ModelWithMetadata):
    """Request to top up wallet balance via bank transfer.
    
    Workflow:
    1. Customer creates request with amount and optional bank reference
    2. Staff reviews and approves/rejects
    3. On approval, wallet is credited and entry is created
    4. On rejection, no balance change occurs
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    wallet = models.ForeignKey(
        Wallet,
        on_delete=models.CASCADE,
        related_name="topup_requests",
        db_index=True,
    )
    
    status = models.CharField(
        max_length=20,
        choices=WalletTopUpStatus.CHOICES,
        default=WalletTopUpStatus.PENDING,
        db_index=True,
    )
    
    amount_value = models.DecimalField(
        max_digits=settings.DEFAULT_MAX_DIGITS,
        decimal_places=settings.DEFAULT_DECIMAL_PLACES,
    )
    amount = MoneyField(
        amount_field="amount_value",
        currency_field="wallet__currency",
    )
    
    # Bank transfer details
    bank_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text="External bank transfer reference number",
    )
    transfer_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text="Internal transfer reference",
    )
    
    # Customer note
    customer_note = models.TextField(
        blank=True,
        help_text="Note from customer about this top-up",
    )
    
    # Staff review
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    reviewed_by_app = models.ForeignKey(
        App,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    staff_note = models.TextField(
        blank=True,
        help_text="Internal note from staff reviewer",
    )
    rejection_reason = models.TextField(
        blank=True,
        help_text="Reason for rejection (visible to customer)",
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Search support
    search_vector = SearchVectorField(blank=True, null=True)
    search_index_dirty = models.BooleanField(default=True)

    class Meta(ModelWithMetadata.Meta):
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=["wallet", "-created_at"]),
            models.Index(fields=["status", "-created_at"]),
            models.Index(fields=["wallet", "status"]),
            GinIndex(name="wallet_topup_tsearch", fields=["search_vector"]),
        ]
        indexes.extend(ModelWithMetadata.Meta.indexes)

    def __str__(self):
        return f"TopUp {self.id} - {self.wallet.user.email} - {self.status}"

    def can_be_approved(self):
        """Check if request can be approved."""
        return self.status == WalletTopUpStatus.PENDING

    def can_be_rejected(self):
        """Check if request can be rejected."""
        return self.status == WalletTopUpStatus.PENDING


class WalletEvent(models.Model):
    """Timeline event for wallet activity.
    
    Provides a user-friendly event log separate from the technical ledger entries.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    date = models.DateTimeField(default=timezone.now, editable=False, db_index=True)
    type = models.CharField(max_length=255, choices=WalletEvents.CHOICES, db_index=True)
    parameters = JSONField(blank=True, default=dict, encoder=CustomJsonEncoder)
    
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="wallet_events",
        on_delete=models.SET_NULL,
        null=True,
    )
    app = models.ForeignKey(
        App,
        related_name="wallet_events",
        on_delete=models.SET_NULL,
        null=True,
    )
    
    wallet = models.ForeignKey(
        Wallet,
        related_name="events",
        on_delete=models.CASCADE,
    )
    order = models.ForeignKey(
        "order.Order",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    checkout = models.ForeignKey(
        "checkout.Checkout",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    topup_request = models.ForeignKey(
        WalletTopUpRequest,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="events",
    )

    class Meta:
        ordering = ("-date",)
        indexes = [
            models.Index(fields=["wallet", "-date"]),
            models.Index(fields=["type", "-date"]),
        ]

    def __str__(self):
        return f"{self.type} - {self.wallet}"
