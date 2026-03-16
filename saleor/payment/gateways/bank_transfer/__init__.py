import uuid

from ... import ChargeStatus, TransactionKind
from ...interface import GatewayConfig, GatewayResponse, PaymentData, PaymentMethodInfo


def get_client_token(config: GatewayConfig) -> str:
    """Return bank account details as a JSON string for the storefront."""
    import json

    bank_info = {
        "bank_name": config.connection_params.get("bank_name", ""),
        "bank_branch": config.connection_params.get("bank_branch", ""),
        "account_holder": config.connection_params.get("account_holder", ""),
        "account_number": config.connection_params.get("account_number", ""),
        "payment_instructions": config.connection_params.get(
            "payment_instructions", ""
        ),
    }
    return json.dumps(bank_info)


def authorize(
    payment_information: PaymentData, config: GatewayConfig
) -> GatewayResponse:
    """Authorize a bank transfer payment.

    This creates a pending authorization that requires the customer
    to upload a transfer receipt before the admin can capture it.
    """
    return GatewayResponse(
        is_success=True,
        action_required=True,
        action_required_data={
            "type": "bank_transfer",
            "message": "Please transfer the amount to the provided bank account "
            "and upload the receipt.",
        },
        kind=TransactionKind.AUTH,
        amount=payment_information.amount,
        currency=payment_information.currency,
        transaction_id=payment_information.token or str(uuid.uuid4()),
        error=None,
        payment_method_info=PaymentMethodInfo(
            type="bank_transfer",
            name="Bank Transfer",
        ),
    )


def capture(
    payment_information: PaymentData, config: GatewayConfig
) -> GatewayResponse:
    """Capture a bank transfer payment.

    Called by the admin after verifying the transfer receipt.
    """
    return GatewayResponse(
        is_success=True,
        action_required=False,
        kind=TransactionKind.CAPTURE,
        amount=payment_information.amount,
        currency=payment_information.currency,
        transaction_id=payment_information.token or str(uuid.uuid4()),
        error=None,
    )


def void(payment_information: PaymentData, config: GatewayConfig) -> GatewayResponse:
    """Void (reject) a bank transfer payment.

    Called by the admin when the transfer receipt is invalid or payment not received.
    """
    return GatewayResponse(
        is_success=True,
        action_required=False,
        kind=TransactionKind.VOID,
        amount=payment_information.amount,
        currency=payment_information.currency,
        transaction_id=payment_information.token or str(uuid.uuid4()),
        error=None,
    )


def refund(payment_information: PaymentData, config: GatewayConfig) -> GatewayResponse:
    """Refund a bank transfer payment.

    Records the refund. Actual bank refund must be done manually.
    """
    return GatewayResponse(
        is_success=True,
        action_required=False,
        kind=TransactionKind.REFUND,
        amount=payment_information.amount,
        currency=payment_information.currency,
        transaction_id=payment_information.token or str(uuid.uuid4()),
        error=None,
    )


def confirm(
    payment_information: PaymentData, config: GatewayConfig
) -> GatewayResponse:
    """Confirm a bank transfer payment."""
    return capture(payment_information, config)


def process_payment(
    payment_information: PaymentData, config: GatewayConfig
) -> GatewayResponse:
    """Process a bank transfer payment.

    Bank transfers are never auto-captured — they always go through
    authorize first (pending admin confirmation).
    """
    return authorize(payment_information, config)
