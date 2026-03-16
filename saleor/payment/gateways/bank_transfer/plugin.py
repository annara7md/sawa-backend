from typing import TYPE_CHECKING

from saleor.plugins.base_plugin import BasePlugin, ConfigurationTypeField

from ..utils import get_supported_currencies
from . import (
    GatewayConfig,
    authorize,
    capture,
    confirm,
    get_client_token,
    process_payment,
    refund,
    void,
)

GATEWAY_NAME = "Bank Transfer"

if TYPE_CHECKING:
    from ...interface import GatewayResponse, PaymentData, TokenConfig


class BankTransferGatewayPlugin(BasePlugin):
    """Bank Transfer payment gateway with manual admin confirmation.

    Customers pay via bank transfer and upload a receipt image.
    Admin reviews the receipt in the dashboard and confirms or rejects.
    """

    PLUGIN_ID = "sawa.payments.bank-transfer"
    PLUGIN_NAME = GATEWAY_NAME
    PLUGIN_DESCRIPTION = (
        "Accept payments via bank transfer with manual confirmation. "
        "Customers upload transfer receipts which admins verify before "
        "confirming the payment."
    )
    DEFAULT_ACTIVE = True
    DEFAULT_CONFIGURATION = [
        {"name": "Bank Name", "value": ""},
        {"name": "Bank Branch", "value": ""},
        {"name": "Account Holder", "value": ""},
        {"name": "Account Number", "value": ""},
        {"name": "Supported currencies", "value": "SAR"},
        {
            "name": "Payment instructions",
            "value": (
                "Please transfer the total amount to the bank account below, "
                "then upload a screenshot of the transfer receipt."
            ),
        },
    ]
    CONFIG_STRUCTURE = {
        "Bank Name": {
            "type": ConfigurationTypeField.STRING,
            "help_text": "Name of the bank (e.g., Al Rajhi Bank).",
            "label": "Bank Name",
        },
        "Bank Branch": {
            "type": ConfigurationTypeField.STRING,
            "help_text": "Branch of the bank.",
            "label": "Bank Branch",
        },
        "Account Holder": {
            "type": ConfigurationTypeField.STRING,
            "help_text": "Name of the account holder as it appears in the bank.",
            "label": "Account Holder Name",
        },
        "Account Number": {
            "type": ConfigurationTypeField.STRING,
            "help_text": "Bank Account Number.",
            "label": "Account Number",
        },
        "Supported currencies": {
            "type": ConfigurationTypeField.STRING,
            "help_text": (
                "Currencies supported by this gateway. "
                "Enter currency codes separated by a comma."
            ),
            "label": "Supported currencies",
        },
        "Payment instructions": {
            "type": ConfigurationTypeField.STRING,
            "help_text": (
                "Instructions displayed to the customer at checkout."
            ),
            "label": "Payment Instructions",
        },
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        configuration = {item["name"]: item["value"] for item in self.configuration}
        self.config = GatewayConfig(
            gateway_name=GATEWAY_NAME,
            auto_capture=False,  # Bank transfers are NEVER auto-captured
            supported_currencies=configuration.get("Supported currencies", "SAR"),
            connection_params={
                "bank_name": configuration.get("Bank Name", ""),
                "bank_branch": configuration.get("Bank Branch", ""),
                "account_holder": configuration.get("Account Holder", ""),
                "account_number": configuration.get("Account Number", ""),
                "payment_instructions": configuration.get(
                    "Payment instructions", ""
                ),
            },
        )

    def _get_gateway_config(self) -> GatewayConfig:
        return self.config

    def authorize_payment(
        self, payment_information: "PaymentData", previous_value
    ) -> "GatewayResponse":
        if not self.active:
            return previous_value
        return authorize(payment_information, self._get_gateway_config())

    def capture_payment(
        self, payment_information: "PaymentData", previous_value
    ) -> "GatewayResponse":
        if not self.active:
            return previous_value
        return capture(payment_information, self._get_gateway_config())

    def confirm_payment(
        self, payment_information: "PaymentData", previous_value
    ) -> "GatewayResponse":
        if not self.active:
            return previous_value
        return confirm(payment_information, self._get_gateway_config())

    def refund_payment(
        self, payment_information: "PaymentData", previous_value
    ) -> "GatewayResponse":
        if not self.active:
            return previous_value
        return refund(payment_information, self._get_gateway_config())

    def void_payment(
        self, payment_information: "PaymentData", previous_value
    ) -> "GatewayResponse":
        if not self.active:
            return previous_value
        return void(payment_information, self._get_gateway_config())

    def process_payment(
        self, payment_information: "PaymentData", previous_value
    ) -> "GatewayResponse":
        if not self.active:
            return previous_value
        return process_payment(payment_information, self._get_gateway_config())

    def get_client_token(self, token_config: "TokenConfig", previous_value):
        if not self.active:
            return previous_value
        return get_client_token(self._get_gateway_config())

    def get_supported_currencies(self, previous_value):
        if not self.active:
            return previous_value
        config = self._get_gateway_config()
        return get_supported_currencies(config, GATEWAY_NAME)

    def get_payment_config(self, previous_value):
        if not self.active:
            return previous_value
        config = self._get_gateway_config()
        return [
            {"field": "bank_name", "value": config.connection_params.get("bank_name")},
            {"field": "bank_branch", "value": config.connection_params.get("bank_branch")},
            {
                "field": "account_holder",
                "value": config.connection_params.get("account_holder"),
            },
            {"field": "account_number", "value": config.connection_params.get("account_number")},
            {
                "field": "payment_instructions",
                "value": config.connection_params.get("payment_instructions"),
            },
        ]
