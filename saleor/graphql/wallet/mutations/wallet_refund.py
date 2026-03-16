"""Refund to wallet mutation."""

import graphene
from decimal import Decimal
from django.core.exceptions import ValidationError

from ....order import models as order_models
from ....permission.enums import PaymentPermissions
from ....wallet.error_codes import WalletErrorCode
from ....wallet.utils import get_or_create_wallet, refund_to_wallet
from ...app.dataloaders import get_app_promise
from ...core import ResolveInfo
from ...core.doc_category import DOC_CATEGORY_WALLET
from ...core.mutations import BaseMutation
from ...core.types import WalletError
from ..types import Wallet


class WalletRefund(BaseMutation):
    """Refund amount to wallet."""

    wallet = graphene.Field(
        Wallet,
        description="Updated wallet.",
    )

    class Arguments:
        order_id = graphene.ID(
            required=True,
            description="ID of the order to refund from.",
        )
        amount = graphene.String(
            required=True,
            description="Amount to refund.",
        )
        reason = graphene.String(
            description="Reason for refund.",
        )

    class Meta:
        description = "Refund amount back to wallet."
        doc_category = DOC_CATEGORY_WALLET
        permissions = (PaymentPermissions.HANDLE_PAYMENTS,)
        error_type_class = WalletError
        error_type_field = "wallet_errors"

    @classmethod
    def perform_mutation(cls, _root, info: ResolveInfo, /, **data):
        """Refund to wallet."""
        order_id = cls.get_global_id_or_error(
            data["order_id"],
            only_type="Order",
            field="order_id",
        )

        try:
            order = order_models.Order.objects.get(pk=order_id)
        except order_models.Order.DoesNotExist:
            raise ValidationError(
                {
                    "order_id": ValidationError(
                        "Order not found.",
                        code=WalletErrorCode.ORDER_NOT_FOUND.value,
                    )
                }
            )

        if not order.user:
            raise ValidationError(
                {
                    "order_id": ValidationError(
                        "Order has no associated user.",
                        code=WalletErrorCode.INVALID_ORDER_STATE.value,
                    )
                }
            )

        amount = Decimal(str(data["amount"]))
        if amount <= 0:
            raise ValidationError(
                {
                    "amount": ValidationError(
                        "Refund amount must be positive.",
                        code=WalletErrorCode.INVALID_AMOUNT.value,
                    )
                }
            )

        reason = data.get("reason", "Order refund")

        # Get or create wallet
        wallet = get_or_create_wallet(
            user=order.user,
            currency=order.currency,
        )

        user = info.context.user
        app = get_app_promise(info.context).get()

        try:
            refund_to_wallet(
                wallet=wallet,
                amount=amount,
                user=user,
                app=app,
                order=order,
                reason=reason,
                idempotency_key=f"order_{order.pk}_refund_{amount}",
            )
        except ValidationError as e:
            raise e

        wallet.refresh_from_db()
        return WalletRefund(wallet=wallet)
