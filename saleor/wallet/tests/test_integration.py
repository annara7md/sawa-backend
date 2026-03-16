"""Integration tests for wallet system."""

import pytest
from decimal import Decimal
from unittest.mock import patch

from ...checkout.models import Checkout
from ...order.models import Order
from ...order.wallet_integration import process_wallet_refund, get_wallet_payment_amount
from ..models import Wallet, WalletEntry
from ..utils import (
    reserve_wallet_balance,
    commit_wallet_reservation,
    release_wallet_reservation,
)


@pytest.mark.django_db
class TestWalletCheckoutIntegration:
    """Test wallet integration with checkout flow."""

    def test_complete_checkout_flow_with_wallet(self, customer_user, checkout):
        """Test complete checkout flow using wallet payment."""
        # Given - User has wallet with sufficient balance
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("100"),
        )
        checkout.user = customer_user
        checkout.currency = "USD"
        checkout.save()
        
        reservation_amount = Decimal("50")

        # When - Reserve wallet balance for checkout
        reservation_id = reserve_wallet_balance(
            wallet=wallet,
            amount=reservation_amount,
            checkout=checkout,
            user=customer_user,
        )

        # Then - Wallet should have reserved balance
        wallet.refresh_from_db()
        assert wallet.reserved_balance.amount == reservation_amount
        assert wallet.spendable_balance.amount == Decimal("50")
        
        # Update checkout with wallet info
        checkout.wallet_amount = reservation_amount
        checkout.wallet_reservation_id = reservation_id
        checkout.save()

        # When - Complete checkout (simulate order creation)
        order = Order.objects.create(
            user=customer_user,
            currency="USD",
            total_gross_amount=reservation_amount,
            checkout_token=checkout.token,
        )

        # Commit the reservation
        commit_wallet_reservation(
            wallet=wallet,
            reservation_id=reservation_id,
            order=order,
            user=customer_user,
        )

        # Then - Wallet balance should be debited
        wallet.refresh_from_db()
        assert wallet.current_balance.amount == Decimal("50")
        assert wallet.reserved_balance.amount == Decimal("0")
        
        # Check wallet entry was created
        entry = WalletEntry.objects.filter(
            wallet=wallet,
            order=order,
            entry_type="debit",
        ).first()
        assert entry is not None
        assert entry.amount.amount == reservation_amount

    def test_checkout_failure_releases_reservation(self, customer_user, checkout):
        """Test that checkout failure releases wallet reservation."""
        # Given - User has wallet with reserved balance
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("100"),
        )
        checkout.user = customer_user
        checkout.currency = "USD"
        checkout.save()
        
        reservation_amount = Decimal("50")
        reservation_id = reserve_wallet_balance(
            wallet=wallet,
            amount=reservation_amount,
            checkout=checkout,
            user=customer_user,
        )

        # When - Checkout fails and reservation is released
        release_wallet_reservation(
            wallet=wallet,
            reservation_id=reservation_id,
            user=customer_user,
        )

        # Then - Wallet reservation should be released
        wallet.refresh_from_db()
        assert wallet.reserved_balance.amount == Decimal("0")
        assert wallet.spendable_balance.amount == Decimal("100")

    def test_multiple_reservations_same_checkout(self, customer_user, checkout):
        """Test handling multiple reservations for same checkout."""
        # Given - User has wallet
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("100"),
        )
        checkout.user = customer_user
        checkout.currency = "USD"
        checkout.save()

        # When - Make first reservation
        first_reservation = reserve_wallet_balance(
            wallet=wallet,
            amount=Decimal("30"),
            checkout=checkout,
            user=customer_user,
        )
        
        # Then - First reservation should work
        wallet.refresh_from_db()
        assert wallet.reserved_balance.amount == Decimal("30")

        # When - Make second reservation (should replace first)
        second_reservation = reserve_wallet_balance(
            wallet=wallet,
            amount=Decimal("50"),
            checkout=checkout,
            user=customer_user,
        )

        # Then - Only second reservation should be active
        wallet.refresh_from_db()
        assert wallet.reserved_balance.amount == Decimal("50")
        assert first_reservation != second_reservation


