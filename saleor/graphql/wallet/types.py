"""Wallet GraphQL types."""

import graphene

from ...permission.auth_filters import AuthorizationFilters
from ...permission.enums import PaymentPermissions
from ...wallet import models
from ..account.dataloaders import UserByUserIdLoader
from ..account.utils import check_is_owner_or_has_one_of_perms
from ..app.dataloaders import AppByIdLoader
from ..app.types import App
from ..checkout.dataloaders import CheckoutByTokenLoader
from ..core.connection import CountableConnection
from ..core.doc_category import DOC_CATEGORY_WALLET
from ..core.fields import JSONString, PermissionsField
from ..core.scalars import DateTime
from ..core.types import ModelObjectType, Money, NonNullList
from ..core.utils import str_to_enum
from ..meta.types import ObjectWithMetadata
from ..order.dataloaders import OrderByIdLoader
from ..utils import get_user_or_app_from_context
from .dataloaders import (
    WalletEntriesByWalletIdLoader,
    WalletEventsByWalletIdLoader,
)
from .enums import WalletEventsEnum, WalletTopUpStatusEnum


class WalletBalanceType(graphene.ObjectType):
    """Wallet balance breakdown."""

    current_balance = graphene.Field(
        Money,
        required=True,
        description="Total current balance in wallet.",
    )
    reserved_balance = graphene.Field(
        Money,
        required=True,
        description="Amount currently reserved (held during checkout).",
    )
    spendable_balance = graphene.Field(
        Money,
        required=True,
        description="Available balance that can be spent (current - reserved).",
    )

    class Meta:
        doc_category = DOC_CATEGORY_WALLET


class Wallet(ModelObjectType[models.Wallet]):
    """Customer wallet for stored-value account."""

    id = graphene.GlobalID(required=True, description="ID of the wallet.")
    user = graphene.Field(
        "saleor.graphql.account.types.User",
        description="User who owns this wallet.",
        required=True,
    )
    currency = graphene.String(
        required=True,
        description="Currency code for this wallet.",
    )
    current_balance = graphene.Field(
        Money,
        required=True,
        description="Total current balance.",
    )
    reserved_balance = graphene.Field(
        Money,
        required=True,
        description="Amount currently reserved.",
    )
    spendable_balance = graphene.Field(
        Money,
        required=True,
        description="Available balance that can be spent.",
    )
    balance = graphene.Field(
        WalletBalanceType,
        required=True,
        description="Balance breakdown.",
    )
    is_active = graphene.Boolean(
        required=True,
        description="Whether wallet is active.",
    )
    created_at = DateTime(
        required=True,
        description="Date and time when wallet was created.",
    )
    updated_at = DateTime(
        required=True,
        description="Date and time when wallet was last updated.",
    )
    entries = PermissionsField(
        NonNullList(lambda: WalletEntry),
        description="Ledger entries for this wallet.",
        required=True,
        permissions=[PaymentPermissions.HANDLE_PAYMENTS],
    )
    events = PermissionsField(
        NonNullList(lambda: WalletEvent),
        description="Timeline events for this wallet.",
        required=True,
        permissions=[PaymentPermissions.HANDLE_PAYMENTS],
    )

    class Meta:
        description = "Customer wallet for stored-value account."
        interfaces = [graphene.relay.Node, ObjectWithMetadata]
        model = models.Wallet

    @staticmethod
    def resolve_user(root: models.Wallet, info):
        return UserByUserIdLoader(info.context).load(root.user_id)

    @staticmethod
    def resolve_spendable_balance(root: models.Wallet, _info):
        return root.spendable_balance

    @staticmethod
    def resolve_balance(root: models.Wallet, _info):
        return WalletBalanceType(
            current_balance=root.current_balance,
            reserved_balance=root.reserved_balance,
            spendable_balance=root.spendable_balance,
        )

    @staticmethod
    def resolve_entries(root: models.Wallet, info):
        return WalletEntriesByWalletIdLoader(info.context).load(root.id)

    @staticmethod
    def resolve_events(root: models.Wallet, info):
        return WalletEventsByWalletIdLoader(info.context).load(root.id)


