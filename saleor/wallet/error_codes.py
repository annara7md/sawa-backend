"""Wallet error codes for GraphQL API."""

from enum import Enum


class WalletErrorCode(Enum):
    """Wallet-specific error codes."""

    # General errors
    GRAPHQL_ERROR = "graphql_error"
    INVALID = "invalid"
    NOT_FOUND = "not_found"
    REQUIRED = "required"
    
    # Wallet errors
    WALLET_NOT_FOUND = "wallet_not_found"
    WALLET_INACTIVE = "wallet_inactive"
    CURRENCY_MISMATCH = "currency_mismatch"
    
    # Balance errors
    INSUFFICIENT_BALANCE = "insufficient_balance"
    INSUFFICIENT_SPENDABLE_BALANCE = "insufficient_spendable_balance"
    NEGATIVE_BALANCE_NOT_ALLOWED = "negative_balance_not_allowed"
    INVALID_AMOUNT = "invalid_amount"
    
    # Top-up errors
    TOPUP_NOT_FOUND = "topup_not_found"
    TOPUP_ALREADY_PROCESSED = "topup_already_processed"
    TOPUP_INVALID_STATUS_TRANSITION = "topup_invalid_status_transition"
    TOPUP_CANNOT_BE_APPROVED = "topup_cannot_be_approved"
    TOPUP_CANNOT_BE_REJECTED = "topup_cannot_be_rejected"
    
    # Reservation errors
    RESERVATION_NOT_FOUND = "reservation_not_found"
    RESERVATION_ALREADY_EXISTS = "reservation_already_exists"
    RESERVATION_INVALID_STATE = "reservation_invalid_state"
    
    # Order/Checkout errors
    ORDER_NOT_FOUND = "order_not_found"
    CHECKOUT_NOT_FOUND = "checkout_not_found"
    INVALID_ORDER_STATE = "invalid_order_state"
    INVALID_CHECKOUT_STATE = "invalid_checkout_state"
    
    # Permission errors
    PERMISSION_DENIED = "permission_denied"
    
    # Idempotency errors
    DUPLICATE_OPERATION = "duplicate_operation"
    IDEMPOTENCY_KEY_MISMATCH = "idempotency_key_mismatch"
    
    # Refund errors
    REFUND_NOT_ALLOWED = "refund_not_allowed"
    REFUND_AMOUNT_EXCEEDS_PAYMENT = "refund_amount_exceeds_payment"
