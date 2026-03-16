# ذاكرة المشروع التشغيلية: `sawa-backend`

> آخر تحديث: 2026-03-16
> الغرض: هذا الملف هو ذاكرة عمل دائمة تساعد أي وكيل/مطوّر على فهم المشروع بسرعة والعمل عليه بأقل قدر ممكن من الأخطاء.

## 1. ملخص تنفيذي

- المشروع هو `sawa-backend`، وهو backend مبني على Saleor 3.23.0-a.0.
- المنصة `headless` و`API-first` وتعتمد على GraphQL كنقطة التعامل الأساسية مع النظام.
- نقطة الـ API الرئيسية هي `POST /graphql/`.
- إطار العمل: Django 5.2.x مع ASGI عبر Uvicorn.
- اللغة الأساسية: Python 3.12.
- المهام الخلفية: Celery.
- قاعدة البيانات: PostgreSQL مع دعم `primary/replica`.
- الكاش والـ broker عادة عبر Redis، مع دعم SQS لبعض سيناريوهات Celery/Webhooks.

## 2. منهجية هذا التحليل

هذا الملف مبني على:

- مسح بنيوي شامل لكل الملفات عبر `rg --files`.
- قراءة عميقة لملفات التشغيل المركزية:
  - `manage.py`
  - `saleor/settings.py`
  - `saleor/asgi/__init__.py`
  - `saleor/celeryconf.py`
  - `saleor/urls.py`
  - `saleor/graphql/api.py`
  - `saleor/graphql/views.py`
  - `saleor/graphql/context.py`
  - `saleor/graphql/core/context.py`
  - `saleor/core/db/connection.py`
  - `saleor/core/tracing.py`
  - `saleor/plugins/manager.py`
  - `saleor/webhook/utils.py`
  - `saleor/webhook/transport/asynchronous/transport.py`
  - `saleor/webhook/transport/synchronous/transport.py`
  - `saleor/checkout/complete_checkout.py`
  - `saleor/order/actions.py`
  - `saleor/payment/utils.py`
  - `conftest.py`
  - `saleor/tests/fixtures.py`
  - `saleor/tests/utils.py`
- مطابقة ما في الشفرة مع تعليمات `[AGENTS.md](AGENTS.md)` و`[saleor/graphql/AGENTS.md](saleor/graphql/AGENTS.md)`.

مهم: لم تتم قراءة كل سطر من آلاف الملفات يدويًا، لكن تمت مراجعة الهيكل الكامل للمشروع وقراءة الملفات المحورية التي تحكم السلوك الحقيقي للتطبيق.

## 3. لقطة سريعة عن حجم المشروع

- إجمالي الملفات تحت `saleor/`: حوالي 4484 ملفًا.
- أكبر مساحة عمل فعليًا هي `saleor/graphql/`.
- أكثر الوحدات نشاطًا خارج الـ migrations تقريبًا:
  - `graphql`: 1537 ملفًا
  - `tests`: 365
  - `plugins`: 228
  - `core`: 135
  - `payment`: 112
  - `webhook`: 111
  - `checkout`: 57
  - `order`: 57
  - `product`: 48
  - `app`: 47
  - `discount`: 36

هذه الأرقام توضح أن معظم العمل الحقيقي يقع في:

- طبقة GraphQL
- المدفوعات
- الـ webhooks / plugins
- checkout / order
- البنية الأساسية في `core`

## 4. نقاط الدخول الفعلية للتطبيق

### 4.1 تشغيل Django

- `manage.py`
- يضبط `DJANGO_SETTINGS_MODULE=saleor.settings`

### 4.2 تشغيل ASGI

- `saleor/asgi/__init__.py`
- يبني التطبيق بهذا التسلسل:
  1. `get_asgi_application()`
  2. health check على `/health/`
  3. gzip
  4. CORS
  5. telemetry middleware
  6. usage telemetry إن كانت مفعلة