class WalletEntry(ModelObjectType[models.WalletEntry]):
    """Immutable ledger entry for wallet balance changes."""

    id = graphene.GlobalID(required=True, description="ID of the entry.")
    wallet = graphene.Field(
        Wallet,
        required=True,
        description="Wallet this entry belongs to.",
    )
    entry_type = graphene.String(
        required=True,
        description="Type of entry (credit, debit, reserve, release, refund, adjustment).",
    )
    amount = graphene.Field(
        Money,
        required=True,
        description="Amount of this entry.",
    )
    balance_after = graphene.Field(
        Money,
        required=True,
        description="Wallet balance after this entry.",
    )
    reserved_after = graphene.Field(
        Money,
        required=True,
        description="Reserved balance after this entry.",
    )
    created_by_user = graphene.Field(
        "saleor.graphql.account.types.User",
        description="User who created this entry.",
    )
    created_by_app = graphene.Field(
        App,
        description="App that created this entry.",
    )
    order = graphene.Field(
        "saleor.graphql.order.types.Order",
        description="Related order if applicable.",
    )
    checkout = graphene.Field(
        "saleor.graphql.checkout.types.Checkout",
        description="Related checkout if applicable.",
    )
    topup_request = graphene.Field(
        lambda: WalletTopUpRequest,
        description="Related top-up request if applicable.",
    )
    reason = graphene.String(
        description="Reason for this entry.",
    )
    note = graphene.String(
        description="Additional note.",
    )
    created_at = DateTime(
        required=True,
        description="Date and time when entry was created.",
    )

    class Meta:
        description = "Immutable ledger entry for wallet balance changes."
        interfaces = [graphene.relay.Node]
        model = models.WalletEntry

    @staticmethod
    def resolve_wallet(root: models.WalletEntry, info):
        from .dataloaders import WalletByIdLoader

        return WalletByIdLoader(info.context).load(root.wallet_id)

    @staticmethod
    def resolve_balance_after(root: models.WalletEntry, info):
        from ...core.db.fields import Money as MoneyType

        return MoneyType(root.balance_after_amount, root.wallet.currency)

    @staticmethod
    def resolve_reserved_after(root: models.WalletEntry, info):
        from ...core.db.fields import Money as MoneyType

        return MoneyType(root.reserved_after_amount, root.wallet.currency)

    @staticmethod
    def resolve_created_by_user(root: models.WalletEntry, info):
        if root.created_by_user_id is None:
            return None
        return UserByUserIdLoader(info.context).load(root.created_by_user_id)

    @staticmethod
    def resolve_created_by_app(root: models.WalletEntry, info):
        if root.created_by_app_id is None:
            return None
        return AppByIdLoader(info.context).load(root.created_by_app_id)

    @staticmethod
    def resolve_order(root: models.WalletEntry, info):
        if root.order_id is None:
            return None
        return OrderByIdLoader(info.context).load(root.order_id)

    @staticmethod
    def resolve_checkout(root: models.WalletEntry, info):
        if root.checkout_id is None:
            return None
        return CheckoutByTokenLoader(info.context).load(root.checkout_id)

    @staticmethod
    def resolve_topup_request(root: models.WalletEntry, info):
        if root.topup_request_id is None:
            return None
        from .dataloaders import WalletTopUpRequestByIdLoader

        return WalletTopUpRequestByIdLoader(info.context).load(root.topup_request_id)


