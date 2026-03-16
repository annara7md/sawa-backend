"""Wallet GraphQL resolvers."""

from django.core.exceptions import ValidationError

from ...permission.enums import PaymentPermissions
from ...wallet import models
from ...wallet.error_codes import WalletErrorCode
from ..core.context import get_database_connection_name
from ..core.utils import from_global_id_or_error
from .dataloaders import WalletByIdLoader, WalletByUserIdAndCurrencyLoader


def resolve_wallet(info, id):
    """Resolve single wallet by ID."""
    _, wallet_pk = from_global_id_or_error(id, "Wallet")

    def check_permissions(wallet):
        user = info.context.user
        if not user or not user.is_authenticated:
            raise ValidationError(
                {
                    "id": ValidationError(
                        "Authentication required.",
                        code=WalletErrorCode.PERMISSION_DENIED.value,
                    )
                }
            )

        if wallet is None:
            return None

        # User can view own wallet or staff with permission can view any
        if wallet.user_id != user.id:
            if not user.has_perm(PaymentPermissions.HANDLE_PAYMENTS):
                raise ValidationError(
                    {
                        "id": ValidationError(
                            "Permission denied.",
                            code=WalletErrorCode.PERMISSION_DENIED.value,
                        )
                    }
                )

        return wallet

    return WalletByIdLoader(info.context).load(wallet_pk).then(check_permissions)


def resolve_wallets(info, **kwargs):
    """Resolve list of wallets (staff only)."""
    user = info.context.user
    if not user or not user.has_perm(PaymentPermissions.HANDLE_PAYMENTS):
        raise ValidationError(
            {
                "wallets": ValidationError(
                    "Permission denied.",
                    code=WalletErrorCode.PERMISSION_DENIED.value,
                )
            }
        )

    qs = models.Wallet.objects.using(
        get_database_connection_name(info.context.allow_replica)
    ).all()

    return qs


def resolve_user_wallet(info, user, currency):
    """Resolve wallet for specific user and currency."""
    requester = info.context.user
    if not requester or not requester.is_authenticated:
        raise ValidationError(
            {
                "wallet": ValidationError(
                    "Authentication required.",
                    code=WalletErrorCode.PERMISSION_DENIED.value,
                )
            }
        )

    # User can view own wallet or staff with permission can view any
    if user.id != requester.id:
        if not requester.has_perm(PaymentPermissions.HANDLE_PAYMENTS):
            raise ValidationError(
                {
                    "wallet": ValidationError(
                        "Permission denied.",
                        code=WalletErrorCode.PERMISSION_DENIED.value,
                    )
                }
            )

    return WalletByUserIdAndCurrencyLoader(info.context).load((user.id, currency))


def resolve_wallet_topup_request(info, id):
    """Resolve single top-up request by ID."""
    from .dataloaders import WalletTopUpRequestByIdLoader

    _, request_pk = from_global_id_or_error(id, "WalletTopUpRequest")

    def check_permissions(topup_request):
        user = info.context.user
        if not user or not user.is_authenticated:
            raise ValidationError(
                {
                    "id": ValidationError(
                        "Authentication required.",
                        code=WalletErrorCode.PERMISSION_DENIED.value,
                    )
                }
            )

        # User can view own requests or staff with permission can view any
        if topup_request.wallet.user_id != user.id:
            if not user.has_perm(PaymentPermissions.HANDLE_PAYMENTS):
                raise ValidationError(
                    {
                        "id": ValidationError(
                            "Permission denied.",
                            code=WalletErrorCode.PERMISSION_DENIED.value,
                        )
                    }
                )

        return topup_request

    return (
        WalletTopUpRequestByIdLoader(info.context)
        .load(request_pk)
        .then(check_permissions)
    )


def resolve_wallet_topup_requests(info, **kwargs):
    """Resolve list of top-up requests."""
    user = info.context.user
    if not user or not user.is_authenticated:
        raise ValidationError(
            {
                "walletTopUpRequests": ValidationError(
                    "Authentication required.",
                    code=WalletErrorCode.PERMISSION_DENIED.value,
                )
            }
        )

    qs = models.WalletTopUpRequest.objects.using(
        get_database_connection_name(info.context.allow_replica)
    )

    # Staff can see all, users can see only their own
    if not user.has_perm(PaymentPermissions.HANDLE_PAYMENTS):
        qs = qs.filter(wallet__user=user)

    return qs.all()
