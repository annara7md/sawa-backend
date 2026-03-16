"""Approve wallet top-up request mutation."""

import graphene
from django.core.exceptions import ValidationError

from ....permission.enums import PaymentPermissions
from ....wallet import models
from ....wallet.error_codes import WalletErrorCode
from ....wallet.utils import approve_topup_request
from ...app.dataloaders import get_app_promise
from ...core import ResolveInfo
from ...core.doc_category import DOC_CATEGORY_WALLET
from ...core.mutations import BaseMutation
from ...core.types import WalletError
from ..types import WalletTopUpRequest


class WalletTopUpApprove(BaseMutation):
    """Approve wallet top-up request."""

    topup_request = graphene.Field(
        WalletTopUpRequest,
        description="Approved top-up request.",
    )

    class Arguments:
        id = graphene.ID(
            required=True,
            description="ID of the top-up request to approve.",
        )
        staff_note = graphene.String(
            description="Internal note from staff reviewer.",
        )

    class Meta:
        description = "Approve wallet top-up request and credit wallet."
        doc_category = DOC_CATEGORY_WALLET
        permissions = (PaymentPermissions.HANDLE_PAYMENTS,)
        error_type_class = WalletError
        error_type_field = "wallet_errors"

    @classmethod
    def perform_mutation(cls, _root, info: ResolveInfo, /, **data):
        """Approve top-up request."""
        topup_id = cls.get_global_id_or_error(
            data["id"],
            only_type=WalletTopUpRequest,
            field="id",
        )

        try:
            topup_request = models.WalletTopUpRequest.objects.get(pk=topup_id)
        except models.WalletTopUpRequest.DoesNotExist:
            raise ValidationError(
                {
                    "id": ValidationError(
                        "Top-up request not found.",
                        code=WalletErrorCode.TOPUP_NOT_FOUND.value,
                    )
                }
            )

        user = info.context.user
        app = get_app_promise(info.context).get()
        staff_note = data.get("staff_note", "")

        try:
            approve_topup_request(
                topup_request=topup_request,
                user=user,
                app=app,
                staff_note=staff_note,
            )
        except ValidationError as e:
            # Re-raise with proper error codes
            raise e

        topup_request.refresh_from_db()
        return WalletTopUpApprove(topup_request=topup_request)