class WalletTopUpRequest(ModelObjectType[models.WalletTopUpRequest]):
    """Request to top up wallet balance via bank transfer."""

    id = graphene.GlobalID(required=True, description="ID of the request.")
    wallet = graphene.Field(
        Wallet,
        required=True,
        description="Wallet to top up.",
    )
    status = WalletTopUpStatusEnum(
        required=True,
        description="Status of the request.",
    )
    amount = graphene.Field(
        Money,
        required=True,
        description="Amount to top up.",
    )
    bank_reference = graphene.String(
        description="External bank transfer reference number.",
    )
    transfer_reference = graphene.String(
        description="Internal transfer reference.",
    )
    customer_note = graphene.String(
        description="Note from customer about this top-up.",
    )
    reviewed_by = graphene.Field(
        "saleor.graphql.account.types.User",
        description="Staff user who reviewed this request.",
    )
    reviewed_by_app = graphene.Field(
        App,
        description="App that reviewed this request.",
    )
    reviewed_at = DateTime(
        description="Date and time when request was reviewed.",
    )
    staff_note = graphene.String(
        description="Internal note from staff reviewer.",
    )
    rejection_reason = graphene.String(
        description="Reason for rejection (visible to customer).",
    )
    created_at = DateTime(
        required=True,
        description="Date and time when request was created.",
    )
    updated_at = DateTime(
        required=True,
        description="Date and time when request was last updated.",
    )
    events = PermissionsField(
        NonNullList(lambda: WalletEvent),
        description="Events related to this top-up request.",
        required=True,
        permissions=[PaymentPermissions.HANDLE_PAYMENTS],
    )

    class Meta:
        description = "Request to top up wallet balance via bank transfer."
        interfaces = [graphene.relay.Node, ObjectWithMetadata]
        model = models.WalletTopUpRequest

    @staticmethod
    def resolve_wallet(root: models.WalletTopUpRequest, info):
        from .dataloaders import WalletByIdLoader

        return WalletByIdLoader(info.context).load(root.wallet_id)

    @staticmethod
    def resolve_reviewed_by(root: models.WalletTopUpRequest, info):
        if root.reviewed_by_id is None:
            return None
        return UserByUserIdLoader(info.context).load(root.reviewed_by_id)

    @staticmethod
    def resolve_reviewed_by_app(root: models.WalletTopUpRequest, info):
        if root.reviewed_by_app_id is None:
            return None
        return AppByIdLoader(info.context).load(root.reviewed_by_app_id)

    @staticmethod
    def resolve_events(root: models.WalletTopUpRequest, info):
        from .dataloaders import WalletEventsByTopUpRequestIdLoader

        return WalletEventsByTopUpRequestIdLoader(info.context).load(root.id)


class WalletEvent(ModelObjectType[models.WalletEvent]):
    """Timeline event for wallet activity."""

    id = graphene.GlobalID(required=True, description="ID of the event.")
    date = DateTime(
        required=True,
        description="Date when event happened.",
    )
    type = WalletEventsEnum(
        required=True,
        description="Wallet event type.",
    )
    user = graphene.Field(
        "saleor.graphql.account.types.User",
        description="User who performed the action.",
    )
    app = graphene.Field(
        App,
        description="App that performed the action.",
    )
    wallet = graphene.Field(
        Wallet,
        required=True,
        description="Wallet this event belongs to.",
    )
    order = graphene.Field(
        "saleor.graphql.order.types.Order",
        description="Related order if applicable.",
    )
    checkout = graphene.Field(
        "saleor.graphql.checkout.types.Checkout",
        description="Related checkout if applicable.",
    )
    topup_request = graphene.Field(
        WalletTopUpRequest,
        description="Related top-up request if applicable.",
    )
    parameters = JSONString(
        description="Event parameters.",
    )

    class Meta:
        description = "Timeline event for wallet activity."
        interfaces = [graphene.relay.Node]
        model = models.WalletEvent

    @staticmethod
    def resolve_user(root: models.WalletEvent, info):
        if root.user_id is None:
            return None
        return UserByUserIdLoader(info.context).load(root.user_id)

    @staticmethod
    def resolve_app(root: models.WalletEvent, info):
        if root.app_id is None:
            return None
        return AppByIdLoader(info.context).load(root.app_id)

    @staticmethod
    def resolve_wallet(root: models.WalletEvent, info):
        from .dataloaders import WalletByIdLoader

        return WalletByIdLoader(info.context).load(root.wallet_id)

    @staticmethod
    def resolve_order(root: models.WalletEvent, info):
        if root.order_id is None:
            return None
        return OrderByIdLoader(info.context).load(root.order_id)

    @staticmethod
    def resolve_checkout(root: models.WalletEvent, info):
        if root.checkout_id is None:
            return None
        return CheckoutByTokenLoader(info.context).load(root.checkout_id)

    @staticmethod
    def resolve_topup_request(root: models.WalletEvent, info):
        if root.topup_request_id is None:
            return None
        from .dataloaders import WalletTopUpRequestByIdLoader

        return WalletTopUpRequestByIdLoader(info.context).load(root.topup_request_id)


class WalletCountableConnection(CountableConnection):
    class Meta:
        doc_category = DOC_CATEGORY_WALLET
        node = Wallet


class WalletEntryCountableConnection(CountableConnection):
    class Meta:
        doc_category = DOC_CATEGORY_WALLET
        node = WalletEntry


class WalletTopUpRequestCountableConnection(CountableConnection):
    class Meta:
        doc_category = DOC_CATEGORY_WALLET
        node = WalletTopUpRequest


class WalletEventCountableConnection(CountableConnection):
    class Meta:
        doc_category = DOC_CATEGORY_WALLET
        node = WalletEvent
