# AGENTS.md (for sawa-backend)

> **📌 Important Note**: This file is linked with [PROJECT_MEMORY.md](PROJECT_MEMORY.md) which contains comprehensive project analysis, all modules details, environment variables, and complete technical documentation. Read both files together for full project understanding.

This file provides architectural context, commands, and coding conventions for AI agents working on the `sawa-backend` (Saleor-based) headless e-commerce project.

## Project Overview
`sawa-backend` is a highly scalable, API-first headless e-commerce backend built on Saleor. It uses Domain-Driven Design (DDD) to separate business logic into isolated modules. The core API is served via **GraphQL**.

### Core Modules & Domains
The project is divided into 32 distinct modules, located under the `saleor/` root directory. Key domains include:

**Foundation & API**
- `graphql/`: The heart of the project. Contains the GraphQL Schema (~1MB), Mutations, Resolvers, and DataLoaders.
- `core/`: Core utilities including JWT handling, Tracing, OpenTelemetry, DB Routers, and central database locks.
- `asgi/`: ASGI server configuration (CORS, Gzip, Health Check, Telemetry).

**Commerce & Operations**
- `account/`: User management, addresses, authentication, and brute-force throttling.
- `product/`: Catalog, product types, variants, and product management.
- `checkout/`: Shopping cart management and checkout completion flows.
- `order/`: Order fulfillment, split payments, and returns.
- `payment/`: Payment orchestration supporting Stripe, Braintree, Razorpay, etc.
- `shipping/`: Shipping methods, zones, and fulfillment.
- `warehouse/`: Inventory and stock management.

**Features & Customizations**
- `app/`: External app system and iframe extensions.
- `plugins/`: Plugin framework (Webhooks, Email, Avatax, SendGrid, OIDC).
- `webhook/`: Outbound and inbound webhook infrastructure.
- `discount/`: Promotions, sales, and vouchers.
- `giftcard/`: Gift card creation and management.
- `channel/`: Multi-currency and multi-language channel setups.
- `tax/`: Tax calculation engine.
- `attribute/`: Dynamic properties for products and pages.
- `page/` & `menu/`: CMS functionality and navigation mapping.

**Background & Infrastructure**
- `schedulers/`: Background task scheduling via Celery.
- `thumbnail/`: On-the-fly image thumbnail generation.
- `csv/`: Data export and import functionalities.

## Technology Stack
- **Language**: Python 3.12
- **Framework**: Django (v5+)
- **API**: GraphQL (Graphene, graphql-core)
- **Database**: PostgreSQL (psycopg 3)
- **Background Tasks**: Celery (with Redis/SQS broker)
- **Server**: Uvicorn (ASGI)
- **Dependency Management**: uv

## Setup & Execution Commands
- **Install dependencies**: `uv sync`
- **Run dev server**: `python manage.py runserver` or `uvicorn saleor.asgi:application --reload`
- **Run Celery worker**: `celery --app saleor.celeryconf:app worker -E`
- **Run tests**: `pytest`
- **Linting & Formatting**: `ruff check .`
- **Build GraphQL Schema**: `python manage.py get_graphql_schema`

## Architecture & Code Style Guidelines

### 1. Concurrency & Thread Safety (Critical)
- **Never** perform traditional counter updates like `instance.count += 1`. Always use atomic `F() expressions` (e.g., `F('count') + 1`).
- Prevent Race Conditions: ALWAYS use `select_for_update()` for row-level locking when modifying critical entities (Orders, Checkouts, Vouchers).
- Wrap critical mutations (like payment processing or checkout completion) in `traced_atomic_transaction()` to guarantee ACID compliance.

### 2. GraphQL Performance
- **DataLoader Pattern**: You MUST use DataLoaders in GraphQL resolvers when fetching related data to completely prevent N+1 query problems.
- **Input Validation**: Use Pydantic models for complex nested input validation before saving to the Django ORM.
- Keep list query sizes strictly limited (default max 100 items) to prevent OOM errors.

### 3. Migrations & Database Operations
- **Do not modify old migration files** (files in `*/migrations/`). If a schema change is needed, create a new migration.
- **Heavy Data Migrations**: Never perform massive data alterations synchronously in a Django migration. Instead, use Celery background tasks to migrate data in small batches (e.g., 1000 records per task) to prevent long transaction locks on PostgreSQL.

## Testing Instructions
- **Structure**: Follow the `Given / When / Then` pattern for test readability.
- **Mocking**: Prefer using real database fixtures (provided in `conftest.py` and `module/tests/fixtures/`) over mocking objects whenever possible.
- **Async Tests**: Ensure async loops are handled correctly using `pytest.mark.asyncio`.


---

## Related Documentation

### 📚 PROJECT_MEMORY.md
For comprehensive project documentation including:
- Complete module breakdown (all 32 modules)
- All environment variables with examples
- Database models and relationships
- Celery scheduled tasks details
- File structure and organization
- Security and performance configurations
- Allowed file types and storage options
- Complete middleware and ASGI stack
- All GraphQL endpoints and limits

**Location**: [PROJECT_MEMORY.md](PROJECT_MEMORY.md)

**When to use**:
- When you need detailed information about any module
- When setting up environment variables
- When understanding the complete architecture
- When working with specific features (payments, webhooks, etc.)
- When debugging configuration issues

---

**Quick Reference**:
- **AGENTS.md** (this file) → Coding guidelines, best practices, critical rules
- **PROJECT_MEMORY.md** → Complete technical documentation, all modules, configurations
