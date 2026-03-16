from django.conf import settings
from django.db import models
from django.utils import timezone


class BankTransferReceipt(models.Model):
    """Stores bank transfer receipt images uploaded by customers.

    Each receipt is linked to a Payment and goes through a review workflow:
    pending → approved/rejected by admin.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending Review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    payment = models.OneToOneField(
        "payment.Payment",
        on_delete=models.CASCADE,
        related_name="bank_transfer_receipt",
    )
    receipt_image = models.ImageField(upload_to="bank-transfer-receipts/%Y/%m/")
    uploaded_at = models.DateTimeField(auto_now_add=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="uploaded_receipts",
    )
    notes = models.TextField(
        blank=True,
        default="",
        help_text="Customer notes about the transfer (e.g., sender name).",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_receipts",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(
        blank=True,
        default="",
        help_text="Reason for rejection, filled by admin.",
    )

    class Meta:
        ordering = ("-uploaded_at",)
        app_label = "payment"

    def __str__(self):
        return (
            f"BankTransferReceipt(payment={self.payment_id}, "
            f"status={self.status})"
        )

    def approve(self, admin_user):
        """Mark this receipt as approved by an admin."""
        self.status = self.Status.APPROVED
        self.reviewed_by = admin_user
        self.reviewed_at = timezone.now()
        self.save(update_fields=["status", "reviewed_by", "reviewed_at"])

    def reject(self, admin_user, reason=""):
        """Mark this receipt as rejected by an admin."""
        self.status = self.Status.REJECTED
        self.reviewed_by = admin_user
        self.reviewed_at = timezone.now()
        self.rejection_reason = reason
        self.save(
            update_fields=[
                "status",
                "reviewed_by",
                "reviewed_at",
                "rejection_reason",
            ]
        )
