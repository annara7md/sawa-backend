"""Explicit wallet credit mutation."""

from decimal import Decimal

import graphene
from django.core.exceptions import ValidationError

from ....permission.enums import PaymentPermissions
from ....wallet import models
from ....wallet.error_codes import WalletErrorCode
from ....wallet.utils import credit_wallet
from ...app.dataloaders import get_app_promise
from ...core import ResolveInfo
from ...core.doc_category import DOC_CATEGORY_WALLET
from ...core.mutations import BaseMutation
from ...core.types import WalletError
from ..types import Wallet, WalletEntry


class WalletCredit(BaseMutation):
    """Credit a wallet balance explicitly."""

    wallet = graphene.Field(Wallet, description="Updated wallet.")
    entry = graphene.Field(WalletEntry, description="Created wallet ledger entry.")

    class Arguments:
        wallet_id = graphene.ID(
            required=True,
            description="ID of the wallet to credit.",
        )
        amount = graphene.String(
            required=True,
            description="Positive amount to credit.",
        )
        reason = graphene.String(
            required=True,
            description="Reason for the wallet credit.",
        )
        note = graphene.String(description="Additional note.")

    class Meta:
        description = "Credit wallet balance."
        doc_category = DOC_CATEGORY_WALLET
        permissions = (PaymentPermissions.HANDLE_PAYMENTS,)
        error_type_class = WalletError
        error_type_field = "wallet_errors"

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

        amount = Decimal(str(data["amount"]))
        reason = data["reason"]
        note = data.get("note", "")
        user = info.context.user
        app = get_app_promise(info.context).get()

        entry = credit_wallet(
            wallet=wallet,
            amount=amount,
            user=user,
            app=app,
            reason=reason,
            note=note,
        )

        wallet.refresh_from_db()
        return WalletCredit(wallet=wallet, entry=entry)
