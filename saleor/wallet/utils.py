"""Wallet utility functions and service layer.

All wallet balance operations MUST go through these functions to ensure:
- Transactional consistency
- Proper locking to prevent race conditions
- Audit trail creation
- Idempotency where needed
"""

import os
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from ..core.tracing import traced_atomic_transaction
from . import WalletTopUpStatus
from .error_codes import WalletErrorCode
from .events import (
    wallet_credited_event,
    wallet_debited_event,
    wallet_manual_adjustment_event,
    wallet_refunded_event,
    wallet_reservation_released_event,
    wallet_reserved_event,
    wallet_topup_approved_event,
    wallet_topup_rejected_event,
    wallet_topup_requested_event,
)
from .models import Wallet, WalletEntry, WalletTopUpRequest

if TYPE_CHECKING:
    from ..account.models import User
    from ..app.models import App
    from ..checkout.models import Checkout
    from ..order.models import Order


def wallet_qs_select_for_update():
    """Get wallet queryset with select_for_update for safe concurrent access."""
    return Wallet.objects.select_for_update()


def get_default_wallet_currency() -> str:
    """Return the configured default currency for newly created wallets."""
    return os.environ.get("DEFAULT_CURRENCY", "USD")


def get_or_create_wallet(user: "User", currency: str) -> Wallet:
    """Get or create wallet for user and currency.
    
    Thread-safe creation using get_or_create.
    """
    wallet, created = Wallet.objects.get_or_create(
        user=user,
        currency=currency,
        defaults={
            "current_balance_amount": Decimal("0.00"),
            "reserved_balance_amount": Decimal("0.00"),
            "is_active": True,
        },
    )
    return wallet


def ensure_default_wallet_for_new_user(
    user: "User", currency: str | None = None
) -> Wallet:
    """Ensure a new user has a default wallet for the configured currency."""
    return get_or_create_wallet(
        user=user,
        currency=currency or get_default_wallet_currency(),
    )


@traced_atomic_transaction()
def credit_wallet(
    wallet: Wallet,
    amount: Decimal,
    *,
    user: "User | None" = None,
    app: "App | None" = None,
    topup_request: WalletTopUpRequest | None = None,
    reason: str = "",
    note: str = "",
    idempotency_key: str = "",
) -> WalletEntry:
    """Credit wallet balance.
    
    Args:
        wallet: Wallet to credit
        amount: Amount to credit (must be positive)
        user: User performing the action
        app: App performing the action
        topup_request: Related top-up request if applicable
        reason: Reason for credit
        note: Additional note
        idempotency_key: Key to prevent duplicate operations
        
    Returns:
        WalletEntry: Created ledger entry
        
    Raises:
        ValidationError: If amount is invalid or idempotency check fails
    """
    if amount <= 0:
        raise ValidationError(
            {
                "amount": ValidationError(
                    "Credit amount must be positive.",
                    code=WalletErrorCode.INVALID_AMOUNT.value,
                )
            }
        )
    
    # Check idempotency
    if idempotency_key:
        existing = WalletEntry.objects.filter(
            wallet=wallet,
            idempotency_key=idempotency_key,
        ).first()
        if existing:
            return existing
    
    # Lock wallet row
    wallet = wallet_qs_select_for_update().get(pk=wallet.pk)
    
    # Update balance atomically
    wallet.current_balance_amount = F("current_balance_amount") + amount
    wallet.save(update_fields=["current_balance_amount", "updated_at"])
    wallet.refresh_from_db()
    
    # Create ledger entry
    entry = WalletEntry.objects.create(
        wallet=wallet,
        entry_type=WalletEntry.ENTRY_TYPE_CREDIT,
        amount_value=amount,
        balance_after_amount=wallet.current_balance_amount,
        reserved_after_amount=wallet.reserved_balance_amount,
        created_by_user=user,
        created_by_app=app,
        topup_request=topup_request,
        reason=reason,
        note=note,
        idempotency_key=idempotency_key,
    )
    
    # Create event
    wallet_credited_event(
        wallet=wallet,
        amount=amount,
        user=user,
        app=app,
        topup_request=topup_request,
        reason=reason,
    )
    
    return entry


