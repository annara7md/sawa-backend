"""Tests for wallet models."""

import pytest
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from ...account.models import User
from ...core.db.fields import Money
from ..models import Wallet, WalletEntry, WalletTopUpRequest, WalletEvent


@pytest.mark.django_db
class TestWallet:
    """Test Wallet model."""

    def test_create_wallet(self, customer_user):
        """Test creating a wallet."""
        # Given
        user = customer_user
        currency = "USD"

        # When
        wallet = Wallet.objects.create(
            user=user,
            currency=currency,
        )

        # Then
        assert wallet.user == user
        assert wallet.currency == currency
        assert wallet.current_balance == Money(Decimal("0"), currency)
        assert wallet.reserved_balance == Money(Decimal("0"), currency)
        assert wallet.spendable_balance == Money(Decimal("0"), currency)
        assert wallet.is_active is True

    def test_wallet_unique_constraint(self, customer_user):
        """Test wallet unique constraint per user and currency."""
        # Given
        user = customer_user
        currency = "USD"
        Wallet.objects.create(user=user, currency=currency)

        # When/Then
        with pytest.raises(IntegrityError):
            Wallet.objects.create(user=user, currency=currency)

    def test_spendable_balance_property(self, customer_user):
        """Test spendable balance calculation."""
        # Given
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("100"),
            reserved_balance_amount=Decimal("30"),
        )

        # When/Then
        assert wallet.spendable_balance.amount == Decimal("70")

    def test_wallet_str_representation(self, customer_user):
        """Test wallet string representation."""
        # Given
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
        )

        # When/Then
        expected = f"Wallet({customer_user.email}, USD, 0.00)"
        assert str(wallet) == expected


@pytest.mark.django_db
class TestWalletEntry:
    """Test WalletEntry model."""

    def test_create_wallet_entry(self, customer_user):
        """Test creating a wallet entry."""
        # Given
        wallet = Wallet.objects.create(user=customer_user, currency="USD")
        
        # When
        entry = WalletEntry.objects.create(
            wallet=wallet,
            entry_type="credit",
            amount_value=Decimal("50"),
            balance_after_amount=Decimal("50"),
            reserved_after_amount=Decimal("0"),
            reason="Test credit",
        )

        # Then
        assert entry.wallet == wallet
        assert entry.entry_type == "credit"
        assert entry.amount == Money(Decimal("50"), "USD")
        assert entry.balance_after_amount == Decimal("50")
        assert entry.reserved_after_amount == Decimal("0")
        assert entry.reason == "Test credit"

    def test_wallet_entry_str_representation(self, customer_user):
        """Test wallet entry string representation."""
        # Given
        wallet = Wallet.objects.create(user=customer_user, currency="USD")
        entry = WalletEntry.objects.create(
            wallet=wallet,
            entry_type="credit",
            amount_value=Decimal("50"),
            balance_after_amount=Decimal("50"),
            reserved_after_amount=Decimal("0"),
        )

        # When/Then
        expected = f"WalletEntry(credit, 50.00 USD)"
        assert str(entry) == expected


@pytest.mark.django_db
class TestWalletTopUpRequest:
    """Test WalletTopUpRequest model."""

    def test_create_topup_request(self, customer_user):
        """Test creating a top-up request."""
        # Given
        wallet = Wallet.objects.create(user=customer_user, currency="USD")
        
        # When
        request = WalletTopUpRequest.objects.create(
            wallet=wallet,
            amount_value=Decimal("100"),
            bank_reference="BANK123",
            customer_note="Please process quickly",
        )

        # Then
        assert request.wallet == wallet
        assert request.status == "pending"
        assert request.amount == Money(Decimal("100"), "USD")
        assert request.bank_reference == "BANK123"
        assert request.customer_note == "Please process quickly"

    def test_topup_request_str_representation(self, customer_user):
        """Test top-up request string representation."""
        # Given
        wallet = Wallet.objects.create(user=customer_user, currency="USD")
        request = WalletTopUpRequest.objects.create(
            wallet=wallet,
            amount_value=Decimal("100"),
        )

        # When/Then
        expected = f"TopUpRequest({customer_user.email}, 100.00 USD, pending)"
        assert str(request) == expected


@pytest.mark.django_db
class TestWalletEvent:
    """Test WalletEvent model."""

    def test_create_wallet_event(self, customer_user):
        """Test creating a wallet event."""
        # Given
        wallet = Wallet.objects.create(user=customer_user, currency="USD")
        
        # When
        event = WalletEvent.objects.create(
            wallet=wallet,
            type="credited",
            user=customer_user,
            parameters={"amount": "50.00", "reason": "test"},
        )

        # Then
        assert event.wallet == wallet
        assert event.type == "credited"
        assert event.user == customer_user
        assert event.parameters == {"amount": "50.00", "reason": "test"}

    def test_wallet_event_str_representation(self, customer_user):
        """Test wallet event string representation."""
        # Given
        wallet = Wallet.objects.create(user=customer_user, currency="USD")
        event = WalletEvent.objects.create(
            wallet=wallet,
            type="credited",
            user=customer_user,
        )

        # When/Then
        expected = f"WalletEvent(credited, {customer_user.email})"
        assert str(event) == expected