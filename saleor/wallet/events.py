"""Wallet event creation functions.

All wallet events are immutable and provide audit trail.
"""

from collections.abc import Iterable
from decimal import Decimal
from typing import TYPE_CHECKING

from ..account.models import User
from ..app.models import App
from . import WalletEvents
from .models import Wallet, WalletEvent, WalletTopUpRequest

if TYPE_CHECKING:
    from ..checkout.models import Checkout
    from ..order.models import Order


def wallet_credited_event(
    wallet: Wallet,
    amount: Decimal,
    user: User | None,
    app: App | None,
    topup_request: WalletTopUpRequest | None = None,
    reason: str = "",
) -> WalletEvent:
    """Create event when wallet is credited."""
    return WalletEvent.objects.create(
        wallet=wallet,
        user=user,
        app=app,
        topup_request=topup_request,
        type=WalletEvents.CREDITED,
        parameters={
            "amount": str(amount),
            "currency": wallet.currency,
            "balance_after": str(wallet.current_balance_amount),
            "reason": reason,
        },
    )


def wallet_debited_event(
    wallet: Wallet,
    amount: Decimal,
    user: User | None,
    app: App | None,
    order: "Order | None" = None,
    checkout: "Checkout | None" = None,
    reason: str = "",
) -> WalletEvent:
    """Create event when wallet is debited."""
    return WalletEvent.objects.create(
        wallet=wallet,
        user=user,
        app=app,
        order=order,
        checkout=checkout,
        type=WalletEvents.DEBITED,
        parameters={
            "amount": str(amount),
            "currency": wallet.currency,
            "balance_after": str(wallet.current_balance_amount),
            "reason": reason,
        },
    )


def wallet_reserved_event(
    wallet: Wallet,
    amount: Decimal,
    user: User | None,
    app: App | None,
    checkout: "Checkout | None" = None,
) -> WalletEvent:
    """Create event when wallet balance is reserved."""
    return WalletEvent.objects.create(
        wallet=wallet,
        user=user,
        app=app,
        checkout=checkout,
        type=WalletEvents.RESERVED,
        parameters={
            "amount": str(amount),
            "currency": wallet.currency,
            "reserved_after": str(wallet.reserved_balance_amount),
            "spendable_after": str(wallet.spendable_balance_amount),
        },
    )


def wallet_reservation_released_event(
    wallet: Wallet,
    amount: Decimal,
    user: User | None,
    app: App | None,
    checkout: "Checkout | None" = None,
    reason: str = "",
) -> WalletEvent:
    """Create event when wallet reservation is released."""
    return WalletEvent.objects.create(
        wallet=wallet,
        user=user,
        app=app,
        checkout=checkout,
        type=WalletEvents.RESERVATION_RELEASED,
        parameters={
            "amount": str(amount),
            "currency": wallet.currency,
            "reserved_after": str(wallet.reserved_balance_amount),
            "spendable_after": str(wallet.spendable_balance_amount),
            "reason": reason,
        },
    )


def wallet_refunded_event(
    wallet: Wallet,
    amount: Decimal,
    user: User | None,
    app: App | None,
    order: "Order | None" = None,
    reason: str = "",
) -> WalletEvent:
    """Create event when amount is refunded to wallet."""
    return WalletEvent.objects.create(
        wallet=wallet,
        user=user,
        app=app,
        order=order,
        type=WalletEvents.REFUNDED,
        parameters={
            "amount": str(amount),
            "currency": wallet.currency,
            "balance_after": str(wallet.current_balance_amount),
            "reason": reason,
        },
    )


def wallet_topup_requested_event(
    wallet: Wallet,
    topup_request: WalletTopUpRequest,
    user: User | None,
    app: App | None,
) -> WalletEvent:
    """Create event when top-up is requested."""
    return WalletEvent.objects.create(
        wallet=wallet,
        user=user,
        app=app,
        topup_request=topup_request,
        type=WalletEvents.TOPUP_REQUESTED,
        parameters={
            "amount": str(topup_request.amount_value),
            "currency": wallet.currency,
            "bank_reference": topup_request.bank_reference,
            "customer_note": topup_request.customer_note,
        },
    )


def wallet_topup_approved_event(
    wallet: Wallet,
    topup_request: WalletTopUpRequest,
    user: User | None,
    app: App | None,
) -> WalletEvent:
    """Create event when top-up is approved."""
    return WalletEvent.objects.create(
        wallet=wallet,
        user=user,
        app=app,
        topup_request=topup_request,
        type=WalletEvents.TOPUP_APPROVED,
        parameters={
            "amount": str(topup_request.amount_value),
            "currency": wallet.currency,
            "balance_after": str(wallet.current_balance_amount),
            "staff_note": topup_request.staff_note,
        },
    )


def wallet_topup_rejected_event(
    wallet: Wallet,
    topup_request: WalletTopUpRequest,
    user: User | None,
    app: App | None,
) -> WalletEvent:
    """Create event when top-up is rejected."""
    return WalletEvent.objects.create(
        wallet=wallet,
        user=user,
        app=app,
        topup_request=topup_request,
        type=WalletEvents.TOPUP_REJECTED,
        parameters={
            "amount": str(topup_request.amount_value),
            "currency": wallet.currency,
            "rejection_reason": topup_request.rejection_reason,
            "staff_note": topup_request.staff_note,
        },
    )


def wallet_manual_adjustment_event(
    wallet: Wallet,
    amount: Decimal,
    user: User | None,
    app: App | None,
    reason: str = "",
) -> WalletEvent:
    """Create event for manual balance adjustment."""
    return WalletEvent.objects.create(
        wallet=wallet,
        user=user,
        app=app,
        type=WalletEvents.MANUAL_ADJUSTMENT,
        parameters={
            "amount": str(amount),
            "currency": wallet.currency,
            "balance_after": str(wallet.current_balance_amount),
            "reason": reason,
        },
    )


def wallet_note_added_event(
    wallet: Wallet,
    user: User | None,
    app: App | None,
    message: str,
) -> WalletEvent:
    """Create event when note is added to wallet."""
    return WalletEvent.objects.create(
        wallet=wallet,
        user=user,
        app=app,
        type=WalletEvents.NOTE_ADDED,
        parameters={"message": message},
    )
