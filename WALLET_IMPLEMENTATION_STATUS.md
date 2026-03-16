# Wallet System Implementation Status for SAWA

## ✅ Completed Components

### 1. Domain Models (`saleor/wallet/models.py`)
- **Wallet**: Main wallet model with balance tracking
  - Per user + currency scope (not per channel - allows cross-channel usage)
  - `current_balance_amount`: Total balance
  - `reserved_balance_amount`: Amount held during checkout
  - `spendable_balance`: Computed property (current - reserved)
  - Metadata support via `ModelWithMetadata`
  - Search vector support for dashboard
  
- **WalletEntry**: Immutable ledger for audit trail
  - Entry types: credit, debit, reserve, release, refund, adjustment
  - Balance snapshots after each operation
  - Actor tracking (user/app)
  - Related objects (order/checkout/topup_request)
  - Idempotency key support
  
- **WalletTopUpRequest**: Bank transfer approval workflow
  - Status: pending, approved, rejected
  - Bank reference fields
  - Customer and staff notes
  - Reviewer tracking
  - Metadata support
  
- **WalletEvent**: Timeline events for user-friendly audit log

### 2. Event System (`saleor/wallet/events.py`)
All event creation functions implemented:
- `wallet_credited_event`
- `wallet_debited_event`
- `wallet_reserved_event`
- `wallet_reservation_released_event`
- `wallet_refunded_event`
- `wallet_topup_requested_event`
- `wallet_topup_approved_event`
- `wallet_topup_rejected_event`
- `wallet_manual_adjustment_event`
- `wallet_note_added_event`

### 3. Service Layer (`saleor/wallet/utils.py`)
Thread-safe operations with proper locking:
- `get_or_create_wallet`: Safe wallet creation
- `credit_wallet`: Add funds with idempotency
- `debit_wallet`: Remove funds with balance check
- `reserve_wallet_balance`: Hold funds during checkout
- `release_wallet_reservation`: Release held funds
- `commit_wallet_reservation`: Convert reservation to debit
- `refund_to_wallet`: Refund back to wallet
- `create_manual_adjustment`: Staff-only balance adjustment
- `create_topup_request`: Customer creates top-up request
- `approve_topup_request`: Staff approves and credits wallet
- `reject_topup_request`: Staff rejects request

All functions use:
- `@traced_atomic_transaction()` for ACID compliance
- `select_for_update()` for row-level locking
- `F()` expressions for atomic updates
- Idempotency key support where needed

### 4. Error Codes (`saleor/wallet/error_codes.py`)
Comprehensive error codes for all scenarios:
- Balance errors (insufficient, negative, invalid amount)
- Top-up errors (already processed, invalid transition)
- Reservation errors (not found, invalid state)
- Permission errors
- Idempotency errors

### 5. Configuration
- Added to `INSTALLED_APPS` in `saleor/settings.py`
- Created `saleor/wallet/apps.py`
- Created initial migration (`0001_initial.py`)

### 6. GraphQL Foundation
- Created `saleor/graphql/wallet/` directory
- Added `DOC_CATEGORY_WALLET` to doc categories
- Created `enums.py` with GraphQL enums

## 🚧 Components to Complete

### 1. GraphQL Types (`saleor/graphql/wallet/types.py`)
Need to create:
```python
- WalletType: Main wallet GraphQL type
- WalletEntryType: Ledger entry type
- WalletTopUpRequestType: Top-up request type
- WalletEventType: Event type
- WalletBalanceType: Balance breakdown type
```

### 2. GraphQL Mutations
Need to create in `saleor/graphql/wallet/mutations/`:

**Customer mutations:**
- `wallet_topup_request_create.py`: Create top-up request
- `wallet_apply_to_checkout.py`: Reserve wallet for checkout
- `wallet_remove_from_checkout.py`: Release reservation

**Staff mutations:**
- `wallet_topup_approve.py`: Approve top-up request
- `wallet_topup_reject.py`: Reject top-up request
- `wallet_manual_adjustment.py`: Manual balance adjustment
- `wallet_refund.py`: Refund to wallet

