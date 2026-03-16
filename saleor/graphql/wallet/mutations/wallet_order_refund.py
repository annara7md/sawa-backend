"""Refund order amount to wallet mutation."""

from decimal import Decimal
from typing import cast

import graphene
from django.core.exceptions import ValidationError

from ....core.tracing import traced_atomic_transaction
from ....order import models as order_models
from ....order.wallet_integration import process_wallet_refund
from ....permission.enums import PaymentPermissions
from ....wallet.error_codes import WalletErrorCode
from ...core.descriptions import ADDED_IN_320
from ...core.doc_category import DOC_CATEGORY_WALLET
from ...core.mutations import BaseMutation
from ...core.types import WalletError
from ...order.types import Order as OrderType


class WalletOrderRefund(BaseMutation):
    """Refund order amount to customer's wallet."""

    order = graphene.Field(OrderType, description="Updated order.")

    class Arguments:
        order_id = graphene.ID(
            required=True,
            description="ID of the order to refund.",
        )
        amount = graphene.String(
            required=True,
            description="Amount to refund to wallet.",
        )
        reason = graphene.String(
            description="Reason for the refund.",
            default_value="Order refund",
        )

    class Meta:
        description = "Refund order amount to customer's wallet." + ADDED_IN_320
        doc_category = DOC_CATEGORY_WALLET
        error_type_class = WalletError
        error_type_field = "wallet_errors"
        permissions = (PaymentPermissions.HANDLE_PAYMENTS,)

    @classmethod
    def perform_mutation(cls, _root, info, /, **data):
        order_id = data["order_id"]
        amount = data["amount"]
        reason = data.get("reason", "Order refund")
        user = info.context.user
        app = info.context.app

        # Get order
        order = cast(
            order_models.Order,
            cls.get_node_or_error(
                info,
                order_id,
                only_type=OrderType,
                field="order_id",
            ),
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

        # Check if order has a user
        if not order.user:
            raise ValidationError(
                {
                    "order_id": ValidationError(
                        "Cannot refund to wallet: order has no associated user.",
                        code=WalletErrorCode.WALLET_NOT_FOUND.value,
                    )
                }
            )

        # Validate refund amount doesn't exceed order total
        if amount > order.total.gross.amount:
            raise ValidationError(
                {
                    "amount": ValidationError(
                        f"Refund amount cannot exceed order total of {order.total.gross.amount}.",
                        code=WalletErrorCode.REFUND_AMOUNT_EXCEEDS_PAYMENT.value,
                    )
                }
            )

        # Process wallet refund
        with traced_atomic_transaction():
            success = process_wallet_refund(
                order=order,
                amount=amount,
                user=user,
                app=app,
                reason=reason,
            )

            if not success:
                raise ValidationError(
                    {
                        "amount": ValidationError(
                            "Failed to process wallet refund.",
                            code=WalletErrorCode.REFUND_NOT_ALLOWED.value,
                        )
                    }
                )

        return WalletOrderRefund(order=order)