- ثم يستدعي `preload_app()` لتحميل الـ URL resolver والتليمتري مبكرًا.

### 4.3 تشغيل Celery

- `saleor/celeryconf.py`
- يعرّف تطبيق Celery باسم `saleor`
- `task_cls="saleor.core.tasks:RestrictWriterDBTask"`
- يكتشف:
  - `tasks.py` في التطبيقات
  - مهام data migrations القديمة عبر `related_name`
  - مهام الـ plugins
  - مهام search tasks

### 4.4 الـ URLs

- `saleor/urls.py`
- المسارات الأساسية:
  - `/graphql/`
  - `/digital-download/<token>/`
  - `/plugins/...`
  - `/thumbnail/...`
  - `/.well-known/jwks.json`
- في وضع `DEBUG` يضيف:
  - `/media/`
  - `/static/`
  - الصفحة الرئيسية

## 5. أوامر التشغيل المهمة

### 5.1 الاعتماديات

```bash
uv sync
```

### 5.2 التشغيل المحلي

```bash
python manage.py runserver
```

أو:

```bash
uvicorn saleor.asgi:application --reload
```

### 5.3 Celery

```bash
celery --app saleor.celeryconf:app worker -E
celery --app saleor.celeryconf:app beat --scheduler saleor.schedulers.schedulers.DatabaseScheduler
```

### 5.4 الاختبارات

```bash
pytest
pytest --reuse-db
```

### 5.5 اللنت

```bash
ruff check .
```

### 5.6 توليد schema

الأمر المرجعي الموجود في المشروع:

```bash
python manage.py get_graphql_schema
```

أفضل تنفيذ عملي عند تحديث GraphQL:

```bash
python manage.py get_graphql_schema > saleor/graphql/schema.graphql
```

ملاحظة مهمة:

- يوجد ملفان ناتجان للـ schema:
  - `schema.graphql`
  - `saleor/graphql/schema.graphql`
- حجمهما متقارب لكنهما ليسا متطابقين حرفيًا في النسخة الحالية، لذلك يجب الانتباه لتحديث الملف المعتمد في workflow الخاص بالفريق.

## 6. الاعتماديات والتقنيات الأساسية

من `pyproject.toml`:

- Django 5.2.11
- Graphene + `graphql-core<3`
- PostgreSQL عبر `psycopg`
- Celery مع Redis/SQS
- `pydantic` v2
- `orjson`
- `opentelemetry`
- `sentry-sdk`
- بوابات دفع متعددة:
  - Stripe
  - Braintree
  - Razorpay
  - Authorize.Net
  - Bank Transfer
  - NP Atobarai

يوجد أيضًا `package.json` لكنه محدود جدًا ويستخدم أساسًا لـ `release-it` وليس لتشغيل الواجهة الأمامية.

## 7. الإعدادات المركزية في `saleor/settings.py`

هذا الملف هو المصدر الأهم لفهم سلوك النظام.

### 7.1 قواعد البيانات

- الاتصال الأساسي:
  - `DATABASE_URL`
  - الافتراضي المحلي: `postgres://saleor:saleor@localhost:5432/saleor`
- الاتصال replica:
  - `DATABASE_URL_REPLICA`
  - أو fallback إلى نفس الاتصال الأساسي
- `DATABASE_ROUTERS = ["saleor.core.db_routers.PrimaryReplicaRouter"]`

### 7.2 البريد

- `EMAIL_URL`
- `USER_EMAIL_URL`
- دعم SendGrid إذا ضُبط:
  - `SENDGRID_USERNAME`
  - `SENDGRID_PASSWORD`

### 7.3 التخزين

الأنظمة المدعومة:

- Amazon S3
- Google Cloud Storage
- Azure Storage

الاختيار يتم ديناميكيًا داخل `STORAGES`.

### 7.4 الكاش

- `CACHE_URL` أو `REDIS_URL`
- `CACHES["default"]["TIMEOUT"]` افتراضيًا `7 days`

