"""Remove wallet balance from checkout mutation."""

from typing import cast

import graphene
from django.core.exceptions import ValidationError

from ....checkout.error_codes import CheckoutErrorCode
from ....checkout.fetch import fetch_checkout_info, fetch_checkout_lines
from ....checkout.models import Checkout
from ....core.tracing import traced_atomic_transaction
from ....wallet import models as wallet_models
from ....wallet.error_codes import WalletErrorCode
from ....wallet.utils import release_wallet_reservation
from ...checkout.types import Checkout as CheckoutType
from ...core.descriptions import ADDED_IN_320
from ...core.doc_category import DOC_CATEGORY_WALLET
from ...core.mutations import BaseMutation
from ...core.types import WalletError
from ...plugins.dataloaders import get_plugin_manager_promise


class WalletRemoveFromCheckout(BaseMutation):
    """Remove wallet balance from checkout."""

    checkout = graphene.Field(CheckoutType, description="Updated checkout.")

    class Arguments:
        checkout_id = graphene.ID(
            required=True,
            description="ID of the checkout to remove wallet from.",
        )

    class Meta:
        description = "Remove wallet balance from checkout." + ADDED_IN_320
        doc_category = DOC_CATEGORY_WALLET
        error_type_class = WalletError
        error_type_field = "wallet_errors"

    @classmethod
    def perform_mutation(cls, _root, info, /, **data):
        checkout_id = data["checkout_id"]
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

        # Check if wallet is applied
        if not checkout.wallet_reservation_id:
            raise ValidationError(
                {
                    "checkout_id": ValidationError(
                        "No wallet balance applied to this checkout.",
                        code=WalletErrorCode.RESERVATION_NOT_FOUND.value,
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
                    "checkout_id": ValidationError(
                        f"No active wallet found for currency {checkout.currency}.",
                        code=WalletErrorCode.WALLET_NOT_FOUND.value,
                    )
                }
            )

        # Release reservation
        with traced_atomic_transaction():
            release_wallet_reservation(
                wallet=wallet,
                reservation_id=checkout.wallet_reservation_id,
                user=user,
            )

            # Update checkout
            checkout.wallet_amount = None
            checkout.wallet_reservation_id = None
            checkout.save(update_fields=["wallet_amount", "wallet_reservation_id"])

        # Fetch updated checkout info
        manager = get_plugin_manager_promise(info.context).get()
        lines, _ = fetch_checkout_lines(checkout)
        checkout_info = fetch_checkout_info(checkout, lines, manager)

        return WalletRemoveFromCheckout(checkout=checkout_info)
