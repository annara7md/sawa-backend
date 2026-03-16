"""Wallet DataLoaders to prevent N+1 queries."""

from collections import defaultdict
from uuid import UUID

from ...wallet.models import Wallet, WalletEntry, WalletEvent, WalletTopUpRequest
from ..core.dataloaders import DataLoader


class WalletByIdLoader(DataLoader):
    """Load wallets by ID."""

    context_key = "wallet_by_id"

    def batch_load(self, keys):
        normalized_keys = [UUID(str(wallet_id)) for wallet_id in keys]
        wallets = Wallet.objects.in_bulk(normalized_keys)
        return [wallets.get(wallet_id) for wallet_id in normalized_keys]


class WalletByUserIdLoader(DataLoader):
    """Load wallets by user ID."""

    context_key = "wallet_by_user_id"

    def batch_load(self, keys):
        wallets = Wallet.objects.filter(user_id__in=keys).order_by("user_id", "currency")
        wallet_map = defaultdict(list)
        for wallet in wallets:
            wallet_map[wallet.user_id].append(wallet)
        return [wallet_map.get(user_id, []) for user_id in keys]


class WalletByUserIdAndCurrencyLoader(DataLoader):
    """Load wallet by user ID and currency."""

    context_key = "wallet_by_user_id_and_currency"

    def batch_load(self, keys):
        # keys are tuples of (user_id, currency)
        user_ids = [key[0] for key in keys]
        wallets = Wallet.objects.filter(user_id__in=user_ids)
        
        wallet_map = {}
        for wallet in wallets:
            wallet_map[(wallet.user_id, wallet.currency)] = wallet
        
        return [wallet_map.get(key) for key in keys]


class WalletEntriesByWalletIdLoader(DataLoader):
    """Load wallet entries by wallet ID."""

    context_key = "wallet_entries_by_wallet_id"

    def batch_load(self, keys):
        entries = WalletEntry.objects.filter(wallet_id__in=keys).order_by(
            "wallet_id", "-created_at"
        )
        entry_map = defaultdict(list)
        for entry in entries:
            entry_map[entry.wallet_id].append(entry)
        return [entry_map.get(wallet_id, []) for wallet_id in keys]


class WalletEventsByWalletIdLoader(DataLoader):
    """Load wallet events by wallet ID."""

    context_key = "wallet_events_by_wallet_id"

    def batch_load(self, keys):
        events = WalletEvent.objects.filter(wallet_id__in=keys).order_by(
            "wallet_id", "-date"
        )
        event_map = defaultdict(list)
        for event in events:
            event_map[event.wallet_id].append(event)
        return [event_map.get(wallet_id, []) for wallet_id in keys]


class WalletEventsByTopUpRequestIdLoader(DataLoader):
    """Load wallet events by top-up request ID."""

    context_key = "wallet_events_by_topup_request_id"

    def batch_load(self, keys):
        events = WalletEvent.objects.filter(topup_request_id__in=keys).order_by(
            "topup_request_id", "-date"
        )
        event_map = defaultdict(list)
        for event in events:
            event_map[event.topup_request_id].append(event)
        return [event_map.get(topup_request_id, []) for topup_request_id in keys]


class WalletTopUpRequestByIdLoader(DataLoader):
    """Load top-up requests by ID."""

    context_key = "wallet_topup_request_by_id"

    def batch_load(self, keys):
        requests = WalletTopUpRequest.objects.in_bulk(keys)
        return [requests.get(request_id) for request_id in keys]


class WalletTopUpRequestsByWalletIdLoader(DataLoader):
    """Load top-up requests by wallet ID."""

    context_key = "wallet_topup_requests_by_wallet_id"

    def batch_load(self, keys):
        requests = WalletTopUpRequest.objects.filter(wallet_id__in=keys).order_by(
            "wallet_id", "-created_at"
        )
        request_map = defaultdict(list)
        for request in requests:
            request_map[request.wallet_id].append(request)
        return [request_map.get(wallet_id, []) for wallet_id in keys]
