"""Tests for wallet GraphQL mutations."""

import pytest
from decimal import Decimal
from unittest.mock import patch

from ....wallet.models import Wallet, WalletTopUpRequest
from ....wallet.error_codes import WalletErrorCode


WALLET_TOPUP_REQUEST_CREATE_MUTATION = """
    mutation WalletTopUpRequestCreate($input: WalletTopUpRequestCreateInput!) {
        walletTopupRequestCreate(input: $input) {
            topupRequest {
                id
                amount {
                    amount
                    currency
                }
                status
                bankReference
                customerNote
            }
            errors {
                field
                code
                message
            }
        }
    }
"""

WALLET_TOPUP_APPROVE_MUTATION = """
    mutation WalletTopUpApprove($id: ID!, $staffNote: String) {
        walletTopupApprove(id: $id, staffNote: $staffNote) {
            topupRequest {
                id
                status
                reviewedBy {
                    email
                }
                staffNote
            }
            errors {
                field
                code
                message
            }
        }
    }
"""

WALLET_APPLY_TO_CHECKOUT_MUTATION = """
    mutation WalletApplyToCheckout($checkoutId: ID!, $amount: Decimal!) {
        walletApplyToCheckout(checkoutId: $checkoutId, amount: $amount) {
            checkout {
                id
                walletAmount {
                    amount
                    currency
                }
                walletReservationId
            }
            errors {
                field
                code
                message
            }
        }
    }
"""


@pytest.mark.django_db
class TestWalletTopUpRequestCreate:
    """Test wallet top-up request creation mutation."""

    def test_create_topup_request_success(self, user_api_client, customer_user):
        """Test creating top-up request successfully."""
        # Given
        wallet = Wallet.objects.create(user=customer_user, currency="USD")
        variables = {
            "input": {
                "amount": "100.00",
                "currency": "USD",
                "bankReference": "BANK123",
                "customerNote": "Please process quickly",
            }
        }

        # When
        response = user_api_client.post_graphql(
            WALLET_TOPUP_REQUEST_CREATE_MUTATION,
            variables,
        )

        # Then
        content = response.json()
        assert not content["data"]["walletTopupRequestCreate"]["errors"]
        
        topup_data = content["data"]["walletTopupRequestCreate"]["topupRequest"]
        assert topup_data["amount"]["amount"] == 100.0
        assert topup_data["amount"]["currency"] == "USD"
        assert topup_data["status"] == "PENDING"
        assert topup_data["bankReference"] == "BANK123"

    def test_create_topup_request_invalid_amount(self, user_api_client):
        """Test creating top-up request with invalid amount."""
        # Given
        variables = {
            "input": {
                "amount": "-50.00",
                "currency": "USD",
            }
        }

        # When
        response = user_api_client.post_graphql(
            WALLET_TOPUP_REQUEST_CREATE_MUTATION,
            variables,
        )

        # Then
        content = response.json()
        errors = content["data"]["walletTopupRequestCreate"]["errors"]
        assert len(errors) == 1
        assert errors[0]["code"] == WalletErrorCode.INVALID_AMOUNT.name

    def test_create_topup_request_unauthenticated(self, api_client):
        """Test creating top-up request without authentication."""
        # Given
        variables = {
            "input": {
                "amount": "100.00",
                "currency": "USD",
            }
        }

        # When
        response = api_client.post_graphql(
            WALLET_TOPUP_REQUEST_CREATE_MUTATION,
            variables,
        )

        # Then
        content = response.json()
        errors = content["data"]["walletTopupRequestCreate"]["errors"]
        assert len(errors) == 1
        assert errors[0]["code"] == WalletErrorCode.PERMISSION_DENIED.name