@traced_atomic_transaction()
def debit_wallet(
    wallet: Wallet,
    amount: Decimal,
    *,
    user: "User | None" = None,
    app: "App | None" = None,
    order: "Order | None" = None,
    checkout: "Checkout | None" = None,
    reason: str = "",
    note: str = "",
    idempotency_key: str = "",
) -> WalletEntry:
    """Debit wallet balance.
    
    Args:
        wallet: Wallet to debit
        amount: Amount to debit (must be positive)
        user: User performing the action
        app: App performing the action
        order: Related order if applicable
        checkout: Related checkout if applicable
        reason: Reason for debit
        note: Additional note
        idempotency_key: Key to prevent duplicate operations
        
    Returns:
        WalletEntry: Created ledger entry
        
    Raises:
        ValidationError: If amount is invalid, insufficient balance, or idempotency check fails
    """
    if amount <= 0:
        raise ValidationError(
            {
                "amount": ValidationError(
                    "Debit amount must be positive.",
                    code=WalletErrorCode.INVALID_AMOUNT.value,
                )
            }
        )
    
    # Check idempotency
    if idempotency_key:
        existing = WalletEntry.objects.filter(
            wallet=wallet,
            idempotency_key=idempotency_key,
        ).first()
        if existing:
            return existing
    
    # Lock wallet row
    wallet = wallet_qs_select_for_update().get(pk=wallet.pk)
    
    # Check sufficient balance
    if wallet.current_balance_amount < amount:
        raise ValidationError(
            {
                "amount": ValidationError(
                    f"Insufficient balance. Available: {wallet.current_balance_amount}, "
                    f"Required: {amount}",
                    code=WalletErrorCode.INSUFFICIENT_BALANCE.value,
                )
            }
        )
    
    # Update balance atomically
    wallet.current_balance_amount = F("current_balance_amount") - amount
    wallet.save(update_fields=["current_balance_amount", "updated_at"])
    wallet.refresh_from_db()
    
    # Create ledger entry
    entry = WalletEntry.objects.create(
        wallet=wallet,
        entry_type=WalletEntry.ENTRY_TYPE_DEBIT,
        amount_value=amount,
        balance_after_amount=wallet.current_balance_amount,
        reserved_after_amount=wallet.reserved_balance_amount,
        created_by_user=user,
        created_by_app=app,
        order=order,
        checkout=checkout,
        reason=reason,
        note=note,
        idempotency_key=idempotency_key,
    )
    
    # Create event
    wallet_debited_event(
        wallet=wallet,
        amount=amount,
        user=user,
        app=app,
        order=order,
        checkout=checkout,
        reason=reason,
    )
    
    return entry


