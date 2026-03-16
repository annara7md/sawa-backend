"""Refund amount to a specific wallet from a specific order."""

from decimal import Decimal

import graphene
from django.core.exceptions import ValidationError

from ....order import models as order_models
from ....permission.enums import PaymentPermissions
from ....wallet import models
from ....wallet.error_codes import WalletErrorCode
from ....wallet.utils import refund_to_wallet
from ...app.dataloaders import get_app_promise
from ...core import ResolveInfo
from ...core.doc_category import DOC_CATEGORY_WALLET
from ...core.mutations import BaseMutation
from ...core.types import WalletError
from ..types import Wallet, WalletEntry


class WalletRefundForWallet(BaseMutation):
    """Refund an order amount to the currently selected wallet."""

    wallet = graphene.Field(Wallet, description="Updated wallet.")
    entry = graphene.Field(WalletEntry, description="Created refund entry.")

    class Arguments:
        wallet_id = graphene.ID(
            required=True,
            description="ID of the wallet to refund into.",
        )
        amount = graphene.String(
            required=True,
            description="Positive refund amount.",
        )
        order_id = graphene.ID(
            description="ID of the order to refund from.",
        )
        order_number = graphene.String(
            description="Human-friendly order number to refund from.",
        )
        reason = graphene.String(
            description="Reason for refund.",
        )
        note = graphene.String(
            description="Additional note.",
        )

    class Meta:
        description = "Refund an order amount into a specific wallet."
        doc_category = DOC_CATEGORY_WALLET
        permissions = (PaymentPermissions.HANDLE_PAYMENTS,)
        error_type_class = WalletError
        error_type_field = "wallet_errors"

    @classmethod
    def _get_order(cls, data):
        order_id = data.get("order_id")
        order_number = data.get("order_number")

        if bool(order_id) == bool(order_number):
            raise ValidationError(
                {
                    "order_number": ValidationError(
                        "Provide exactly one of orderId or orderNumber.",
                        code=WalletErrorCode.REQUIRED.value,
                    )
                }
            )

        if order_id:
            order_pk = cls.get_global_id_or_error(
                order_id,
                only_type="Order",
                field="order_id",
            )
            return order_models.Order.objects.filter(pk=order_pk).first()

        return order_models.Order.objects.filter(number=order_number).first()

    @classmethod
    def perform_mutation(cls, _root, info: ResolveInfo, /, **data):
        wallet_id = cls.get_global_id_or_error(
            data["wallet_id"],
            only_type=Wallet,
            field="wallet_id",
        )

        try:
            wallet = models.Wallet.objects.get(pk=wallet_id)
        except models.Wallet.DoesNotExist as exc:
            raise ValidationError(
                {
                    "wallet_id": ValidationError(
                        "Wallet not found.",
                        code=WalletErrorCode.WALLET_NOT_FOUND.value,
                    )
                }
            ) from exc

        order = cls._get_order(data)
        if not order:
            raise ValidationError(
                {
                    "order_number": ValidationError(
                        "Order not found.",
                        code=WalletErrorCode.ORDER_NOT_FOUND.value,
                    )
                }
            )

        if not order.user:
            raise ValidationError(
                {
                    "order_number": ValidationError(
                        "Order has no associated user.",
                        code=WalletErrorCode.INVALID_ORDER_STATE.value,
                    )
                }
            )

        if order.user_id != wallet.user_id:
            raise ValidationError(
                {
                    "order_number": ValidationError(
                        "Order belongs to a different customer than this wallet.",
                        code=WalletErrorCode.INVALID_ORDER_STATE.value,
                    )
                }
            )

        if order.currency != wallet.currency:
            raise ValidationError(
                {
                    "order_number": ValidationError(
                        "Order currency does not match wallet currency.",
                        code=WalletErrorCode.CURRENCY_MISMATCH.value,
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
        note = data.get("note", "")
        user = info.context.user
        app = get_app_promise(info.context).get()

        entry = refund_to_wallet(
            wallet=wallet,
            amount=amount,
            user=user,
            app=app,
            order=order,
            reason=reason,
            note=note,
            idempotency_key=f"wallet_{wallet.pk}_order_{order.pk}_refund_{amount}",
        )

        wallet.refresh_from_db()
        return WalletRefundForWallet(wallet=wallet, entry=entry)
