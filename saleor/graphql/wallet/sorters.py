"""Wallet sorters for GraphQL."""

import graphene

from ..core.doc_category import DOC_CATEGORY_WALLET
from ..core.types import SortInputObjectType


class WalletSortField(graphene.Enum):
    """Sort wallets by field."""

    CREATED_AT = ["created_at", "pk"]
    UPDATED_AT = ["updated_at", "pk"]
    CURRENT_BALANCE = ["current_balance_amount", "pk"]
    CURRENCY = ["currency", "pk"]

    class Meta:
        doc_category = DOC_CATEGORY_WALLET

    @property
    def description(self):
        descriptions = {
            WalletSortField.CREATED_AT.name: "creation date",
            WalletSortField.UPDATED_AT.name: "last update date",
            WalletSortField.CURRENT_BALANCE.name: "current balance",
            WalletSortField.CURRENCY.name: "currency",
        }
        if self.name in descriptions:
            return f"Sort wallets by {descriptions[self.name]}."
        raise ValueError(f"Unsupported enum value: {self.value}")


class WalletSortingInput(SortInputObjectType):
    """Input for sorting wallets."""

    class Meta:
        doc_category = DOC_CATEGORY_WALLET
        sort_enum = WalletSortField


class WalletTopUpRequestSortField(graphene.Enum):
    """Sort wallet top-up requests by field."""

    CREATED_AT = ["created_at", "pk"]
    UPDATED_AT = ["updated_at", "pk"]
    AMOUNT = ["amount_value", "pk"]
    STATUS = ["status", "pk"]

    class Meta:
        doc_category = DOC_CATEGORY_WALLET

    @property
    def description(self):
        descriptions = {
            WalletTopUpRequestSortField.CREATED_AT.name: "creation date",
            WalletTopUpRequestSortField.UPDATED_AT.name: "last update date",
            WalletTopUpRequestSortField.AMOUNT.name: "amount",
            WalletTopUpRequestSortField.STATUS.name: "status",
        }
        if self.name in descriptions:
            return f"Sort top-up requests by {descriptions[self.name]}."
        raise ValueError(f"Unsupported enum value: {self.value}")


class WalletTopUpRequestSortingInput(SortInputObjectType):
    """Input for sorting wallet top-up requests."""

    class Meta:
        doc_category = DOC_CATEGORY_WALLET
        sort_enum = WalletTopUpRequestSortField