@traced_atomic_transaction()
def reserve_wallet_balance(
    wallet: Wallet,
    amount: Decimal,
    *,
    user: "User | None" = None,
    app: "App | None" = None,
    checkout: "Checkout | None" = None,
    idempotency_key: str = "",
) -> WalletEntry:
    """Reserve wallet balance for checkout.
    
    Prevents double spending by holding amount until checkout completion.
    
    Args:
        wallet: Wallet to reserve from
        amount: Amount to reserve (must be positive)
        user: User performing the action
        app: App performing the action
        checkout: Related checkout
        idempotency_key: Key to prevent duplicate operations
        
    Returns:
        WalletEntry: Created ledger entry
        
    Raises:
        ValidationError: If amount is invalid or insufficient spendable balance
    """
    if amount <= 0:
        raise ValidationError(
            {
                "amount": ValidationError(
                    "Reserve amount must be positive.",
                    code=WalletErrorCode.INVALID_AMOUNT.value,
                )
            }
        )
    
    # Check idempotency
    if idempotency_key:
        existing = WalletEntry.objects.filter(
            wallet=wallet,
            idempotency_key=idempotency_key,
        ).first()
        if existing:
            return existing
    
    # Lock wallet row
    wallet = wallet_qs_select_for_update().get(pk=wallet.pk)
    
    # Check sufficient spendable balance
    spendable = wallet.current_balance_amount - wallet.reserved_balance_amount
    if spendable < amount:
        raise ValidationError(
            {
                "amount": ValidationError(
                    f"Insufficient spendable balance. Available: {spendable}, "
                    f"Required: {amount}",
                    code=WalletErrorCode.INSUFFICIENT_SPENDABLE_BALANCE.value,
                )
            }
        )
    
    # Update reserved balance atomically
    wallet.reserved_balance_amount = F("reserved_balance_amount") + amount
    wallet.save(update_fields=["reserved_balance_amount", "updated_at"])
    wallet.refresh_from_db()
    
    # Create ledger entry
    entry = WalletEntry.objects.create(
        wallet=wallet,
        entry_type=WalletEntry.ENTRY_TYPE_RESERVE,
        amount_value=amount,
        balance_after_amount=wallet.current_balance_amount,
        reserved_after_amount=wallet.reserved_balance_amount,
        created_by_user=user,
        created_by_app=app,
        checkout=checkout,
        reason="Checkout reservation",
        idempotency_key=idempotency_key,
    )
    
    # Create event
    wallet_reserved_event(
        wallet=wallet,
        amount=amount,
        user=user,
        app=app,
        checkout=checkout,
    )
    
    return entry


@traced_atomic_transaction()
def release_wallet_reservation(
    wallet: Wallet,
    amount: Decimal,
    *,
    user: "User | None" = None,
    app: "App | None" = None,
    checkout: "Checkout | None" = None,
    reason: str = "",
    idempotency_key: str = "",
) -> WalletEntry:
    """Release reserved wallet balance.
    
    Called when checkout is cancelled, expired, or payment fails.
    
    Args:
        wallet: Wallet to release reservation from
        amount: Amount to release (must be positive)
        user: User performing the action
        app: App performing the action
        checkout: Related checkout
        reason: Reason for release
        idempotency_key: Key to prevent duplicate operations
        
    Returns:
        WalletEntry: Created ledger entry
        
    Raises:
        ValidationError: If amount is invalid or exceeds reserved balance
    """
    if amount <= 0:
        raise ValidationError(
            {
                "amount": ValidationError(
                    "Release amount must be positive.",
                    code=WalletErrorCode.INVALID_AMOUNT.value,
                )
            }
        )
    
    # Check idempotency
    if idempotency_key:
        existing = WalletEntry.objects.filter(
            wallet=wallet,
            idempotency_key=idempotency_key,
        ).first()
        if existing:
            return existing
    
    # Lock wallet row
    wallet = wallet_qs_select_for_update().get(pk=wallet.pk)
    
    # Check sufficient reserved balance
    if wallet.reserved_balance_amount < amount:
        raise ValidationError(
            {
                "amount": ValidationError(
                    f"Cannot release more than reserved. Reserved: {wallet.reserved_balance_amount}, "
                    f"Requested: {amount}",
                    code=WalletErrorCode.RESERVATION_INVALID_STATE.value,
                )
            }
        )
    
    # Update reserved balance atomically
    wallet.reserved_balance_amount = F("reserved_balance_amount") - amount
    wallet.save(update_fields=["reserved_balance_amount", "updated_at"])
    wallet.refresh_from_db()
    
    # Create ledger entry
    entry = WalletEntry.objects.create(
        wallet=wallet,
        entry_type=WalletEntry.ENTRY_TYPE_RELEASE,
        amount_value=amount,
        balance_after_amount=wallet.current_balance_amount,
        reserved_after_amount=wallet.reserved_balance_amount,
        created_by_user=user,
        created_by_app=app,
        checkout=checkout,
        reason=reason or "Reservation released",
        idempotency_key=idempotency_key,
    )
    
    # Create event
    wallet_reservation_released_event(
        wallet=wallet,
        amount=amount,
        user=user,
        app=app,
        checkout=checkout,
        reason=reason,
    )
    
    return entry


