from decimal import Decimal
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError

from ...account.models import User
from ...checkout.models import Checkout
from ...order.models import Order
from ..models import Wallet, WalletEntry, WalletTopUpRequest
from ..utils import (
    ensure_default_wallet_for_new_user,
    create_manual_adjustment,
    get_or_create_wallet,
    get_default_wallet_currency,
    credit_wallet,
    debit_wallet,
    reserve_wallet_balance,
    release_wallet_reservation,
    commit_wallet_reservation,
    refund_to_wallet,
    approve_topup_request,
    reject_topup_request,
)
from ..error_codes import WalletErrorCode


@pytest.mark.django_db
class TestWalletUtils:
    """Test wallet utility functions."""

    def test_get_or_create_wallet_new(self, customer_user):
        """Test creating a new wallet."""
        # Given
        user = customer_user
        currency = "USD"

        # When
        wallet = get_or_create_wallet(user, currency)

        # Then
        assert wallet.user == user
        assert wallet.currency == currency
        assert wallet.current_balance.amount == Decimal("0")
        assert wallet.is_active is True

    def test_get_or_create_wallet_existing(self, customer_user):
        """Test getting an existing wallet."""
        # Given
        user = customer_user
        currency = "USD"
        existing_wallet = Wallet.objects.create(user=user, currency=currency)

        # When
        wallet = get_or_create_wallet(user, currency)

        # Then
        assert wallet.id == existing_wallet.id

    def test_ensure_default_wallet_for_new_user_creates_single_zero_balance_wallet(
        self, customer_user
    ):
        """Test default wallet helper creates an active zero-balance wallet."""
        wallet = ensure_default_wallet_for_new_user(customer_user, currency="USD")

        assert wallet.user == customer_user
        assert wallet.currency == "USD"
        assert wallet.current_balance_amount == Decimal("0")
        assert wallet.reserved_balance_amount == Decimal("0")
        assert wallet.is_active is True

    def test_ensure_default_wallet_for_new_user_is_idempotent(self, customer_user):
        """Test default wallet helper does not create duplicate wallets."""
        first = ensure_default_wallet_for_new_user(customer_user, currency="USD")
        second = ensure_default_wallet_for_new_user(customer_user, currency="USD")

        assert first.pk == second.pk
        assert Wallet.objects.filter(user=customer_user, currency="USD").count() == 1

    def test_get_default_wallet_currency_uses_environment_value(self):
        """Test default wallet currency follows DEFAULT_CURRENCY env var."""
        with patch.dict("os.environ", {"DEFAULT_CURRENCY": "SAR"}):
            assert get_default_wallet_currency() == "SAR"

    def test_ensure_default_wallet_for_new_user_uses_default_currency_env(
        self, customer_user
    ):
        """Test default wallet helper falls back to DEFAULT_CURRENCY env var."""
        with patch.dict("os.environ", {"DEFAULT_CURRENCY": "SAR"}):
            wallet = ensure_default_wallet_for_new_user(customer_user)

        assert wallet.currency == "SAR"
        assert Wallet.objects.filter(user=customer_user, currency="SAR").count() == 1

    def test_credit_wallet_success(self, customer_user):
        """Test crediting wallet successfully."""
        # Given
        wallet = Wallet.objects.create(user=customer_user, currency="USD")
        amount = Decimal("50")

        # When
        entry = credit_wallet(
            wallet=wallet,
            amount=amount,
            user=customer_user,
            reason="Test credit",
        )

        # Then
        wallet.refresh_from_db()
        assert wallet.current_balance.amount == amount
        assert entry.entry_type == "credit"
        assert entry.amount.amount == amount
        assert entry.reason == "Test credit"

    def test_credit_wallet_invalid_amount(self, customer_user):
        """Test crediting wallet with invalid amount."""
        # Given
        wallet = Wallet.objects.create(user=customer_user, currency="USD")

        # When/Then
        with pytest.raises(ValidationError) as exc_info:
            credit_wallet(
                wallet=wallet,
                amount=Decimal("-10"),
                user=customer_user,
            )
        
        assert WalletErrorCode.INVALID_AMOUNT.value in str(exc_info.value)

    def test_debit_wallet_success(self, customer_user):
        """Test debiting wallet successfully."""
        # Given
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("100"),
        )
        amount = Decimal("30")

        # When
        entry = debit_wallet(
            wallet=wallet,
            amount=amount,
            user=customer_user,
            reason="Test debit",
        )

        # Then
        wallet.refresh_from_db()
        assert wallet.current_balance.amount == Decimal("70")
        assert entry.entry_type == "debit"
        assert entry.amount.amount == amount

    def test_debit_wallet_insufficient_balance(self, customer_user):
        """Test debiting wallet with insufficient balance."""
        # Given
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("10"),
        )

        # When/Then
        with pytest.raises(ValidationError) as exc_info:
            debit_wallet(
                wallet=wallet,
                amount=Decimal("50"),
                user=customer_user,
            )
        
        assert WalletErrorCode.INSUFFICIENT_BALANCE.value in str(exc_info.value)

    def test_reserve_wallet_balance_success(self, customer_user, checkout):
        """Test reserving wallet balance successfully."""
        # Given
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("100"),
        )
        amount = Decimal("30")

        # When
        reservation_id = reserve_wallet_balance(
            wallet=wallet,
            amount=amount,
            checkout=checkout,
            user=customer_user,
        )

        # Then
        wallet.refresh_from_db()
        assert wallet.reserved_balance.amount == amount
        assert wallet.spendable_balance.amount == Decimal("70")
        assert reservation_id is not None

    def test_reserve_wallet_insufficient_spendable_balance(self, customer_user, checkout):
        """Test reserving with insufficient spendable balance."""
        # Given
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("100"),
            reserved_balance_amount=Decimal("80"),
        )

        # When/Then
        with pytest.raises(ValidationError) as exc_info:
            reserve_wallet_balance(
                wallet=wallet,
                amount=Decimal("50"),
                checkout=checkout,
                user=customer_user,
            )
        
        assert WalletErrorCode.INSUFFICIENT_SPENDABLE_BALANCE.value in str(exc_info.value)

    def test_release_wallet_reservation_success(self, customer_user):
        """Test releasing wallet reservation successfully."""
        # Given
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("100"),
            reserved_balance_amount=Decimal("30"),
        )
        reservation_id = "test-reservation-123"

        # When
        release_wallet_reservation(
            wallet=wallet,
            reservation_id=reservation_id,
            user=customer_user,
        )

        # Then
        wallet.refresh_from_db()
        assert wallet.reserved_balance.amount == Decimal("0")
        assert wallet.spendable_balance.amount == Decimal("100")

    def test_commit_wallet_reservation_success(self, customer_user, order):
        """Test committing wallet reservation successfully."""
        # Given
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("100"),
            reserved_balance_amount=Decimal("30"),
        )
        reservation_id = "test-reservation-123"

        # When
        commit_wallet_reservation(
            wallet=wallet,
            reservation_id=reservation_id,
            order=order,
            user=customer_user,
        )

        # Then
        wallet.refresh_from_db()
        assert wallet.current_balance.amount == Decimal("70")
        assert wallet.reserved_balance.amount == Decimal("0")

    def test_refund_to_wallet_success(self, customer_user, order):
        """Test refunding to wallet successfully."""
        # Given
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("50"),
        )
        amount = Decimal("25")

        # When
        entry = refund_to_wallet(
            wallet=wallet,
            amount=amount,
            order=order,
            user=customer_user,
            reason="Order refund",
        )

        # Then
        wallet.refresh_from_db()
        assert wallet.current_balance.amount == Decimal("75")
        assert entry.entry_type == "refund"
        assert entry.order == order

    def test_manual_wallet_adjustment_success(self, customer_user, staff_user):
        """Test manual wallet adjustment successfully."""
        # Given
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("50"),
        )
        amount = Decimal("25")

        # When
        entry = create_manual_adjustment(
            wallet=wallet,
            amount=amount,
            user=staff_user,
            reason="Manual adjustment",
            note="Staff correction",
        )

        # Then
        wallet.refresh_from_db()
        assert wallet.current_balance.amount == Decimal("75")
        assert entry.entry_type == "adjustment"
        assert entry.created_by_user == staff_user

    def test_approve_topup_request_success(self, customer_user, staff_user):
        """Test approving top-up request successfully."""
        # Given
        wallet = Wallet.objects.create(user=customer_user, currency="USD")
        request = WalletTopUpRequest.objects.create(
            wallet=wallet,
            amount_value=Decimal("100"),
            status="pending",
        )

        # When
        approve_topup_request(
            request=request,
            user=staff_user,
            staff_note="Approved by staff",
        )

        # Then
        request.refresh_from_db()
        wallet.refresh_from_db()
        assert request.status == "approved"
        assert request.reviewed_by == staff_user
        assert wallet.current_balance.amount == Decimal("100")

    def test_reject_topup_request_success(self, customer_user, staff_user):
        """Test rejecting top-up request successfully."""
        # Given
        wallet = Wallet.objects.create(user=customer_user, currency="USD")
        request = WalletTopUpRequest.objects.create(
            wallet=wallet,
            amount_value=Decimal("100"),
            status="pending",
        )

        # When
        reject_topup_request(
            request=request,
            user=staff_user,
            rejection_reason="Invalid bank reference",
            staff_note="Rejected by staff",
        )

        # Then
        request.refresh_from_db()
        wallet.refresh_from_db()
        assert request.status == "rejected"
        assert request.reviewed_by == staff_user
        assert request.rejection_reason == "Invalid bank reference"
        assert wallet.current_balance.amount == Decimal("0")  # No change

    def test_approve_already_processed_request(self, customer_user, staff_user):
        """Test approving already processed request."""
        # Given
        wallet = Wallet.objects.create(user=customer_user, currency="USD")
        request = WalletTopUpRequest.objects.create(
            wallet=wallet,
            amount_value=Decimal("100"),
            status="approved",
        )

        # When/Then
        with pytest.raises(ValidationError) as exc_info:
            approve_topup_request(
                request=request,
                user=staff_user,
            )
        
        assert WalletErrorCode.TOPUP_ALREADY_PROCESSED.value in str(exc_info.value)