**Internal/lifecycle mutations:**
- `wallet_commit_reservation.py`: Commit reservation on order creation

### 3. GraphQL Queries (`saleor/graphql/wallet/resolvers.py`)
Need to implement:
- `wallet`: Get single wallet by ID
- `wallets`: List wallets (staff only, with pagination)
- `me.wallet`: Get authenticated user's wallet
- `walletEntries`: List ledger entries
- `walletTopUpRequests`: List top-up requests
- `walletTopUpRequest`: Get single top-up request

### 4. Filters and Sorters
- `saleor/graphql/wallet/filters.py`: Filter wallets, entries, requests
- `saleor/graphql/wallet/sorters.py`: Sort options

### 5. DataLoaders (`saleor/graphql/wallet/dataloaders.py`)
To prevent N+1 queries:
- `WalletByUserIdLoader`
- `WalletByIdLoader`
- `WalletEntriesByWalletIdLoader`
- `WalletEventsByWalletIdLoader`
- `WalletTopUpRequestsByWalletIdLoader`

### 6. Schema (`saleor/graphql/wallet/schema.py`)
Wire everything together:
```python
class WalletQueries(graphene.ObjectType):
    wallet = ...
    wallets = ...
    wallet_topup_request = ...
    wallet_topup_requests = ...

class WalletMutations(graphene.ObjectType):
    wallet_topup_request_create = ...
    wallet_topup_approve = ...
    # ... etc
```

### 7. Checkout/Order Integration
**Critical integration points:**

**In `saleor/checkout/complete_checkout.py`:**
- After successful checkout completion, call `commit_wallet_reservation()`
- On failure, call `release_wallet_reservation()`

**In `saleor/checkout/utils.py`:**
- Add wallet balance to available payment methods
- Calculate remaining amount after wallet

**In `saleor/order/actions.py`:**
- On order cancellation, refund wallet amount if applicable
- On order refund, support refund to wallet option

**In `saleor/checkout/models.py`:**
- Add fields to track wallet usage:
  ```python
  wallet_amount = MoneyField(...)
  wallet_reservation_id = UUIDField(...)
  ```

### 8. Tests
Need comprehensive test coverage:

**Model tests (`saleor/wallet/tests/test_models.py`):**
- Wallet creation
- Balance calculations
- Unique constraints

**Service tests (`saleor/wallet/tests/test_utils.py`):**
- Credit/debit operations
- Reservation flow
- Concurrency safety
- Idempotency
- Error cases

**GraphQL tests (`saleor/graphql/wallet/tests/`):**
- Query tests
- Mutation tests
- Permission tests
- Integration tests with checkout/order

### 9. Permissions
Currently using `PaymentPermissions.HANDLE_PAYMENTS` for wallet operations.

Consider if dedicated permission is needed:
```python
class WalletPermissions(BasePermissionEnum):
    MANAGE_WALLETS = "wallet.manage_wallets"
```

If added, update:
- `saleor/permission/enums.py`
- All mutation Meta classes
- Migration for permission

### 10. Search Support
If needed for dashboard search:
- `saleor/wallet/search.py`: Search vector update functions
- Celery task for search index updates
- Add to `CELERY_BEAT_SCHEDULE` if needed

## 🎯 Integration Architecture

### Checkout Flow with Wallet

```
1. Customer adds items to checkout
2. Customer applies wallet to checkout
   → walletApplyToCheckout mutation
   → Validates spendable balance
   → Calls reserve_wallet_balance()
   → Stores reservation in checkout
   
3. Customer completes checkout
   → In complete_checkout():
   → If wallet was used:
     → Call commit_wallet_reservation()
     → Creates order with wallet payment record
   → If checkout fails:
     → Call release_wallet_reservation()
     
4. Order is created
   → Wallet debit is committed
   → Ledger entry links to order
   → Event created
```

### Top-Up Flow

