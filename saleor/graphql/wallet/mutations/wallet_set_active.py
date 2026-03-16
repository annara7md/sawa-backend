"""Wallet active state mutation."""

import graphene
from django.core.exceptions import ValidationError

from ....permission.enums import PaymentPermissions
from ....wallet import models
from ....wallet.error_codes import WalletErrorCode
from ...core import ResolveInfo
from ...core.doc_category import DOC_CATEGORY_WALLET
from ...core.mutations import BaseMutation
from ...core.types import WalletError
from ..types import Wallet


class WalletSetActive(BaseMutation):
    """Set wallet active state explicitly."""

    wallet = graphene.Field(Wallet, description="Updated wallet.")

    class Arguments:
        wallet_id = graphene.ID(
            required=True,
            description="ID of the wallet to update.",
        )
        is_active = graphene.Boolean(
            required=True,
            description="Target active state for the wallet.",
        )

    class Meta:
        description = "Activate or deactivate wallet."
        doc_category = DOC_CATEGORY_WALLET
        permissions = (PaymentPermissions.HANDLE_PAYMENTS,)
        error_type_class = WalletError
        error_type_field = "wallet_errors"

    @classmethod
    def perform_mutation(cls, _root, _info: ResolveInfo, /, **data):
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

        wallet.is_active = data["is_active"]
        wallet.save(update_fields=["is_active", "updated_at"])
        wallet.refresh_from_db()
        return WalletSetActive(wallet=wallet)