@traced_atomic_transaction()
def commit_wallet_reservation(
    wallet: Wallet,
    amount: Decimal,
    *,
    user: "User | None" = None,
    app: "App | None" = None,
    order: "Order | None" = None,
    checkout: "Checkout | None" = None,
    idempotency_key: str = "",
) -> tuple[WalletEntry, WalletEntry]:
    """Commit reserved balance to actual debit.
    
    Called when order is successfully created from checkout.
    This releases the reservation and debits the balance.
    
    Args:
        wallet: Wallet to commit from
        amount: Amount to commit (must be positive)
        user: User performing the action
        app: App performing the action
        order: Related order
        checkout: Related checkout
        idempotency_key: Key to prevent duplicate operations
        
    Returns:
        tuple: (release_entry, debit_entry)
        
    Raises:
        ValidationError: If amount is invalid or insufficient reserved/current balance
    """
    # Release reservation
    release_entry = release_wallet_reservation(
        wallet=wallet,
        amount=amount,
        user=user,
        app=app,
        checkout=checkout,
        reason="Committing to order",
        idempotency_key=f"{idempotency_key}_release" if idempotency_key else "",
    )
    
    # Debit balance
    debit_entry = debit_wallet(
        wallet=wallet,
        amount=amount,
        user=user,
        app=app,
        order=order,
        checkout=checkout,
        reason="Order payment",
        idempotency_key=f"{idempotency_key}_debit" if idempotency_key else "",
    )
    
    return release_entry, debit_entry


@traced_atomic_transaction()
def refund_to_wallet(
    wallet: Wallet,
    amount: Decimal,
    *,
    user: "User | None" = None,
    app: "App | None" = None,
    order: "Order | None" = None,
    reason: str = "",
    note: str = "",
    idempotency_key: str = "",
) -> WalletEntry:
    """Refund amount back to wallet.
    
    Args:
        wallet: Wallet to refund to
        amount: Amount to refund (must be positive)
        user: User performing the action
        app: App performing the action
        order: Related order
        reason: Reason for refund
        note: Additional note
        idempotency_key: Key to prevent duplicate operations
        
    Returns:
        WalletEntry: Created ledger entry
        
    Raises:
        ValidationError: If amount is invalid or idempotency check fails
    """
    if amount <= 0:
        raise ValidationError(
            {
                "amount": ValidationError(
                    "Refund amount must be positive.",
                    code=WalletErrorCode.INVALID_AMOUNT.value,
                )
            }
        )
    
    # Check idempotency
    if idempotency_key:
        existing = WalletEntry.objects.filter(
            wallet=wallet,
            idempotency_key=idempotency_key,
        ).first()
        if existing:
            return existing
    
    # Lock wallet row
    wallet = wallet_qs_select_for_update().get(pk=wallet.pk)
    
    # Update balance atomically
    wallet.current_balance_amount = F("current_balance_amount") + amount
    wallet.save(update_fields=["current_balance_amount", "updated_at"])
    wallet.refresh_from_db()
    
    # Create ledger entry
    entry = WalletEntry.objects.create(
        wallet=wallet,
        entry_type=WalletEntry.ENTRY_TYPE_REFUND,
        amount_value=amount,
        balance_after_amount=wallet.current_balance_amount,
        reserved_after_amount=wallet.reserved_balance_amount,
        created_by_user=user,
        created_by_app=app,
        order=order,
        reason=reason or "Order refund",
        note=note,
        idempotency_key=idempotency_key,
    )
    
    # Create event
    wallet_refunded_event(
        wallet=wallet,
        amount=amount,
        user=user,
        app=app,
        order=order,
        reason=reason,
    )
    
    return entry