```
1. Customer creates top-up request
   → walletTopUpRequestCreate mutation
   → Creates WalletTopUpRequest (status=PENDING)
   → Event created
   
2. Staff reviews request
   → Views in dashboard
   → Checks bank transfer
   
3. Staff approves
   → walletTopUpApprove mutation
   → Calls approve_topup_request()
   → Credits wallet
   → Updates request status
   → Events created
   
OR Staff rejects
   → walletTopUpReject mutation
   → Updates request status
   → No balance change
   → Event created
```

### Refund Flow

```
1. Order needs refund
2. Staff initiates refund to wallet
   → walletRefund mutation
   → Validates order and amount
   → Calls refund_to_wallet()
   → Credits wallet
   → Ledger entry links to order
   → Event created
```

## 📋 Next Steps Priority

1. **Create GraphQL types** - Foundation for API
2. **Create customer mutations** - Enable customer usage
3. **Create staff mutations** - Enable staff management
4. **Create queries and resolvers** - Enable data retrieval
5. **Add DataLoaders** - Prevent N+1 queries
6. **Integrate with checkout** - Make it functional
7. **Add tests** - Ensure correctness
8. **Add search support** - Dashboard usability

## 🔒 Security Considerations

- ✅ All balance operations use row-level locking
- ✅ Atomic updates with F() expressions
- ✅ Idempotency keys for critical operations
- ✅ Immutable audit trail
- ⚠️ Need permission checks in all mutations
- ⚠️ Need ownership validation (user can only access own wallet)
- ⚠️ Need staff-only checks for approval/adjustment operations

## 📊 Dashboard Requirements

For future dashboard integration, the API provides:
- Wallet list with pagination and filters
- Balance breakdown (current, reserved, spendable)
- Transaction history with full details
- Top-up request management
- Approval/rejection workflow
- Manual adjustment capability
- Event timeline
- Search and filter support

## 🎓 Design Decisions Rationale

### Why per user + currency (not per channel)?
- Better UX: User can spend wallet across all channels
- Simpler model: No channel-specific balance fragmentation
- Real-world alignment: Stored-value accounts work this way
- Channel restrictions can be enforced at business logic layer if needed

### Why separate reserved_balance?
- Prevents double spending during concurrent checkouts
- Clear visibility of held vs available funds
- Supports checkout abandonment without balance loss
- Enables proper reservation lifecycle

### Why immutable ledger entries?
- Complete audit trail
- Regulatory compliance
- Debugging and reconciliation
- Balance verification
- No data loss

### Why idempotency keys?
- Safe retries on network failures
- Prevents duplicate credits/debits
- Critical for payment operations
- Aligns with payment industry standards

## 🚀 Production Readiness Checklist

- [x] Models with proper indexes
- [x] Thread-safe service layer
- [x] Atomic operations
- [x] Error handling
- [x] Event system
- [ ] GraphQL API complete
- [ ] Checkout integration
- [ ] Order integration
- [ ] Comprehensive tests
- [ ] Permission system
- [ ] Documentation
- [ ] Migration tested
- [ ] Performance tested
- [ ] Security reviewed

## 📝 Notes for Dashboard Team

When building dashboard UI, you'll need:

1. **Wallet List Page**
   - Query: `wallets` with filters (user, currency, status)
   - Display: user email, currency, balances, created date
   - Actions: view details, manual adjustment

2. **Wallet Detail Page**
   - Query: `wallet` by ID
   - Display: full balance breakdown, user info
   - Tabs: transactions, events, top-up requests
   - Actions: manual adjustment, add note

3. **Top-Up Requests Page**
   - Query: `walletTopUpRequests` with filters (status, date)
   - Display: user, amount, bank reference, status, date
   - Actions: approve, reject, view details

4. **Top-Up Request Detail Page**
   - Query: `walletTopUpRequest` by ID
   - Display: all request details, customer note
   - Form: staff note, rejection reason
   - Actions: approve, reject

5. **User Profile Integration**
   - Add wallet section to user detail page
   - Show wallet balance and recent transactions
   - Link to full wallet detail

All queries support:
- Pagination (first/last/before/after)
- Filtering (by status, date range, user, etc.)
- Sorting (by date, amount, status)
- Search (by user email, reference numbers)
