"""Create wallet top-up request mutation."""

import graphene
from django.core.exceptions import ValidationError

from ....permission.auth_filters import AuthorizationFilters
from ....wallet import models
from ....wallet.utils import create_topup_request, get_or_create_wallet
from ...app.dataloaders import get_app_promise
from ...core import ResolveInfo
from ...core.doc_category import DOC_CATEGORY_WALLET
from ...core.mutations import BaseMutation
from ...core.types import BaseInputObjectType, WalletError
from ...core.validators import validate_price_precision
from ..types import WalletTopUpRequest


class WalletTopUpRequestCreateInput(BaseInputObjectType):
    """Input for creating wallet top-up request."""

    currency = graphene.String(
        required=True,
        description="Currency code for the wallet.",
    )
    amount = graphene.String(
        required=True,
        description="Amount to top up.",
    )
    bank_reference = graphene.String(
        description="External bank transfer reference number.",
    )
    customer_note = graphene.String(
        description="Note from customer about this top-up.",
    )

    class Meta:
        doc_category = DOC_CATEGORY_WALLET


class WalletTopUpRequestCreate(BaseMutation):
    """Create wallet top-up request."""

    topup_request = graphene.Field(
        WalletTopUpRequest,
        description="Created top-up request.",
    )

    class Arguments:
        input = WalletTopUpRequestCreateInput(
            required=True,
            description="Fields required to create a wallet top-up request.",
        )

    class Meta:
        description = "Create wallet top-up request."
        doc_category = DOC_CATEGORY_WALLET
        permissions = (AuthorizationFilters.AUTHENTICATED_USER,)
        error_type_class = WalletError
        error_type_field = "wallet_errors"

    @classmethod
    def perform_mutation(cls, _root, info: ResolveInfo, /, **data):
        """Create top-up request."""
        user = info.context.user
        if not user or not user.is_authenticated:
            raise ValidationError(
                {
                    "user": ValidationError(
                        "User must be authenticated.",
                        code="permission_denied",
                    )
                }
            )

        input_data = data.get("input")
        currency = input_data["currency"]
        amount = input_data["amount"]
        bank_reference = input_data.get("bank_reference", "")
        customer_note = input_data.get("customer_note", "")

        # Validate amount
        if amount <= 0:
            raise ValidationError(
                {
                    "amount": ValidationError(
                        "Amount must be positive.",
                        code="invalid_amount",
                    )
                }
            )

        try:
            validate_price_precision(amount, currency)
        except ValidationError as e:
            e.code = "invalid_amount"
            raise ValidationError({"amount": e}) from e

        # Get or create wallet
        wallet = get_or_create_wallet(user=user, currency=currency)

        # Create top-up request
        app = get_app_promise(info.context).get()
        topup_request = create_topup_request(
            wallet=wallet,
            amount=amount,
            bank_reference=bank_reference,
            customer_note=customer_note,
            user=user,
            app=app,
        )

        return WalletTopUpRequestCreate(topup_request=topup_request)
