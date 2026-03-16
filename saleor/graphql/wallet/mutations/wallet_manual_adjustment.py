"""Manual wallet adjustment mutation (staff only)."""

import graphene
from decimal import Decimal
from django.core.exceptions import ValidationError

from ....permission.enums import PaymentPermissions
from ....wallet import models
from ....wallet.error_codes import WalletErrorCode
from ....wallet.utils import create_manual_adjustment
from ...app.dataloaders import get_app_promise
from ...core import ResolveInfo
from ...core.doc_category import DOC_CATEGORY_WALLET
from ...core.mutations import BaseMutation
from ...core.types import WalletError
from ..types import Wallet


class WalletManualAdjustment(BaseMutation):
    """Create manual wallet balance adjustment (staff only)."""

    wallet = graphene.Field(
        Wallet,
        description="Updated wallet.",
    )

    class Arguments:
        wallet_id = graphene.ID(
            required=True,
            description="ID of the wallet to adjust.",
        )
        amount = graphene.String(
            required=True,
            description="Amount to adjust (positive = credit, negative = debit).",
        )
        reason = graphene.String(
            required=True,
            description="Reason for adjustment (required).",
        )
        note = graphene.String(
            description="Additional note.",
        )

    class Meta:
        description = "Create manual wallet balance adjustment. Staff only."
        doc_category = DOC_CATEGORY_WALLET
        permissions = (PaymentPermissions.HANDLE_PAYMENTS,)
        error_type_class = WalletError
        error_type_field = "wallet_errors"

    @classmethod
    def perform_mutation(cls, _root, info: ResolveInfo, /, **data):
        """Create manual adjustment."""
        wallet_id = cls.get_global_id_or_error(
            data["wallet_id"],
            only_type=Wallet,
            field="wallet_id",
        )

        try:
            wallet = models.Wallet.objects.get(pk=wallet_id)
        except models.Wallet.DoesNotExist:
            raise ValidationError(
                {
                    "wallet_id": ValidationError(
                        "Wallet not found.",
                        code=WalletErrorCode.WALLET_NOT_FOUND.value,
                    )
                }
            )

        amount = Decimal(str(data["amount"]))
        reason = data["reason"]
        note = data.get("note", "")

        user = info.context.user
        app = get_app_promise(info.context).get()

        try:
            create_manual_adjustment(
                wallet=wallet,
                amount=amount,
                user=user,
                app=app,
                reason=reason,
                note=note,
            )
        except ValidationError as e:
            raise e

        wallet.refresh_from_db()
        return WalletManualAdjustment(wallet=wallet)