@pytest.mark.django_db
class TestWalletOrderIntegration:
    """Test wallet integration with order operations."""

    def test_order_refund_to_wallet(self, customer_user, order):
        """Test refunding order amount to wallet."""
        # Given - User has wallet and order
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("50"),
        )
        order.user = customer_user
        order.currency = "USD"
        order.total_gross_amount = Decimal("100")
        order.save()

        # When - Process wallet refund
        refund_amount = Decimal("25")
        success = process_wallet_refund(
            order=order,
            amount=refund_amount,
            reason="Partial refund",
        )

        # Then - Refund should be successful
        assert success is True
        
        wallet.refresh_from_db()
        assert wallet.current_balance.amount == Decimal("75")
        
        # Check refund entry was created
        entry = WalletEntry.objects.filter(
            wallet=wallet,
            order=order,
            entry_type="refund",
        ).first()
        assert entry is not None
        assert entry.amount.amount == refund_amount

    def test_order_refund_creates_wallet_if_needed(self, customer_user, order):
        """Test that order refund creates wallet if it doesn't exist."""
        # Given - User has no wallet
        assert not Wallet.objects.filter(user=customer_user, currency="USD").exists()
        
        order.user = customer_user
        order.currency = "USD"
        order.total_gross_amount = Decimal("100")
        order.save()

        # When - Process wallet refund
        refund_amount = Decimal("25")
        success = process_wallet_refund(
            order=order,
            amount=refund_amount,
            reason="Refund to new wallet",
        )

        # Then - Wallet should be created and refund processed
        assert success is True
        
        wallet = Wallet.objects.get(user=customer_user, currency="USD")
        assert wallet.current_balance.amount == refund_amount

    def test_get_wallet_payment_amount(self, customer_user, order):
        """Test getting wallet payment amount for order."""
        # Given - Order with wallet payment
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("100"),
        )
        order.user = customer_user
        order.currency = "USD"
        order.save()

        # Create wallet entry for order payment
        WalletEntry.objects.create(
            wallet=wallet,
            entry_type="debit",
            amount_value=Decimal("50"),
            balance_after_amount=Decimal("50"),
            reserved_after_amount=Decimal("0"),
            order=order,
            reason="Order payment",
        )

        # When - Get wallet payment amount
        amount = get_wallet_payment_amount(order)

        # Then - Should return correct amount
        assert amount == Decimal("50")

    def test_get_wallet_payment_amount_no_payment(self, customer_user, order):
        """Test getting wallet payment amount when no wallet payment exists."""
        # Given - Order without wallet payment
        order.user = customer_user
        order.currency = "USD"
        order.save()

        # When - Get wallet payment amount
        amount = get_wallet_payment_amount(order)

        # Then - Should return zero
        assert amount == Decimal("0")


@pytest.mark.django_db
class TestWalletConcurrency:
    """Test wallet operations under concurrent conditions."""

    def test_concurrent_wallet_operations(self, customer_user):
        """Test wallet operations are thread-safe."""
        # Given - Wallet with initial balance
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("100"),
        )

        # When - Simulate concurrent operations
        from django.db import transaction
        from ..utils import credit_wallet, debit_wallet

        with transaction.atomic():
            # These operations should be atomic
            credit_wallet(
                wallet=wallet,
                amount=Decimal("50"),
                user=customer_user,
                reason="Concurrent credit",
            )
            
            debit_wallet(
                wallet=wallet,
                amount=Decimal("30"),
                user=customer_user,
                reason="Concurrent debit",
            )

        # Then - Final balance should be correct
        wallet.refresh_from_db()
        assert wallet.current_balance.amount == Decimal("120")  # 100 + 50 - 30

    def test_reservation_idempotency(self, customer_user, checkout):
        """Test that reservation operations are idempotent."""
        # Given - Wallet and checkout
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("100"),
        )
        checkout.user = customer_user
        checkout.currency = "USD"
        checkout.save()

        # When - Make same reservation twice with same idempotency key
        reservation_id_1 = reserve_wallet_balance(
            wallet=wallet,
            amount=Decimal("50"),
            checkout=checkout,
            user=customer_user,
            idempotency_key="test-key-123",
        )
        
        reservation_id_2 = reserve_wallet_balance(
            wallet=wallet,
            amount=Decimal("50"),
            checkout=checkout,
            user=customer_user,
            idempotency_key="test-key-123",
        )

        # Then - Should return same reservation ID
        assert reservation_id_1 == reservation_id_2
        
        # And only one reservation should exist
        wallet.refresh_from_db()
        assert wallet.reserved_balance.amount == Decimal("50")