### 7.5 Celery

- `CELERY_BROKER_URL`
- `CELERY_RESULT_BACKEND`
- إذا لم يوجد broker تصبح المهام eager محليًا:
  - `CELERY_TASK_ALWAYS_EAGER = not CELERY_BROKER_URL`

### 7.6 GraphQL limits

- `GRAPHQL_PAGINATION_LIMIT = 100`
- `GRAPHQL_QUERY_MAX_COMPLEXITY = 50000`
- `FEDERATED_QUERY_MAX_ENTITIES = 100`

### 7.7 Checkout / Payment / Inventory timeouts

- `RESERVE_DURATION = 45`
- `CHECKOUT_PRICES_TTL = 1 hour`
- `CHECKOUT_DELIVERY_OPTIONS_TTL = 24 hours`
- `CHECKOUT_TTL_BEFORE_RELEASING_FUNDS = 6 hours`
- `CHECKOUT_COMPLETION_LOCK_TIME = 3 minutes`
- `ANONYMOUS_CHECKOUTS_TIMEDELTA = 30 days`
- `USER_CHECKOUTS_TIMEDELTA = 90 days`
- `EMPTY_CHECKOUTS_TIMEDELTA = 6 hours`

### 7.8 default seed/config

- `DEFAULT_CHANNEL_SLUG = "default-channel"`
- `POPULATE_DEFAULTS = True`

### 7.9 الأمان والاتصالات الخارجية

- `HTTP_IP_FILTER_ENABLED = True`
- `HTTP_IP_FILTER_ALLOW_LOOPBACK_IPS = False` افتراضيًا
- `.env.example` يفعّل loopback محليًا

### 7.10 التليمتري والمراقبة

- `SENTRY_DSN`
- `OBSERVABILITY_BROKER_URL`
- `BREAKER_BOARD_ENABLED`
- `ENABLE_LIMITING_WEBHOOKS_FOR_IDENTICAL_PAYLOADS`

## 8. خريطة الوحدات الأساسية

### 8.1 Foundation / API

#### `saleor/graphql/`

- أكبر طبقة في المشروع.
- تحتوي:
  - schema composition
  - queries
  - mutations
  - types
  - dataloaders
  - validation
  - federation helpers
  - tests كثيفة جدًا

ملفات محورية:

- `saleor/graphql/api.py`
- `saleor/graphql/views.py`
- `saleor/graphql/context.py`
- `saleor/graphql/core/context.py`
- `saleor/graphql/core/dataloaders.py`
- `saleor/graphql/query_cost_map.py`

#### `saleor/core/`

المكان الأهم بعد GraphQL، ويضم:

- logging
- middleware
- DB helpers
- telemetry
- tasks
- HTTP client
- JWT/auth helpers
- caching/search utilities
- event payload/storage models

ملفات محورية:

- `saleor/core/db/connection.py`
- `saleor/core/db_routers.py`
- `saleor/core/tracing.py`
- `saleor/core/http_client.py`
- `saleor/core/tasks.py`
- `saleor/core/models.py`

#### `saleor/asgi/`

تشغيل الـ ASGI وطبقات cross-cutting:

- CORS
- health checks
- gzip
- telemetry

### 8.2 Commerce domains

#### `saleor/account/`

- المستخدمون والعناوين والمصادقة
- throttling
- notifications
- user events

#### `saleor/product/`

- الكتالوج
- variants
- collections
- search/indexing
- product/channel listings

#### `saleor/checkout/`

- cart lifecycle
- checkout calculations
- checkout completion
- delivery context
- checkout locks

أهم ملف حساس:

- `saleor/checkout/complete_checkout.py`

#### `saleor/order/`

- order lifecycle
- fulfillment
- refunds / replacement flows
- order status transitions
- order tasks/events/search

أهم ملف حساس:

- `saleor/order/actions.py`

#### `saleor/payment/`

- payment orchestration
- transaction events
- gateway requests/responses
- tokenization / session handling
- refund/reversal workflows

