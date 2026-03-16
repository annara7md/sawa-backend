"""Wallet app configuration."""

from django.apps import AppConfig


class WalletConfig(AppConfig):
    """Configuration for wallet app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "saleor.wallet"
    verbose_name = "Wallet"
