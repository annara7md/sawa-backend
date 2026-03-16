"""Wallet filters for GraphQL."""

import django_filters

from ...wallet import models
from ..core.doc_category import DOC_CATEGORY_WALLET
from ..core.filters import FilterInputObjectType, GlobalIDMultipleChoiceFilter, MetadataFilterBase


class WalletFilter(MetadataFilterBase):
    """Filter for wallets."""

    user = GlobalIDMultipleChoiceFilter(
        field_name="user",
        help_text="Filter by user ID.",
    )
    currency = django_filters.CharFilter(
        field_name="currency",
        help_text="Filter by currency code.",
    )
    is_active = django_filters.BooleanFilter(
        field_name="is_active",
        help_text="Filter by active status.",
    )

    class Meta:
        model = models.Wallet
        fields = ["user", "currency", "is_active"]


class WalletFilterInput(FilterInputObjectType):
    """Input for filtering wallets."""

    class Meta:
        doc_category = DOC_CATEGORY_WALLET
        filterset_class = WalletFilter


class WalletTopUpRequestFilter(MetadataFilterBase):
    """Filter for wallet top-up requests."""

    wallet = GlobalIDMultipleChoiceFilter(
        field_name="wallet",
        help_text="Filter by wallet ID.",
    )
    status = django_filters.CharFilter(
        field_name="status",
        help_text="Filter by status.",
    )

    class Meta:
        model = models.WalletTopUpRequest
        fields = ["wallet", "status"]


class WalletTopUpRequestFilterInput(FilterInputObjectType):
    """Input for filtering wallet top-up requests."""

    class Meta:
        doc_category = DOC_CATEGORY_WALLET
        filterset_class = WalletTopUpRequestFilter