@traced_atomic_transaction()
def create_manual_adjustment(
    wallet: Wallet,
    amount: Decimal,
    *,
    user: "User | None" = None,
    app: "App | None" = None,
    reason: str = "",
    note: str = "",
) -> WalletEntry:
    """Create manual balance adjustment (staff only).
    
    Can be positive (credit) or negative (debit).
    
    Args:
        wallet: Wallet to adjust
        amount: Amount to adjust (positive = credit, negative = debit)
        user: Staff user performing the action
        app: App performing the action
        reason: Reason for adjustment (required)
        note: Additional note
        
    Returns:
        WalletEntry: Created ledger entry
        
    Raises:
        ValidationError: If amount is zero or would result in negative balance
    """
    if amount == 0:
        raise ValidationError(
            {
                "amount": ValidationError(
                    "Adjustment amount cannot be zero.",
                    code=WalletErrorCode.INVALID_AMOUNT.value,
                )
            }
        )
    
    if not reason:
        raise ValidationError(
            {
                "reason": ValidationError(
                    "Reason is required for manual adjustments.",
                    code=WalletErrorCode.REQUIRED.value,
                )
            }
        )
    
    # Lock wallet row
    wallet = wallet_qs_select_for_update().get(pk=wallet.pk)
    
    # Check for negative balance
    new_balance = wallet.current_balance_amount + amount
    if new_balance < 0:
        raise ValidationError(
            {
                "amount": ValidationError(
                    f"Adjustment would result in negative balance. "
                    f"Current: {wallet.current_balance_amount}, Adjustment: {amount}",
                    code=WalletErrorCode.NEGATIVE_BALANCE_NOT_ALLOWED.value,
                )
            }
        )
    
    # Update balance atomically
    wallet.current_balance_amount = F("current_balance_amount") + amount
    wallet.save(update_fields=["current_balance_amount", "updated_at"])
    wallet.refresh_from_db()
    
    # Create ledger entry
    entry = WalletEntry.objects.create(
        wallet=wallet,
        entry_type=WalletEntry.ENTRY_TYPE_ADJUSTMENT,
        amount_value=abs(amount),
        balance_after_amount=wallet.current_balance_amount,
        reserved_after_amount=wallet.reserved_balance_amount,
        created_by_user=user,
        created_by_app=app,
        reason=reason,
        note=note,
    )
    
    # Create event
    wallet_manual_adjustment_event(
        wallet=wallet,
        amount=amount,
        user=user,
        app=app,
        reason=reason,
    )
    
    return entry


@traced_atomic_transaction()
def create_topup_request(
    wallet: Wallet,
    amount: Decimal,
    *,
    bank_reference: str = "",
    customer_note: str = "",
    user: "User | None" = None,
    app: "App | None" = None,
) -> WalletTopUpRequest:
    """Create wallet top-up request.
    
    Args:
        wallet: Wallet to top up
        amount: Amount to request (must be positive)
        bank_reference: Bank transfer reference
        customer_note: Note from customer
        user: User creating the request
        app: App creating the request
        
    Returns:
        WalletTopUpRequest: Created request
        
    Raises:
        ValidationError: If amount is invalid
    """
    if amount <= 0:
        raise ValidationError(
            {
                "amount": ValidationError(
                    "Top-up amount must be positive.",
                    code=WalletErrorCode.INVALID_AMOUNT.value,
                )
            }
        )
    
    # Create request
    topup_request = WalletTopUpRequest.objects.create(
        wallet=wallet,
        amount_value=amount,
        bank_reference=bank_reference,
        customer_note=customer_note,
        status=WalletTopUpStatus.PENDING,
    )
    
    # Create event
    wallet_topup_requested_event(
        wallet=wallet,
        topup_request=topup_request,
        user=user,
        app=app,
    )
    
    return topup_request


