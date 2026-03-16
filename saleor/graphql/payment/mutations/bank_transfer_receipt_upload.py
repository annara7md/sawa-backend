import graphene
from django.core.exceptions import ValidationError

from ...core import ResolveInfo
from ...core.doc_category import DOC_CATEGORY_PAYMENTS
from ...core.mutations import BaseMutation
from ...core.types.common import Error
from ....payment.gateways.bank_transfer.models import BankTransferReceipt
from ....payment.models import Payment


class BankTransferReceiptUploadError(Error):
    code = graphene.String(description="Error code.", required=True)

    class Meta:
        doc_category = DOC_CATEGORY_PAYMENTS


class BankTransferReceiptUpload(BaseMutation):
    """Upload a bank transfer receipt for a payment.

    The customer uploads a transfer receipt image after making a bank transfer.
    This creates a BankTransferReceipt record linked to the payment,
    which the admin can then review and confirm.
    """

    payment_id = graphene.ID(description="ID of the payment.")
    receipt_url = graphene.String(description="URL of the uploaded receipt image.")

    class Arguments:
        payment_id = graphene.ID(
            required=True,
            description="ID of the payment to attach the receipt to.",
        )
        receipt = graphene.String(
            required=True,
            description="Base64-encoded receipt image.",
        )
        notes = graphene.String(
            required=False,
            description="Optional notes from the customer about the transfer.",
        )

    class Meta:
        description = (
            "Upload a bank transfer receipt for a pending bank transfer payment. "
            "The receipt will be reviewed by an admin before the payment is confirmed."
        )
        doc_category = DOC_CATEGORY_PAYMENTS
        error_type_class = BankTransferReceiptUploadError

    @classmethod
    def perform_mutation(cls, _root, info: ResolveInfo, /, **data):
        payment_id = data["payment_id"]
        receipt_data = data["receipt"]
        notes = data.get("notes", "")
        user = info.context.user

        # Resolve payment
        payment = cls.get_node_or_error(info, payment_id, only_type="Payment")
        if not isinstance(payment, Payment):
            raise ValidationError(
                {
                    "payment_id": ValidationError(
                        "Invalid payment ID.",
                        code="not_found",
                    )
                }
            )

        # Verify this is a bank transfer payment
        if payment.gateway != "sawa.payments.bank-transfer":
            raise ValidationError(
                {
                    "payment_id": ValidationError(
                        "This payment is not a bank transfer payment.",
                        code="invalid",
                    )
                }
            )

        # Check if receipt already exists
        if hasattr(payment, "bank_transfer_receipt"):
            existing = payment.bank_transfer_receipt
            if existing.status == BankTransferReceipt.Status.APPROVED:
                raise ValidationError(
                    {
                        "payment_id": ValidationError(
                            "This payment already has an approved receipt.",
                            code="already_exists",
                        )
                    }
                )
            # Allow re-upload if rejected or pending
            existing.delete()

        # Handle base64 image upload
        import base64
        import uuid

        from django.core.files.base import ContentFile

        try:
            # Support both raw base64 and data URI format
            if "," in receipt_data:
                receipt_data = receipt_data.split(",")[1]
            image_data = base64.b64decode(receipt_data)
        except Exception:
            raise ValidationError(
                {
                    "receipt": ValidationError(
                        "Invalid receipt image data. Please provide a valid "
                        "base64-encoded image.",
                        code="invalid",
                    )
                }
            )

        filename = f"receipt_{uuid.uuid4().hex[:12]}.png"
        image_file = ContentFile(image_data, name=filename)

        receipt = BankTransferReceipt.objects.create(
            payment=payment,
            receipt_image=image_file,
            uploaded_by=user if user and user.is_authenticated else None,
            notes=notes,
            status=BankTransferReceipt.Status.PENDING,
        )

        return BankTransferReceiptUpload(
            payment_id=payment_id,
            receipt_url=receipt.receipt_image.url if receipt.receipt_image else None,
        )
