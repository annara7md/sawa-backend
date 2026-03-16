"""Reject wallet top-up request mutation."""

import graphene
from django.core.exceptions import ValidationError

from ....permission.enums import PaymentPermissions
from ....wallet import models
from ....wallet.error_codes import WalletErrorCode
from ....wallet.utils import reject_topup_request
from ...app.dataloaders import get_app_promise
from ...core import ResolveInfo
from ...core.doc_category import DOC_CATEGORY_WALLET
from ...core.mutations import BaseMutation
from ...core.types import WalletError
from ..types import WalletTopUpRequest


class WalletTopUpReject(BaseMutation):
    """Reject wallet top-up request."""

    topup_request = graphene.Field(
        WalletTopUpRequest,
        description="Rejected top-up request.",
    )

    class Arguments:
        id = graphene.ID(
            required=True,
            description="ID of the top-up request to reject.",
        )
        rejection_reason = graphene.String(
            required=True,
            description="Reason for rejection (visible to customer).",
        )
        staff_note = graphene.String(
            description="Internal note from staff reviewer.",
        )

    class Meta:
        description = "Reject wallet top-up request."
        doc_category = DOC_CATEGORY_WALLET
        permissions = (PaymentPermissions.HANDLE_PAYMENTS,)
        error_type_class = WalletError
        error_type_field = "wallet_errors"

    @classmethod
    def perform_mutation(cls, _root, info: ResolveInfo, /, **data):
        """Reject top-up request."""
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
        rejection_reason = data["rejection_reason"]
        staff_note = data.get("staff_note", "")

        try:
            reject_topup_request(
                topup_request=topup_request,
                user=user,
                app=app,
                rejection_reason=rejection_reason,
                staff_note=staff_note,
            )
        except ValidationError as e:
            raise e

        topup_request.refresh_from_db()
        return WalletTopUpReject(topup_request=topup_request)