@pytest.mark.django_db
class TestWalletTopUpApprove:
    """Test wallet top-up approval mutation."""

    def test_approve_topup_request_success(self, staff_api_client, customer_user):
        """Test approving top-up request successfully."""
        # Given
        wallet = Wallet.objects.create(user=customer_user, currency="USD")
        request = WalletTopUpRequest.objects.create(
            wallet=wallet,
            amount_value=Decimal("100"),
            status="pending",
        )
        variables = {
            "id": request.pk,
            "staffNote": "Approved by staff",
        }

        # When
        response = staff_api_client.post_graphql(
            WALLET_TOPUP_APPROVE_MUTATION,
            variables,
        )

        # Then
        content = response.json()
        assert not content["data"]["walletTopupApprove"]["errors"]
        
        topup_data = content["data"]["walletTopupApprove"]["topupRequest"]
        assert topup_data["status"] == "APPROVED"
        assert topup_data["staffNote"] == "Approved by staff"

    def test_approve_topup_request_not_found(self, staff_api_client):
        """Test approving non-existent top-up request."""
        # Given
        variables = {
            "id": "999999",
        }

        # When
        response = staff_api_client.post_graphql(
            WALLET_TOPUP_APPROVE_MUTATION,
            variables,
        )

        # Then
        content = response.json()
        errors = content["data"]["walletTopupApprove"]["errors"]
        assert len(errors) == 1
        assert errors[0]["code"] == WalletErrorCode.TOPUP_NOT_FOUND.name

    def test_approve_topup_request_no_permission(self, user_api_client, customer_user):
        """Test approving top-up request without permission."""
        # Given
        wallet = Wallet.objects.create(user=customer_user, currency="USD")
        request = WalletTopUpRequest.objects.create(
            wallet=wallet,
            amount_value=Decimal("100"),
            status="pending",
        )
        variables = {
            "id": request.pk,
        }

        # When
        response = user_api_client.post_graphql(
            WALLET_TOPUP_APPROVE_MUTATION,
            variables,
        )

        # Then
        content = response.json()
        errors = content["data"]["walletTopupApprove"]["errors"]
        assert len(errors) == 1
        assert errors[0]["code"] == WalletErrorCode.PERMISSION_DENIED.name


@pytest.mark.django_db
class TestWalletApplyToCheckout:
    """Test wallet apply to checkout mutation."""

    def test_apply_wallet_to_checkout_success(self, user_api_client, customer_user, checkout):
        """Test applying wallet to checkout successfully."""
        # Given
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("100"),
        )
        checkout.user = customer_user
        checkout.save()
        
        variables = {
            "checkoutId": checkout.pk,
            "amount": "50.00",
        }

        # When
        response = user_api_client.post_graphql(
            WALLET_APPLY_TO_CHECKOUT_MUTATION,
            variables,
        )

        # Then
        content = response.json()
        assert not content["data"]["walletApplyToCheckout"]["errors"]
        
        checkout_data = content["data"]["walletApplyToCheckout"]["checkout"]
        assert checkout_data["walletAmount"]["amount"] == 50.0
        assert checkout_data["walletReservationId"] is not None

    def test_apply_wallet_insufficient_balance(self, user_api_client, customer_user, checkout):
        """Test applying wallet with insufficient balance."""
        # Given
        wallet = Wallet.objects.create(
            user=customer_user,
            currency="USD",
            current_balance_amount=Decimal("30"),
        )
        checkout.user = customer_user
        checkout.save()
        
        variables = {
            "checkoutId": checkout.pk,
            "amount": "50.00",
        }

        # When
        response = user_api_client.post_graphql(
            WALLET_APPLY_TO_CHECKOUT_MUTATION,
            variables,
        )

        # Then
        content = response.json()
        errors = content["data"]["walletApplyToCheckout"]["errors"]
        assert len(errors) == 1
        assert errors[0]["code"] == WalletErrorCode.INSUFFICIENT_SPENDABLE_BALANCE.name

    def test_apply_wallet_not_owner(self, user_api_client, customer_user, checkout):
        """Test applying wallet to checkout not owned by user."""
        # Given
        other_user = customer_user
        wallet = Wallet.objects.create(
            user=other_user,
            currency="USD",
            current_balance_amount=Decimal("100"),
        )
        # checkout.user is None (different user)
        
        variables = {
            "checkoutId": checkout.pk,
            "amount": "50.00",
        }

        # When
        response = user_api_client.post_graphql(
            WALLET_APPLY_TO_CHECKOUT_MUTATION,
            variables,
        )

        # Then
        content = response.json()
        errors = content["data"]["walletApplyToCheckout"]["errors"]
        assert len(errors) == 1
        # Should get checkout validation error since checkout doesn't belong to user