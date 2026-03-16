import graphene
import pytest

from ....wallet.models import Wallet

WALLET_DETAILS_QUERY = """
    query WalletDetails($id: ID!) {
        wallet(id: $id) {
            id
            currency
            isActive
            user {
                email
            }
        }
    }
"""


@pytest.mark.django_db
def test_wallet_query_returns_wallet_for_staff_with_permission(
    staff_api_client, customer_user, permission_handle_payments
):
    wallet = Wallet.objects.create(user=customer_user, currency="USD")
    variables = {
        "id": graphene.Node.to_global_id("Wallet", wallet.pk),
    }

    response = staff_api_client.post_graphql(
        WALLET_DETAILS_QUERY,
        variables,
        permissions=[permission_handle_payments],
    )

    content = response.json()

    assert "errors" not in content
    assert content["data"]["wallet"]["id"] == variables["id"]
    assert content["data"]["wallet"]["currency"] == "USD"
    assert content["data"]["wallet"]["user"]["email"] == customer_user.email


@pytest.mark.django_db
def test_wallet_query_returns_null_for_missing_wallet_without_internal_error(
    staff_api_client, permission_handle_payments
):
    variables = {
        "id": graphene.Node.to_global_id(
            "Wallet",
            "00000000-0000-0000-0000-000000000000",
        ),
    }

    response = staff_api_client.post_graphql(
        WALLET_DETAILS_QUERY,
        variables,
        permissions=[permission_handle_payments],
    )

    content = response.json()

    assert content["data"]["wallet"] is None
    assert "errors" not in content
