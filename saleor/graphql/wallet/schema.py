"""Wallet GraphQL schema."""

import graphene

from ..core.doc_category import DOC_CATEGORY_WALLET
from ..core.connection import create_connection_slice, filter_connection_queryset
from ..core.fields import FilterConnectionField, PermissionsField
from ..core.utils import from_global_id_or_error
from ...permission.enums import PaymentPermissions
from .filters import WalletFilterInput, WalletTopUpRequestFilterInput
from .mutations.wallet_apply_to_checkout import WalletApplyToCheckout
from .mutations.wallet_credit import WalletCredit
from .mutations.wallet_manual_adjustment import WalletManualAdjustment
from .mutations.wallet_order_refund import WalletOrderRefund
from .mutations.wallet_refund import WalletRefund
from .mutations.wallet_refund_for_wallet import WalletRefundForWallet
from .mutations.wallet_remove_from_checkout import WalletRemoveFromCheckout
from .mutations.wallet_set_active import WalletSetActive
from .mutations.wallet_topup_approve import WalletTopUpApprove
from .mutations.wallet_topup_reject import WalletTopUpReject
from .mutations.wallet_topup_request_create import WalletTopUpRequestCreate
from .resolvers import (
    resolve_wallet,
    resolve_wallet_topup_request,
    resolve_wallet_topup_requests,
    resolve_wallets,
)
from .sorters import WalletSortingInput, WalletTopUpRequestSortingInput
from .types import (
    Wallet,
    WalletCountableConnection,
    WalletTopUpRequest,
    WalletTopUpRequestCountableConnection,
)


class WalletQueries(graphene.ObjectType):
    """Wallet queries."""

    wallet = PermissionsField(
        Wallet,
        id=graphene.Argument(
            graphene.ID,
            description="ID of the wallet.",
            required=True,
        ),
        description="Look up a wallet by ID.",
        permissions=[PaymentPermissions.HANDLE_PAYMENTS],
    )
    wallets = FilterConnectionField(
        WalletCountableConnection,
        filter=WalletFilterInput(description="Filtering options for wallets."),
        sort_by=WalletSortingInput(description="Sort wallets."),
        description="List of wallets.",
        permissions=[PaymentPermissions.HANDLE_PAYMENTS],
    )
    wallet_topup_request = PermissionsField(
        WalletTopUpRequest,
        id=graphene.Argument(
            graphene.ID,
            description="ID of the top-up request.",
            required=True,
        ),
        description="Look up a wallet top-up request by ID.",
        permissions=[PaymentPermissions.HANDLE_PAYMENTS],
    )
    wallet_topup_requests = FilterConnectionField(
        WalletTopUpRequestCountableConnection,
        filter=WalletTopUpRequestFilterInput(
            description="Filtering options for top-up requests."
        ),
        sort_by=WalletTopUpRequestSortingInput(description="Sort top-up requests."),
        description="List of wallet top-up requests.",
        permissions=[PaymentPermissions.HANDLE_PAYMENTS],
    )

    @staticmethod
    def resolve_wallet(_root, info, *, id):
        return resolve_wallet(info, id)

    @staticmethod
    def resolve_wallets(_root, info, **kwargs):
        qs = resolve_wallets(info, **kwargs)
        qs = filter_connection_queryset(qs, kwargs)
        return create_connection_slice(qs, info, kwargs, WalletCountableConnection)

    @staticmethod
    def resolve_wallet_topup_request(_root, info, *, id):
        return resolve_wallet_topup_request(info, id)

    @staticmethod
    def resolve_wallet_topup_requests(_root, info, **kwargs):
        qs = resolve_wallet_topup_requests(info, **kwargs)
        qs = filter_connection_queryset(qs, kwargs)
        return create_connection_slice(
            qs, info, kwargs, WalletTopUpRequestCountableConnection
        )


class WalletMutations(graphene.ObjectType):
    """Wallet mutations."""

    wallet_topup_request_create = WalletTopUpRequestCreate.Field()
    wallet_topup_approve = WalletTopUpApprove.Field()
    wallet_topup_reject = WalletTopUpReject.Field()
    wallet_credit = WalletCredit.Field()
    wallet_manual_adjustment = WalletManualAdjustment.Field()
    wallet_set_active = WalletSetActive.Field()
    wallet_refund = WalletRefund.Field()
    wallet_refund_for_wallet = WalletRefundForWallet.Field()
    wallet_apply_to_checkout = WalletApplyToCheckout.Field()
    wallet_remove_from_checkout = WalletRemoveFromCheckout.Field()
    wallet_order_refund = WalletOrderRefund.Field()