أهم ملف حساس:

- `saleor/payment/utils.py`

#### `saleor/warehouse/`

- stock
- allocations
- reservations
- deallocation / fulfillment stock changes

### 8.3 Extension / customization domains

#### `saleor/plugins/`

- plugin system
- builtin plugins
- payment/email/tax/oidc/webhook plugin integrations

الملف المحوري:

- `saleor/plugins/manager.py`

#### `saleor/webhook/`

- webhook models
- event lookup
- payload delivery
- retry/circuit breaker/observability
- sync + async transports

ملفات محورية:

- `saleor/webhook/utils.py`
- `saleor/webhook/transport/asynchronous/transport.py`
- `saleor/webhook/transport/synchronous/transport.py`

#### `saleor/app/`

- apps الخارجية
- manifest validation
- app installation
- app tokens/extensions

#### `saleor/tax/`

- tax calculation logic
- webhook parsing

#### `saleor/discount/`

- promotions
- vouchers
- rule recalculation

### 8.4 Supporting modules

- `channel`
- `attribute`
- `page`
- `menu`
- `giftcard`
- `csv`
- `invoice`
- `site`
- `thumbnail`
- `permission`
- `translations`
- `seo`
- `schedulers`

## 9. كيف تُبنى طبقة GraphQL فعليًا

### 9.1 تركيب الـ schema

`saleor/graphql/api.py` يقوم بدمج جميع الوحدات عبر multiple inheritance:

- `Query(...)`
- `Mutation(...)`

ثم يبني schema federated عبر:

- `build_federated_schema(...)`

### 9.2 الـ GraphQL view

`saleor/graphql/views.py` ليس view افتراضيًا بسيطًا، بل implementation مخصص يدعم:

- Playground
- batching
- observability
- tracing
- JSON serialization عبر `orjson`
- query cost accounting

### 9.3 الـ context

`saleor/graphql/context.py` يضيف إلى `request`:

- `dataloaders`
- `allow_replica`
- `request_time`
- `app`
- `user`
- `decoded_auth_token`

### 9.4 Replica-aware reads

`saleor/graphql/core/context.py` يحدد قاعدة مهمة:

- `allow_replica=True` في queries
- `allow_replica=False` في mutations

والدالة:

- `get_database_connection_name(context)`

هي الأساس لأي `.using(...)` صحيح داخل resolvers/loaders.

### 9.5 DataLoader pattern

المشروع يعتمد بقوة على DataLoaders داخل GraphQL لتجنب N+1.

أمثلة واضحة تظهر في:

- `saleor/graphql/product/dataloaders/`
- `saleor/graphql/checkout/dataloaders/`
- `saleor/graphql/app/dataloaders/`
- `saleor/graphql/webhook/dataloaders/`

قاعدة عملية:

- عند إضافة resolver يعيد relation أو lookup متكرر، ابحث أولًا عن DataLoader قائم.
- إذا لم يوجد، غالبًا يجب إنشاء واحد بدل تنفيذ query مباشر لكل عنصر.

### 9.6 قواعد GraphQL المحلية

من `saleor/graphql/AGENTS.md`:

- كل mutation يجب أن يملك error class خاصًا به.
- أي حقل/نوع/Mutation جديد يجب أن يوسم بـ `ADDED_IN_{VERSION}`.
- أي list input يجب أن تبقى بحد أقصى 100 عنصر ما لم ينص النظام على غير ذلك.
- الحقول التي تعتمد على `limit` يجب أن تسجل في `saleor/graphql/query_cost_map.py`.
- في `perform_mutation` يفضل الاعتماد على `Meta.permissions`.
- للـ input المعقد استخدم Pydantic ثم حوّل الأخطاء عبر:
  - `saleor/graphql/error.py::pydantic_to_validation_error`

## 10. الاتساق والمعاملات والتزامن

هذه من أهم المناطق في هذا المشروع.

