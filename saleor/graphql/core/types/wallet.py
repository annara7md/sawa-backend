"""Wallet error types for GraphQL."""

from typing import TYPE_CHECKING

import graphene

from .common import Error

if TYPE_CHECKING:
    from ...wallet.enums import WalletErrorCode


class WalletError(Error):
    """Wallet error type."""

    code = graphene.Field(
        "saleor.graphql.wallet.enums.WalletErrorCode",
        description="The error code.",
        required=True,
    )
