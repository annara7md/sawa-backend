# Wallet System - SAWA Backend

## Overview

The Wallet system provides a first-class stored-value account feature for customers in the SAWA e-commerce platform. It enables customers to:

- Maintain a balance in their preferred currency
- Top up via bank transfer with staff approval
- Pay for orders using wallet balance (full or partial)
- Receive refunds back to wallet
- View complete transaction history

## Architecture

### Models

#### Wallet
Main wallet model representing a customer's stored-value account.

**Scope**: Per user + currency (not per channel)
- Allows cross-channel usage
- Simpler balance management
- Better customer experience

**Key Fields**:
- `user`: Owner of the wallet
- `currency`: Currency code (USD, EUR, etc.)
- `current_balance_amount`: Total balance
- `reserved_balance_amount`: Amount held during checkout
- `is_active`: Whether wallet is active

**Computed Properties**:
- `spendable_balance`: Available balance (current - reserved)

#### WalletEntry
Immutable ledger entry for complete audit trail.

**Entry Types**:
- `credit`: Funds added to wallet
- `debit`: Funds removed from wallet
- `reserve`: Funds held during checkout
- `release`: Reserved funds released
- `refund`: Refund back to wallet
- `adjustment`: Manual staff adjustment

**Key Fields**:
- `wallet`: Related wallet
- `entry_type`: Type of operation
- `amount_value`: Amount of operation
- `balance_after_amount`: Balance snapshot after operation
- `reserved_after_amount`: Reserved balance snapshot
- `created_by_user`: User who performed action
- `created_by_app`: App that performed action
- `order`: Related order (if applicable)
- `checkout`: Related checkout (if applicable)
- `topup_request`: Related top-up request (if applicable)
- `reason`: Reason for operation
- `note`: Additional notes
- `idempotency_key`: For safe retries

#### WalletTopUpRequest
Bank transfer approval workflow.

**Status Flow**: `pending` → `approved` or `rejected`

**Key Fields**:
- `wallet`: Wallet to top up
- `status`: Current status
- `amount_value`: Amount to add
- `bank_reference`: External bank transfer reference
- `customer_note`: Note from customer
- `reviewed_by`: Staff who reviewed
- `staff_note`: Internal staff note
- `rejection_reason`: Reason for rejection (visible to customer)

#### WalletEvent
User-friendly timeline events for audit log.

**Event Types**:
- `credited`, `debited`, `reserved`, `reservation_released`, `refunded`
- `topup_requested`, `topup_approved`, `topup_rejected`
- `manual_adjustment`, `note_added`

## Service Layer

All wallet operations MUST go through service functions in `utils.py` to ensure:
- Thread safety with proper locking
- Atomic updates
- Audit trail creation
- Idempotency

### Core Functions

#### `get_or_create_wallet(user, currency)`
Thread-safe wallet creation.

#### `credit_wallet(wallet, amount, **kwargs)`
Add funds to wallet.

**Parameters**:
- `wallet`: Wallet to credit
- `amount`: Amount to add (must be positive)
- `user`: User performing action
- `app`: App performing action
- `topup_request`: Related top-up request
- `reason`: Reason for credit
- `note`: Additional note
- `idempotency_key`: For safe retries

**Returns**: `WalletEntry`

**Raises**: `ValidationError` if amount invalid or idempotency check fails

#### `debit_wallet(wallet, amount, **kwargs)`
Remove funds from wallet.

**Validates**: Sufficient balance before debit

#### `reserve_wallet_balance(wallet, amount, **kwargs)`
Hold funds during checkout to prevent double spending.

**Validates**: Sufficient spendable balance

#### `release_wallet_reservation(wallet, amount, **kwargs)`
Release held funds (on checkout cancellation/expiration).

#### `commit_wallet_reservation(wallet, amount, **kwargs)`
Convert reservation to actual debit (on order creation).

**Returns**: `(release_entry, debit_entry)`

#### `refund_to_wallet(wallet, amount, **kwargs)`
Refund amount back to wallet.

