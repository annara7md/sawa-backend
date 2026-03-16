"""Apply wallet balance to checkout mutation."""

from decimal import Decimal
from typing import cast

import graphene
from django.core.exceptions import ValidationError

from ....checkout.error_codes import CheckoutErrorCode
from ....checkout.fetch import fetch_checkout_info, fetch_checkout_lines
from ....checkout.models import Checkout
from ....core.tracing import traced_atomic_transaction
from ....permission.enums import PaymentPermissions
from ....wallet import models as wallet_models
from ....wallet.error_codes import WalletErrorCode
from ....wallet.utils import reserve_wallet_balance
from ...checkout.types import Checkout as CheckoutType
from ...core.descriptions import ADDED_IN_320
from ...core.doc_category import DOC_CATEGORY_WALLET
from ...core.mutations import BaseMutation
from ...core.types import WalletError
from ...plugins.dataloaders import get_plugin_manager_promise


class WalletApplyToCheckout(BaseMutation):
    """Apply wallet balance to checkout."""

    checkout = graphene.Field(CheckoutType, description="Updated checkout.")

    class Arguments:
        checkout_id = graphene.ID(
            required=True,
            description="ID of the checkout to apply wallet to.",
        )
        amount = graphene.String(
            required=True,
            description="Amount to reserve from wallet.",
        )

    class Meta:
        description = "Apply wallet balance to checkout." + ADDED_IN_320
        doc_category = DOC_CATEGORY_WALLET
        error_type_class = WalletError
        error_type_field = "wallet_errors"

    @classmethod
    def perform_mutation(cls, _root, info, /, **data):
        checkout_id = data["checkout_id"]
        amount = data["amount"]
        user = info.context.user

        if not user or not user.is_authenticated:
            raise ValidationError(
                {
                    "checkout_id": ValidationError(
                        "You must be logged in to use wallet.",
                        code=WalletErrorCode.PERMISSION_DENIED.value,
                    )
                }
            )

        # Get checkout
        checkout = cast(
            Checkout,
            cls.get_node_or_error(
                info,
                checkout_id,
                only_type=CheckoutType,
                field="checkout_id",
                code=CheckoutErrorCode.NOT_FOUND.value,
            ),
        )

        # Verify checkout belongs to user
        if checkout.user_id != user.id:
            raise ValidationError(
                {
                    "checkout_id": ValidationError(
                        "This checkout does not belong to you.",
                        code=CheckoutErrorCode.INVALID.value,
                    )
                }
            )

        # Validate amount
        if amount <= Decimal("0"):
            raise ValidationError(
                {
                    "amount": ValidationError(
                        "Amount must be greater than zero.",
                        code=WalletErrorCode.INVALID_AMOUNT.value,
                    )
                }
            )

        # Get wallet
        try:
            wallet = wallet_models.Wallet.objects.get(
                user=user,
                currency=checkout.currency,
                is_active=True,
            )
        except wallet_models.Wallet.DoesNotExist:
            raise ValidationError(
                {
                    "amount": ValidationError(
                        f"No active wallet found for currency {checkout.currency}.",
                        code=WalletErrorCode.WALLET_NOT_FOUND.value,
                    )
                }
            )

        # Reserve wallet balance
        with traced_atomic_transaction():
            # Release existing reservation if any
            if checkout.wallet_reservation_id:
                from ....wallet.utils import release_wallet_reservation

                try:
                    release_wallet_reservation(
                        wallet=wallet,
                        reservation_id=checkout.wallet_reservation_id,
                        user=user,
                    )
                except Exception:
                    pass  # Ignore if reservation doesn't exist

            # Create new reservation
            reservation_id = reserve_wallet_balance(
                wallet=wallet,
                amount=amount,
                checkout=checkout,
                user=user,
            )

            # Update checkout
            checkout.wallet_amount = amount
            checkout.wallet_reservation_id = reservation_id
            checkout.save(update_fields=["wallet_amount", "wallet_reservation_id"])

        # Fetch updated checkout info
        manager = get_plugin_manager_promise(info.context).get()
        lines, _ = fetch_checkout_lines(checkout)
        checkout_info = fetch_checkout_info(checkout, lines, manager)

        return WalletApplyToCheckout(checkout=checkout_info)