### 10.1 قاعدة writer/replica

`saleor/core/db_routers.py`:

- الكتابة دائمًا على `default`
- العلاقات مسموحة

لكن الحماية الحقيقية تأتي من:

- `saleor/core/db/connection.py`

وفيه:

- `allow_writer()`
- `allow_writer_in_context()`
- `restrict_writer_middleware()`
- `log_writer_usage_middleware()`

المغزى:

- القراءة في queries ينبغي أن تستخدم replica عند الإمكان.
- الكتابة أو القراءة التي تعتمد على اتساق فوري داخل mutation يجب أن تمر بوضوح عبر writer.

### 10.2 المعاملات

`saleor/core/tracing.py` يعرّف:

- `traced_atomic_transaction()`

ويجب استخدامه في أي مسار حساس يحافظ على اتساق checkout/order/payment/stock.

### 10.3 الأقفال الصفّية

انتشار `select_for_update()` في المشروع كثيف جدًا، خصوصًا في:

- `saleor/checkout/complete_checkout.py`
- `saleor/checkout/utils.py`
- `saleor/order/actions.py`
- `saleor/order/utils.py`
- `saleor/payment/utils.py`
- `saleor/warehouse/management.py`
- `saleor/warehouse/reservations.py`
- `saleor/discount/utils/promotion.py`

### 10.4 التحديثات الذرية

انتشار `F()` واضح في:

- counts
- usage counters
- allocations
- stock quantities
- voucher usage

قاعدة لا يجب كسرها:

- لا تستخدم `obj.count += 1` في الكيانات الحساسة.
- استخدم `F("field") + 1` ثم `save(update_fields=[...])` أو `update(...)`.

## 11. أكثر المسارات حساسية في المشروع

### 11.1 إتمام الـ checkout

`saleor/checkout/complete_checkout.py`

هذا الملف هو من أكثر الملفات خطورة وتعقيدًا لأنه ينسّق بين:

- العناوين
- الشحن
- القسائم
- الهدايا
- الضرائب
- المدفوعات
- إنشاء الطلب
- الحجز/التخصيص للمخزون
- الإشعارات

أي تعديل هنا يجب أن يُختبر بعناية شديدة.

### 11.2 lifecycle الطلب

`saleor/order/actions.py`

يتعامل مع:

- order created
- order charged / paid
- fulfillment
- refund
- cancel
- replacement/return
- webhook event dispatching

### 11.3 payment orchestration

`saleor/payment/utils.py`

يتعامل مع:

- transaction events
- parsing/validation لردود البوابات
- refundability
- checkout/order payment line data
- store/list/delete stored payment methods

### 11.4 inventory correctness

المسارات الأهم:

- `saleor/warehouse/management.py`
- `saleor/warehouse/reservations.py`
- `saleor/warehouse/lock_objects.py`

## 12. نظام الـ plugins والـ webhooks

### 12.1 PluginsManager

`saleor/plugins/manager.py`:

- يدير plugins global وper-channel.
- يحمّل config من قاعدة البيانات.
- يحدد القراءة من replica أو default بحسب `_allow_replica`.
- يمرّر القيم بين plugins بالتسلسل.

### 12.2 webhooks lookup

`saleor/webhook/utils.py`:

- يجلب webhooks للأحداث المفردة أو المتعددة.
- يعتمد على replica في قراءات event/app/webhook.
- يفلتر حسب صلاحيات التطبيق أيضًا.

### 12.3 async transport

`saleor/webhook/transport/asynchronous/transport.py`:

- يبني payloads من subscription queries.
- ينشئ `EventPayload` و`EventDelivery`.
- يطلق retries.
- يربط observability وmetrics وtelemetry.

### 12.4 sync transport

`saleor/webhook/transport/synchronous/transport.py`:

- يرسل الطلب مباشرة.
- يدعم caching لنتائج بعض webhooks.
- يربط response parsing ببعض flows مثل taxes/payment transaction actions.