#### `create_manual_adjustment(wallet, amount, **kwargs)`
Staff-only manual balance adjustment.

**Validates**: Reason is required, no negative balance

#### `create_topup_request(wallet, amount, **kwargs)`
Customer creates top-up request.

#### `approve_topup_request(topup_request, **kwargs)`
Staff approves request and credits wallet.

**Validates**: Request is in pending status

#### `reject_topup_request(topup_request, **kwargs)`
Staff rejects request (no balance change).

## Thread Safety

All service functions implement proper concurrency control:

```python
@traced_atomic_transaction()
def credit_wallet(wallet, amount, **kwargs):
    # 1. Check idempotency
    if idempotency_key:
        existing = WalletEntry.objects.filter(
            wallet=wallet, idempotency_key=idempotency_key
        ).first()
        if existing:
            return existing
    
    # 2. Lock wallet row
    wallet = wallet_qs_select_for_update().get(pk=wallet.pk)
    
    # 3. Update balance atomically
    wallet.current_balance_amount = F("current_balance_amount") + amount
    wallet.save(update_fields=["current_balance_amount", "updated_at"])
    wallet.refresh_from_db()
    
    # 4. Create ledger entry
    entry = WalletEntry.objects.create(...)
    
    # 5. Create event
    wallet_credited_event(...)
    
    return entry
```

**Key Safety Features**:
- `@traced_atomic_transaction()` - ACID compliance
- `select_for_update()` - Row-level locking
- `F()` expressions - Atomic updates
- Idempotency keys - Safe retries
- Balance validation - Prevent negative balances

## Usage Examples

### Create Wallet and Top Up

```python
from saleor.wallet.utils import (
    get_or_create_wallet,
    create_topup_request,
    approve_topup_request,
)

# Get or create wallet
wallet = get_or_create_wallet(user=customer, currency="USD")

# Customer creates top-up request
topup = create_topup_request(
    wallet=wallet,
    amount=Decimal("100.00"),
    bank_reference="TXN123456",
    customer_note="Bank transfer from my account",
    user=customer,
)

# Staff approves request
entry = approve_topup_request(
    topup_request=topup,
    user=staff_user,
    staff_note="Verified bank transfer",
)

# Wallet is now credited with $100
```

### Use Wallet in Checkout

```python
from saleor.wallet.utils import (
    reserve_wallet_balance,
    commit_wallet_reservation,
    release_wallet_reservation,
)

# Reserve wallet balance during checkout
reserve_entry = reserve_wallet_balance(
    wallet=wallet,
    amount=Decimal("50.00"),
    user=customer,
    checkout=checkout,
    idempotency_key=f"checkout_{checkout.pk}_reserve",
)

# On successful checkout completion
release_entry, debit_entry = commit_wallet_reservation(
    wallet=wallet,
    amount=Decimal("50.00"),
    user=customer,
    order=order,
    checkout=checkout,
    idempotency_key=f"checkout_{checkout.pk}_commit",
)

# OR on checkout failure/cancellation
release_entry = release_wallet_reservation(
    wallet=wallet,
    amount=Decimal("50.00"),
    user=customer,
    checkout=checkout,
    reason="Checkout cancelled",
    idempotency_key=f"checkout_{checkout.pk}_release",
)
```

### Refund to Wallet

```python
from saleor.wallet.utils import refund_to_wallet

# Refund order amount to wallet
entry = refund_to_wallet(
    wallet=wallet,
    amount=Decimal("50.00"),
    user=staff_user,
    order=order,
    reason="Order refund",
    idempotency_key=f"order_{order.pk}_refund",
)
```

### Manual Adjustment (Staff Only)

```python
from saleor.wallet.utils import create_manual_adjustment

# Add funds manually
entry = create_manual_adjustment(
    wallet=wallet,
    amount=Decimal("10.00"),  # positive = credit
    user=staff_user,
    reason="Compensation for service issue",
    note="Approved by manager",
)

# Remove funds manually
entry = create_manual_adjustment(
    wallet=wallet,
    amount=Decimal("-5.00"),  # negative = debit
    user=staff_user,
    reason="Correction for duplicate credit",
)
```

