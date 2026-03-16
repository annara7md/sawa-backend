"""Wallet integration for order operations."""

import logging
from decimal import Decimal
from typing import TYPE_CHECKING, Optional

from ..core.tracing import traced_atomic_transaction
from ..wallet import models as wallet_models
from ..wallet.utils import refund_to_wallet

if TYPE_CHECKING:
    from ..account.models import User
    from ..app.models import App
    from .models import Order

logger = logging.getLogger(__name__)


@traced_atomic_transaction()
def process_wallet_refund(
    order: "Order",
    amount: Decimal,
    user: Optional["User"] = None,
    app: Optional["App"] = None,
    reason: str = "Order refund",
) -> bool:
    """
    Process refund to user's wallet.
    
    Args:
        order: The order being refunded
        amount: Amount to refund
        user: User performing the refund (staff/admin)
        app: App performing the refund
        reason: Reason for the refund
        
    Returns:
        True if refund was processed successfully, False otherwise
    """
    if not order.user:
        logger.warning(f"Cannot refund to wallet for order {order.id}: no user associated")
        return False
        
    if amount <= Decimal("0"):
        logger.warning(f"Cannot refund non-positive amount {amount} to wallet")
        return False
    
    try:
        # Get or create wallet for the order's user and currency
        wallet, created = wallet_models.Wallet.objects.get_or_create(
            user=order.user,
            currency=order.currency,
            defaults={
                "is_active": True,
            }
        )
        
        if created:
            logger.info(f"Created new wallet for user {order.user.id} in {order.currency}")
        
        # Process the refund
        refund_to_wallet(
            wallet=wallet,
            amount=amount,
            order=order,
            user=user or order.user,
            app=app,
            reason=reason,
        )
        
        logger.info(
            f"Successfully refunded {amount} {order.currency} to wallet "
            f"for order {order.id}, user {order.user.id}"
        )
        return True
        
    except Exception as e:
        logger.error(
            f"Failed to process wallet refund for order {order.id}: {e}",
            exc_info=True
        )
        return False


def get_wallet_payment_amount(order: "Order") -> Decimal:
    """
    Get the amount paid using wallet for this order.
    
    Args:
        order: The order to check
        
    Returns:
        Amount paid using wallet, or Decimal("0") if none
    """
    if not order.user:
        return Decimal("0")
    
    try:
        # Check wallet entries for this order
        wallet_entries = wallet_models.WalletEntry.objects.filter(
            wallet__user=order.user,
            wallet__currency=order.currency,
            order=order,
            entry_type="debit",
        )
        
        total_wallet_payment = sum(
            entry.amount_value for entry in wallet_entries
        )
        
        return Decimal(str(total_wallet_payment))
        
    except Exception as e:
        logger.error(f"Failed to get wallet payment amount for order {order.id}: {e}")
        return Decimal("0")


def can_refund_to_wallet(order: "Order") -> bool:
    """
    Check if order can be refunded to wallet.
    
    Args:
        order: The order to check
        
    Returns:
        True if order can be refunded to wallet
    """
    # Must have a user
    if not order.user:
        return False
    
    # Check if user has an active wallet in the order currency
    try:
        wallet_models.Wallet.objects.get(
            user=order.user,
            currency=order.currency,
            is_active=True,
        )
        return True
    except wallet_models.Wallet.DoesNotExist:
        # Can create a new wallet for refund
        return True