@traced_atomic_transaction()
def approve_topup_request(
    topup_request: WalletTopUpRequest,
    *,
    user: "User | None" = None,
    app: "App | None" = None,
    staff_note: str = "",
) -> WalletEntry:
    """Approve top-up request and credit wallet.
    
    Args:
        topup_request: Request to approve
        user: Staff user approving
        app: App approving
        staff_note: Internal note from staff
        
    Returns:
        WalletEntry: Created ledger entry
        
    Raises:
        ValidationError: If request cannot be approved
    """
    # Lock request
    topup_request = (
        WalletTopUpRequest.objects.select_for_update().get(pk=topup_request.pk)
    )
    
    if not topup_request.can_be_approved():
        raise ValidationError(
            {
                "topup_request": ValidationError(
                    f"Top-up request cannot be approved. Current status: {topup_request.status}",
                    code=WalletErrorCode.TOPUP_CANNOT_BE_APPROVED.value,
                )
            }
        )
    
    # Update request status
    topup_request.status = WalletTopUpStatus.APPROVED
    topup_request.reviewed_by = user
    topup_request.reviewed_by_app = app
    topup_request.reviewed_at = transaction.now()
    topup_request.staff_note = staff_note
    topup_request.save(
        update_fields=[
            "status",
            "reviewed_by",
            "reviewed_by_app",
            "reviewed_at",
            "staff_note",
            "updated_at",
        ]
    )
    
    # Credit wallet
    entry = credit_wallet(
        wallet=topup_request.wallet,
        amount=topup_request.amount_value,
        user=user,
        app=app,
        topup_request=topup_request,
        reason="Top-up approved",
        idempotency_key=f"topup_approve_{topup_request.id}",
    )
    
    # Create event
    wallet_topup_approved_event(
        wallet=topup_request.wallet,
        topup_request=topup_request,
        user=user,
        app=app,
    )
    
    return entry


@traced_atomic_transaction()
def reject_topup_request(
    topup_request: WalletTopUpRequest,
    *,
    user: "User | None" = None,
    app: "App | None" = None,
    rejection_reason: str = "",
    staff_note: str = "",
) -> WalletTopUpRequest:
    """Reject top-up request.
    
    Args:
        topup_request: Request to reject
        user: Staff user rejecting
        app: App rejecting
        rejection_reason: Reason visible to customer
        staff_note: Internal note from staff
        
    Returns:
        WalletTopUpRequest: Updated request
        
    Raises:
        ValidationError: If request cannot be rejected
    """
    # Lock request
    topup_request = (
        WalletTopUpRequest.objects.select_for_update().get(pk=topup_request.pk)
    )
    
    if not topup_request.can_be_rejected():
        raise ValidationError(
            {
                "topup_request": ValidationError(
                    f"Top-up request cannot be rejected. Current status: {topup_request.status}",
                    code=WalletErrorCode.TOPUP_CANNOT_BE_REJECTED.value,
                )
            }
        )
    
    # Update request status
    topup_request.status = WalletTopUpStatus.REJECTED
    topup_request.reviewed_by = user
    topup_request.reviewed_by_app = app
    topup_request.reviewed_at = transaction.now()
    topup_request.rejection_reason = rejection_reason
    topup_request.staff_note = staff_note
    topup_request.save(
        update_fields=[
            "status",
            "reviewed_by",
            "reviewed_by_app",
            "reviewed_at",
            "rejection_reason",
            "staff_note",
            "updated_at",
        ]
    )
    
    # Create event
    wallet_topup_rejected_event(
        wallet=topup_request.wallet,
        topup_request=topup_request,
        user=user,
        app=app,
    )
    
    return topup_request