## GraphQL API

### Types

```graphql
type Wallet {
  id: ID!
  user: User!
  currency: String!
  currentBalance: Money!
  reservedBalance: Money!
  spendableBalance: Money!
  balance: WalletBalanceType!
  isActive: Boolean!
  createdAt: DateTime!
  updatedAt: DateTime!
  entries: [WalletEntry!]!
  events: [WalletEvent!]!
}

type WalletEntry {
  id: ID!
  wallet: Wallet!
  entryType: String!
  amount: Money!
  balanceAfter: Money!
  reservedAfter: Money!
  createdByUser: User
  createdByApp: App
  order: Order
  checkout: Checkout
  topupRequest: WalletTopUpRequest
  reason: String
  note: String
  createdAt: DateTime!
}

type WalletTopUpRequest {
  id: ID!
  wallet: Wallet!
  status: WalletTopUpStatusEnum!
  amount: Money!
  bankReference: String
  customerNote: String
  reviewedBy: User
  staffNote: String
  rejectionReason: String
  createdAt: DateTime!
  updatedAt: DateTime!
  events: [WalletEvent!]!
}
```

### Queries (To Be Implemented)

```graphql
# Get single wallet
wallet(id: ID!): Wallet

# List wallets (staff only)
wallets(
  first: Int
  after: String
  filter: WalletFilterInput
  sortBy: WalletSortingInput
): WalletCountableConnection

# Get authenticated user's wallet
me {
  wallet(currency: String!): Wallet
}

# Get single top-up request
walletTopUpRequest(id: ID!): WalletTopUpRequest

# List top-up requests
walletTopUpRequests(
  first: Int
  after: String
  filter: WalletTopUpRequestFilterInput
  sortBy: WalletTopUpRequestSortingInput
): WalletTopUpRequestCountableConnection
```

### Mutations (To Be Implemented)

```graphql
# Customer creates top-up request
walletTopUpRequestCreate(
  input: WalletTopUpRequestCreateInput!
): WalletTopUpRequestCreate

# Staff approves top-up request
walletTopUpApprove(
  id: ID!
  staffNote: String
): WalletTopUpApprove

# Staff rejects top-up request
walletTopUpReject(
  id: ID!
  rejectionReason: String!
  staffNote: String
): WalletTopUpReject

# Apply wallet to checkout
walletApplyToCheckout(
  checkoutId: ID!
  amount: PositiveDecimal!
): WalletApplyToCheckout

# Remove wallet from checkout
walletRemoveFromCheckout(
  checkoutId: ID!
): WalletRemoveFromCheckout

# Manual adjustment (staff only)
walletManualAdjustment(
  walletId: ID!
  amount: Decimal!
  reason: String!
  note: String
): WalletManualAdjustment

# Refund to wallet
walletRefund(
  orderId: ID!
  amount: PositiveDecimal!
  reason: String
): WalletRefund
```

## Error Codes

Comprehensive error codes for all scenarios:

- `WALLET_NOT_FOUND` - Wallet does not exist
- `WALLET_INACTIVE` - Wallet is not active
- `CURRENCY_MISMATCH` - Currency does not match
- `INSUFFICIENT_BALANCE` - Not enough balance
- `INSUFFICIENT_SPENDABLE_BALANCE` - Not enough spendable balance
- `NEGATIVE_BALANCE_NOT_ALLOWED` - Operation would result in negative balance
- `INVALID_AMOUNT` - Amount is invalid (zero, negative, etc.)
- `TOPUP_NOT_FOUND` - Top-up request not found
- `TOPUP_ALREADY_PROCESSED` - Top-up already approved/rejected
- `TOPUP_CANNOT_BE_APPROVED` - Cannot approve in current status
- `TOPUP_CANNOT_BE_REJECTED` - Cannot reject in current status
- `RESERVATION_NOT_FOUND` - Reservation not found
- `RESERVATION_INVALID_STATE` - Invalid reservation state
- `ORDER_NOT_FOUND` - Order not found
- `CHECKOUT_NOT_FOUND` - Checkout not found
- `PERMISSION_DENIED` - User does not have permission
- `DUPLICATE_OPERATION` - Duplicate idempotent operation
- `REFUND_NOT_ALLOWED` - Refund not allowed for this order

