"""Wallet GraphQL enums."""

import graphene

from ...wallet import WalletEvents, WalletTopUpStatus
from ...wallet.error_codes import WalletErrorCode as WalletErrorCodeEnum
from ..core.doc_category import DOC_CATEGORY_WALLET


class WalletEventsEnum(graphene.Enum):
    """Wallet event types."""

    CREDITED = WalletEvents.CREDITED
    DEBITED = WalletEvents.DEBITED
    RESERVED = WalletEvents.RESERVED
    RESERVATION_RELEASED = WalletEvents.RESERVATION_RELEASED
    REFUNDED = WalletEvents.REFUNDED
    TOPUP_REQUESTED = WalletEvents.TOPUP_REQUESTED
    TOPUP_APPROVED = WalletEvents.TOPUP_APPROVED
    TOPUP_REJECTED = WalletEvents.TOPUP_REJECTED
    MANUAL_ADJUSTMENT = WalletEvents.MANUAL_ADJUSTMENT
    NOTE_ADDED = WalletEvents.NOTE_ADDED

    class Meta:
        doc_category = DOC_CATEGORY_WALLET


class WalletTopUpStatusEnum(graphene.Enum):
    """Wallet top-up request status."""

    PENDING = WalletTopUpStatus.PENDING
    APPROVED = WalletTopUpStatus.APPROVED
    REJECTED = WalletTopUpStatus.REJECTED

    class Meta:
        doc_category = DOC_CATEGORY_WALLET


class WalletErrorCode(graphene.Enum):
    """Wallet error codes."""

    GRAPHQL_ERROR = WalletErrorCodeEnum.GRAPHQL_ERROR.value
    INVALID = WalletErrorCodeEnum.INVALID.value
    NOT_FOUND = WalletErrorCodeEnum.NOT_FOUND.value
    REQUIRED = WalletErrorCodeEnum.REQUIRED.value
    
    WALLET_NOT_FOUND = WalletErrorCodeEnum.WALLET_NOT_FOUND.value
    WALLET_INACTIVE = WalletErrorCodeEnum.WALLET_INACTIVE.value
    CURRENCY_MISMATCH = WalletErrorCodeEnum.CURRENCY_MISMATCH.value
    
    INSUFFICIENT_BALANCE = WalletErrorCodeEnum.INSUFFICIENT_BALANCE.value
    INSUFFICIENT_SPENDABLE_BALANCE = WalletErrorCodeEnum.INSUFFICIENT_SPENDABLE_BALANCE.value
    NEGATIVE_BALANCE_NOT_ALLOWED = WalletErrorCodeEnum.NEGATIVE_BALANCE_NOT_ALLOWED.value
    INVALID_AMOUNT = WalletErrorCodeEnum.INVALID_AMOUNT.value
    
    TOPUP_NOT_FOUND = WalletErrorCodeEnum.TOPUP_NOT_FOUND.value
    TOPUP_ALREADY_PROCESSED = WalletErrorCodeEnum.TOPUP_ALREADY_PROCESSED.value
    TOPUP_INVALID_STATUS_TRANSITION = WalletErrorCodeEnum.TOPUP_INVALID_STATUS_TRANSITION.value
    TOPUP_CANNOT_BE_APPROVED = WalletErrorCodeEnum.TOPUP_CANNOT_BE_APPROVED.value
    TOPUP_CANNOT_BE_REJECTED = WalletErrorCodeEnum.TOPUP_CANNOT_BE_REJECTED.value
    
    RESERVATION_NOT_FOUND = WalletErrorCodeEnum.RESERVATION_NOT_FOUND.value
    RESERVATION_ALREADY_EXISTS = WalletErrorCodeEnum.RESERVATION_ALREADY_EXISTS.value
    RESERVATION_INVALID_STATE = WalletErrorCodeEnum.RESERVATION_INVALID_STATE.value
    
    ORDER_NOT_FOUND = WalletErrorCodeEnum.ORDER_NOT_FOUND.value
    CHECKOUT_NOT_FOUND = WalletErrorCodeEnum.CHECKOUT_NOT_FOUND.value
    INVALID_ORDER_STATE = WalletErrorCodeEnum.INVALID_ORDER_STATE.value
    INVALID_CHECKOUT_STATE = WalletErrorCodeEnum.INVALID_CHECKOUT_STATE.value
    
    PERMISSION_DENIED = WalletErrorCodeEnum.PERMISSION_DENIED.value
    
    DUPLICATE_OPERATION = WalletErrorCodeEnum.DUPLICATE_OPERATION.value
    IDEMPOTENCY_KEY_MISMATCH = WalletErrorCodeEnum.IDEMPOTENCY_KEY_MISMATCH.value
    
    REFUND_NOT_ALLOWED = WalletErrorCodeEnum.REFUND_NOT_ALLOWED.value
    REFUND_AMOUNT_EXCEEDS_PAYMENT = WalletErrorCodeEnum.REFUND_AMOUNT_EXCEEDS_PAYMENT.value

    class Meta:
        doc_category = DOC_CATEGORY_WALLET