## 13. التحقق من المدخلات عبر Pydantic

الاستخدام الفعلي موجود في عدة مناطق، أهمها:

- `saleor/app/manifest_schema.py`
- `saleor/webhook/response_schemas/`
- `saleor/tax/webhooks/parser.py`
- `saleor/shipping/webhooks/shared.py`
- `saleor/payment/utils.py`
- `saleor/giftcard/gateway.py`

الخلاصة العملية:

- Pydantic موجود فعلًا وليس مجرد توصية نظرية.
- عند بناء input أو response schema جديد، اتبع نفس النمط الموجود، ثم اربط الأخطاء بـ GraphQL/Django validation المناسب.

## 14. المهام الخلفية والجدولة

`saleor/settings.py` يعرّف `CELERY_BEAT_SCHEDULE` ويشمل مهام دورية مهمة، مثل:

- حذف الحجوزات المنتهية
- حذف checkouts المنتهية
- حذف orders المنتهية
- تحديث search vectors
- تعطيل gift cards المنتهية
- إزالة apps المعلمة للحذف
- release funds for abandoned checkouts
- recalculate promotion rules
- automatic checkout completion

الملفات الأساسية للمهام:

- `saleor/account/tasks.py`
- `saleor/app/tasks.py`
- `saleor/checkout/tasks.py`
- `saleor/core/tasks.py`
- `saleor/csv/tasks.py`
- `saleor/discount/tasks.py`
- `saleor/giftcard/tasks.py`
- `saleor/order/tasks.py`
- `saleor/page/tasks.py`
- `saleor/payment/tasks.py`
- `saleor/product/tasks.py`
- `saleor/shipping/tasks.py`
- `saleor/warehouse/tasks.py`

## 15. الاختبارات

### 15.1 runner

`saleor/tests/runner.py`:

- يربط Django test command مع pytest.

### 15.2 `conftest.py`

يحمّل عددًا كبيرًا من fixture plugins من مختلف الوحدات.

### 15.3 replica testing

`saleor/tests/utils.py`:

- يعرّف `FakeDbReplicaConnection`
- `prepare_test_db_connections()`

هذا مهم لأن المشروع يختبر منطق replica/writer دون الحاجة إلى بيئة replica حقيقية داخل كل test.

### 15.4 fixtures مهمة

`saleor/tests/fixtures.py` يضيف:

- address/image fixtures
- query capture helpers
- telemetry helpers
- DB/query assertions

### 15.5 أماكن الاختبارات

الاختبارات موزعة على:

- `saleor/<module>/tests/`
- `saleor/graphql/<module>/tests/`
- `saleor/payment/gateways/*/tests/`
- `saleor/webhook/transport/*/tests/`
- `saleor/webhook/observability/tests/`

## 16. أين أعدّل عند الحاجة

### 16.1 إذا كان الطلب متعلقًا بالـ API

ابدأ من:

- `saleor/graphql/<domain>/schema.py`
- `saleor/graphql/<domain>/mutations/`
- `saleor/graphql/<domain>/types.py`
- `saleor/graphql/<domain>/dataloaders/`

### 16.2 إذا كان الطلب متعلقًا بالـ business logic نفسه

ابدأ من domain الحقيقي، وليس من GraphQL فقط:

- `saleor/checkout/`
- `saleor/order/`
- `saleor/payment/`
- `saleor/product/`
- `saleor/warehouse/`
- `saleor/discount/`

### 16.3 إذا كان الطلب متعلقًا بالتطبيقات الخارجية أو webhooks

راجع:

- `saleor/app/`
- `saleor/plugins/`
- `saleor/webhook/`
- `saleor/graphql/webhook/`

### 16.4 إذا كان الطلب متعلقًا بالـ auth / JWT / context

راجع:

- `saleor/graphql/context.py`
- `saleor/graphql/core/context.py`
- `saleor/core/auth.py`
- `saleor/core/jwt.py`
- `saleor/core/jwt_manager.py`