## Permissions

Currently using `PaymentPermissions.HANDLE_PAYMENTS` for wallet operations.

**Customer permissions**:
- Can view own wallet
- Can create top-up requests
- Can apply wallet to own checkout

**Staff permissions** (with HANDLE_PAYMENTS):
- Can view all wallets
- Can approve/reject top-up requests
- Can create manual adjustments
- Can refund to wallet

## Testing

### Model Tests
```python
def test_wallet_creation():
    # Given: A user and currency
    # When: Creating a wallet
    # Then: Wallet is created with zero balance
    
def test_spendable_balance_calculation():
    # Given: A wallet with balance and reservation
    # When: Calculating spendable balance
    # Then: Returns current - reserved
```

### Service Tests
```python
def test_credit_wallet():
    # Given: A wallet with initial balance
    # When: Crediting amount
    # Then: Balance increases, entry created, event created
    
def test_debit_wallet_insufficient_balance():
    # Given: A wallet with low balance
    # When: Attempting to debit more than balance
    # Then: Raises ValidationError
    
def test_concurrent_debit_operations():
    # Given: A wallet with balance
    # When: Multiple concurrent debit operations
    # Then: All operations succeed without race conditions
```

### GraphQL Tests
```python
def test_wallet_query_as_owner():
    # Given: Authenticated user with wallet
    # When: Querying own wallet
    # Then: Returns wallet data
    
def test_wallet_topup_approve_as_staff():
    # Given: Staff user and pending top-up request
    # When: Approving request
    # Then: Wallet credited, request status updated
```

## Integration Points

### Checkout Integration

**File**: `saleor/checkout/complete_checkout.py`

Add wallet commit logic after successful checkout:

```python
if checkout.wallet_reservation_id:
    from saleor.wallet.utils import commit_wallet_reservation
    
    wallet = checkout.user.wallets.get(currency=checkout.currency)
    commit_wallet_reservation(
        wallet=wallet,
        amount=checkout.wallet_amount,
        user=checkout.user,
        order=order,
        checkout=checkout,
        idempotency_key=f"checkout_{checkout.pk}_commit",
    )
```

### Order Refund Integration

**File**: `saleor/order/actions.py`

Add wallet refund option:

```python
def refund_order_to_wallet(order, amount, staff_user):
    from saleor.wallet.utils import refund_to_wallet, get_or_create_wallet
    
    wallet = get_or_create_wallet(
        user=order.user,
        currency=order.currency,
    )
    
    return refund_to_wallet(
        wallet=wallet,
        amount=amount,
        user=staff_user,
        order=order,
        reason="Order refund",
        idempotency_key=f"order_{order.pk}_refund_{amount}",
    )
```

## Migration

Initial migration created: `saleor/wallet/migrations/0001_initial.py`

**Includes**:
- All model tables
- Indexes for performance
- Unique constraints
- Foreign key relationships

**To apply**:
```bash
python manage.py migrate wallet
```

## Future Enhancements

- Multi-currency wallet support per user
- Wallet-to-wallet transfers
- Scheduled top-ups
- Wallet limits and thresholds
- Wallet expiration policies
- Loyalty points integration
- Webhook events for wallet operations
- Export wallet statements
- Wallet analytics and reporting

## Support

For questions or issues, refer to:
- `WALLET_IMPLEMENTATION_STATUS.md` - Detailed implementation status
- `WALLET_IMPLEMENTATION_SUMMARY.md` - Complete implementation summary
- Saleor documentation: https://docs.saleor.io
