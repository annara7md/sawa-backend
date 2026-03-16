"""Wallet domain for SAWA project.

This module implements a first-class wallet system for customer stored-value accounts.
Wallets support:
- Balance management per user + currency
- Top-up requests with bank transfer approval flow
- Spending against checkouts/orders
- Reservation/hold mechanism to prevent double spending
- Refunds back to wallet
- Full audit trail with immutable ledger entries
"""


class WalletEvents:
    """Wallet event types for audit trail."""

    # Balance operations
    CREDITED = "credited"
    DEBITED = "debited"
    RESERVED = "reserved"
    RESERVATION_RELEASED = "reservation_released"
    REFUNDED = "refunded"
    
    # Top-up flow
    TOPUP_REQUESTED = "topup_requested"
    TOPUP_APPROVED = "topup_approved"
    TOPUP_REJECTED = "topup_rejected"
    
    # Manual adjustments
    MANUAL_ADJUSTMENT = "manual_adjustment"
    
    # Notes
    NOTE_ADDED = "note_added"

    CHOICES = [
        (CREDITED, "Credited"),
        (DEBITED, "Debited"),
        (RESERVED, "Reserved"),
        (RESERVATION_RELEASED, "Reservation released"),
        (REFUNDED, "Refunded"),
        (TOPUP_REQUESTED, "Top-up requested"),
        (TOPUP_APPROVED, "Top-up approved"),
        (TOPUP_REJECTED, "Top-up rejected"),
        (MANUAL_ADJUSTMENT, "Manual adjustment"),
        (NOTE_ADDED, "Note added"),
    ]


class WalletTopUpStatus:
    """Top-up request status."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"

    CHOICES = [
        (PENDING, "Pending"),
        (APPROVED, "Approved"),
        (REJECTED, "Rejected"),
    ]