### 16.5 إذا كان الطلب متعلقًا بالأداء أو N+1

راجع:

- `saleor/graphql/*/dataloaders/`
- `saleor/graphql/core/dataloaders.py`
- `saleor/graphql/query_cost_map.py`
- استخدم `capture_queries` و`assert_num_queries` في الاختبارات

## 17. قواعد لا يجب كسرها أثناء التعديل

### 17.1 المعاملات والتزامن

- استخدم `traced_atomic_transaction()` في المسارات الحساسة.
- استخدم `select_for_update()` عند تعديل checkout/order/payment/stock/voucher state.
- استخدم `F()` للتحديثات العددية.

### 17.2 GraphQL

- لا تضف resolver يسبب N+1.
- لا تضف list input غير محدود.
- سجّل query cost عند إضافة `limit`.
- أضف error class مستقل لكل mutation.

### 17.3 البيانات والهجرات

- لا تعدّل migration قديمة.
- أنشئ migration جديدة فقط.
- data migrations الثقيلة لا تُنفذ دفعة واحدة داخل migration؛ استخدم batching أو Celery.

### 17.4 schema artifacts

- إذا عدّلت GraphQL types، حدّث schema الناتجة.
- تأكد أي ملف schema هو المعتمد لدى الفريق قبل الإنهاء النهائي.

## 18. ملفات ووثائق يجب تذكرها دائمًا

- `AGENTS.md`
- `saleor/graphql/AGENTS.md`
- `README.md`
- `MOBILE_API_REFERENCE.md`
- `schema.graphql`
- `saleor/graphql/schema.graphql`
- `PROJECT_MEMORY.md` هذا الملف

## 19. ملاحظات عملية خاصة بهذا المستودع

- يوجد `MOBILE_API_REFERENCE.md` وهو دليل موجّه لتطبيقات الهاتف. مفيد كمرجع وظيفي، لكنه ليس بديلاً عن schema الفعلية.
- `saleor/patch_local.py` يطبّق patch على `asgiref.local.Local` لتقليل memory leaks.
- `saleor/graphql/graphql_core.py` و`saleor/graphql/promise.py` يطبّقان patches لمعالجة مشاكل reference cycles / memory leaks / writer access أثناء التنفيذ.
- `saleor/core/http_client.py` يستخدم `requests_hardened` مع IP filtering وtimeouts الافتراضية.

## 20. checklist قبل أي تعديل مستقبلي

1. حدّد هل التغيير GraphQL فقط أم Business Logic أيضًا.
2. حدّد إن كان المسار يلمس checkout/order/payment/stock.
3. إن كان نعم، راجع الأقفال والمعاملات قبل لمس الشفرة.
4. ابحث عن DataLoader أو service موجود قبل إنشاء منطق جديد.
5. أضف أو حدّث الاختبارات في طبقة الـ domain و/أو GraphQL حسب الحاجة.
6. شغّل على الأقل:

```bash
ruff check .
pytest <targeted-tests>
```

7. إذا عدّلت GraphQL schema/types، حدّث artifact الخاص بالـ schema.

## 21. خلاصة تشغيلية قصيرة

إذا أردت فهم المشروع بسرعة قبل أي مهمة جديدة:

- ابدأ بـ `saleor/settings.py`
- ثم `saleor/graphql/api.py` و`saleor/graphql/views.py`
- ثم domain المستهدف نفسه
- ثم اختبارات ذلك domain

إذا كان التعديل يمس:

- checkout: ابدأ بـ `saleor/checkout/complete_checkout.py`
- order: ابدأ بـ `saleor/order/actions.py`
- payment: ابدأ بـ `saleor/payment/utils.py`
- webhook/plugin: ابدأ بـ `saleor/webhook/` و`saleor/plugins/manager.py`

هذه هي أقصر طريق آمن للعمل على المشروع دون ضياع أو كسر سلوك حساس.
