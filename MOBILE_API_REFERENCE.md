# 📱 Sawa Mobile API Reference

> **دليل شامل لمطوري تطبيقات الهاتف** — يحتوي على جميع الـ Endpoints المتاحة في Sawa Backend

---

## 📋 جدول المحتويات

- [نظرة عامة](#-نظرة-عامة)
- [الاتصال بالـ API](#-الاتصال-بالـ-api)
- [المصادقة (Authentication)](#-المصادقة-authentication)
- [الحساب والعناوين (Account)](#-الحساب-والعناوين-account)
- [المنتجات والكتالوج (Products)](#-المنتجات-والكتالوج-products)
- [سلة الشراء (Checkout)](#-سلة-الشراء-checkout)
- [الطلبات (Orders)](#-الطلبات-orders)
- [الدفع (Payment)](#-الدفع-payment)
- [الشحن (Shipping)](#-الشحن-shipping)
- [القنوات (Channels)](#-القنوات-channels)
- [التخفيضات والكوبونات (Discounts)](#-التخفيضات-والكوبونات-discounts)
- [بطاقات الهدايا (Gift Cards)](#-بطاقات-الهدايا-gift-cards)
- [القوائم (Menus)](#-القوائم-menus)
- [الصفحات (Pages)](#-الصفحات-pages)
- [المتجر (Shop)](#-المتجر-shop)
- [السمات (Attributes)](#-السمات-attributes)
- [الترجمات (Translations)](#-الترجمات-translations)
- [Metadata](#-metadata)
- [التعامل مع الأخطاء](#-التعامل-مع-الأخطاء)
- [أمثلة عملية](#-أمثلة-عملية)

---

## 🌐 نظرة عامة

| الخاصية | التفاصيل |
|---------|---------|
| **نوع الـ API** | GraphQL |
| **الـ Endpoint الوحيد** | `POST /graphql/` |
| **المصادقة** | JWT (JSON Web Token) |
| **تنسيق البيانات** | JSON |
| **Content-Type** | `application/json` |

### بنية الطلب

```json
{
  "query": "query أو mutation هنا",
  "variables": { "key": "value" }
}
```

### الـ Headers المطلوبة

```
Content-Type: application/json
Authorization: Bearer <JWT_TOKEN>   ← (للطلبات المصادقة فقط)
```

> [!IMPORTANT]
> جميع العمليات تمر عبر endpoint واحد فقط: `POST /graphql/`. لا يوجد REST API.

---

## 🔐 المصادقة (Authentication)

### Mutations

| الـ Mutation | الوصف | يحتاج مصادقة؟ |
|-------------|-------|---------------|
| `tokenCreate` | تسجيل الدخول — إنشاء JWT Token | ❌ |
| `tokenRefresh` | تجديد الـ Token المنتهي | ❌ |
| `tokenVerify` | التحقق من صلاحية Token | ❌ |
| `tokensDeactivateAll` | تسجيل الخروج من جميع الأجهزة | ✅ |
| `requestPasswordReset` | طلب إعادة تعيين كلمة المرور (يرسل إيميل) | ❌ |
| `setPassword` | تعيين كلمة مرور جديدة برمز التحقق | ❌ |
| `passwordChange` | تغيير كلمة المرور الحالية | ✅ |
| `confirmAccount` | تأكيد الحساب عبر الإيميل | ❌ |
| `sendConfirmationEmail` | إعادة إرسال إيميل التأكيد | ❌ |

#### 📝 مثال: تسجيل الدخول

```graphql
mutation Login($email: String!, $password: String!) {
  tokenCreate(email: $email, password: $password) {
    token
    refreshToken
    csrfToken
    user {
      id
      email
      firstName
      lastName
    }
    errors {
      field
      message
      code
    }
  }
}
```

**المتغيرات:**
```json
{
  "email": "user@example.com",
  "password": "password123"
}
```

#### 📝 مثال: تجديد الـ Token

```graphql
mutation RefreshToken($refreshToken: String!) {
  tokenRefresh(refreshToken: $refreshToken) {
    token
    errors {
      field
      message
    }
  }
}
```

### المصادقة الخارجية (External Auth — OAuth/OIDC)

| الـ Mutation | الوصف |
|-------------|-------|
| `externalAuthenticationUrl` | الحصول على رابط تسجيل الدخول الخارجي |
| `externalObtainAccessTokens` | الحصول على Tokens من المزود الخارجي |
| `externalRefresh` | تجديد Token خارجي |
| `externalLogout` | تسجيل الخروج الخارجي |
| `externalVerify` | التحقق من Token خارجي |

---

## 👤 الحساب والعناوين (Account)

### Queries

| الـ Query | الوصف | يحتاج مصادقة؟ |
|-----------|-------|---------------|
| `me` | بيانات المستخدم الحالي | ✅ |
| `addressValidationRules` | قواعد التحقق من العنوان حسب الدولة | ❌ |

#### 📝 مثال: جلب بيانات المستخدم الحالي

```graphql
query Me {
  me {
    id
    email
    firstName
    lastName
    avatar {
      url
    }
    addresses {
      id
      firstName
      lastName
      streetAddress1
      streetAddress2
      city
      country {
        code
        country
      }
      phone
      isDefaultShippingAddress
      isDefaultBillingAddress
    }
    defaultShippingAddress {
      id
    }
    defaultBillingAddress {
      id
    }
    orders(first: 10) {
      edges {
        node {
          id
          number
          status
          total {
            gross {
              amount
              currency
            }
          }
        }
      }
    }
  }
}
```

### Mutations — إدارة الحساب

| الـ Mutation | الوصف |
|-------------|-------|
| `accountRegister` | إنشاء حساب جديد |
| `accountUpdate` | تحديث بيانات الحساب (الاسم، إلخ) |
| `accountDelete` | حذف الحساب نهائياً |
| `accountRequestDeletion` | طلب حذف الحساب (يرسل إيميل تأكيد) |
| `requestEmailChange` | طلب تغيير البريد الإلكتروني |
| `confirmEmailChange` | تأكيد تغيير البريد الإلكتروني |

#### 📝 مثال: تسجيل حساب جديد

```graphql
mutation Register($input: AccountRegisterInput!) {
  accountRegister(input: $input) {
    user {
      id
      email
    }
    errors {
      field
      message
      code
    }
  }
}
```

**المتغيرات:**
```json
{
  "input": {
    "email": "newuser@example.com",
    "password": "SecurePass123!",
    "firstName": "أحمد",
    "lastName": "محمد",
    "channel": "default-channel",
    "redirectUrl": "https://app.sawa.com/confirm"
  }
}
```

### Mutations — إدارة العناوين

| الـ Mutation | الوصف |
|-------------|-------|
| `accountAddressCreate` | إضافة عنوان جديد |
| `accountAddressUpdate` | تحديث عنوان موجود |
| `accountAddressDelete` | حذف عنوان |
| `accountSetDefaultAddress` | تعيين عنوان كافتراضي (شحن أو فواتير) |

#### 📝 مثال: إضافة عنوان

```graphql
mutation AddAddress($input: AddressInput!) {
  accountAddressCreate(input: $input) {
    address {
      id
      firstName
      lastName
      streetAddress1
      city
      country {
        code
      }
      phone
    }
    errors {
      field
      message
    }
  }
}
```

**المتغيرات:**
```json
{
  "input": {
    "firstName": "أحمد",
    "lastName": "محمد",
    "streetAddress1": "شارع الملك فهد",
    "city": "الرياض",
    "country": "SA",
    "phone": "+966501234567",
    "postalCode": "12345"
  }
}
```

---

## 🛍️ المنتجات والكتالوج (Products)

### Queries

| الـ Query | الوصف | المعاملات الرئيسية |
|-----------|-------|--------------------|
| `products` | قائمة المنتجات مع فلترة وترتيب | `channel`, `filter`, `where`, `search`, `sortBy`, `first`, `after` |
| `product` | منتج واحد بالـ ID أو slug | `id`, `slug`, `channel` |
| `categories` | قائمة الأقسام | `filter`, `where`, `sortBy`, `level` |
| `category` | قسم واحد بالـ ID أو slug | `id`, `slug` |
| `collections` | قائمة المجموعات | `channel`, `filter`, `where`, `sortBy` |
| `collection` | مجموعة واحدة بالـ ID أو slug | `id`, `slug`, `channel` |
| `productVariant` | متغير منتج بالـ ID أو SKU | `id`, `sku`, `channel` |
| `productVariants` | قائمة متغيرات المنتجات | `channel`, `filter`, `where`, `search`, `ids` |
| `productTypes` | أنواع المنتجات | `filter`, `sortBy` |
| `productType` | نوع منتج واحد | `id` |

#### 📝 مثال: جلب المنتجات مع الفلترة

```graphql
query Products(
  $channel: String!
  $first: Int!
  $after: String
  $search: String
  $filter: ProductFilterInput
  $sortBy: ProductOrder
) {
  products(
    channel: $channel
    first: $first
    after: $after
    search: $search
    filter: $filter
    sortBy: $sortBy
  ) {
    totalCount
    pageInfo {
      hasNextPage
      endCursor
    }
    edges {
      node {
        id
        name
        slug
        description
        thumbnail(size: 512) {
          url
          alt
        }
        media {
          url
          alt
          type
        }
        category {
          id
          name
          slug
        }
        pricing {
          onSale
          discount {
            gross {
              amount
              currency
            }
          }
          priceRange {
            start {
              gross {
                amount
                currency
              }
            }
            stop {
              gross {
                amount
                currency
              }
            }
          }
        }
        variants {
          id
          name
          sku
          pricing {
            price {
              gross {
                amount
                currency
              }
            }
          }
          quantityAvailable
        }
        isAvailable
        rating
      }
    }
  }
}
```

**المتغيرات:**
```json
{
  "channel": "default-channel",
  "first": 20,
  "search": "قميص",
  "sortBy": { "field": "PRICE", "direction": "ASC" },
  "filter": {
    "categories": ["Q2F0ZWdvcnk6MQ=="],
    "price": { "gte": 10, "lte": 100 }
  }
}
```

#### 📝 مثال: جلب منتج واحد بالتفاصيل

```graphql
query ProductDetails($slug: String!, $channel: String!) {
  product(slug: $slug, channel: $channel) {
    id
    name
    slug
    description
    seoTitle
    seoDescription
    rating
    isAvailable
    thumbnail(size: 1024) {
      url
    }
    media {
      url
      alt
      type
    }
    category {
      id
      name
      slug
      ancestors(first: 10) {
        edges {
          node {
            id
            name
            slug
          }
        }
      }
    }
    attributes {
      attribute {
        id
        name
        slug
      }
      values {
        id
        name
        value
      }
    }
    variants {
      id
      name
      sku
      quantityAvailable
      attributes {
        attribute {
          id
          name
        }
        values {
          id
          name
        }
      }
      pricing {
        price {
          gross {
            amount
            currency
          }
        }
        onSale
        discount {
          gross {
            amount
            currency
          }
        }
      }
      media {
        url
      }
    }
    pricing {
      onSale
      priceRange {
        start {
          gross { amount currency }
        }
        stop {
          gross { amount currency }
        }
      }
    }
  }
}
```

#### 📝 مثال: جلب الأقسام (Categories)

```graphql
query Categories($first: Int!, $level: Int) {
  categories(first: $first, level: $level) {
    edges {
      node {
        id
        name
        slug
        description
        backgroundImage(size: 512) {
          url
          alt
        }
        children(first: 100) {
          edges {
            node {
              id
              name
              slug
              children(first: 100) {
                edges {
                  node {
                    id
                    name
                    slug
                  }
                }
              }
            }
          }
        }
        products(channel: "default-channel", first: 4) {
          totalCount
        }
      }
    }
  }
}
```

---

## 🛒 سلة الشراء (Checkout)

### Queries

| الـ Query | الوصف |
|-----------|-------|
| `checkout` | جلب سلة شراء بالـ ID | 

#### 📝 مثال: جلب سلة الشراء

```graphql
query GetCheckout($id: ID!) {
  checkout(id: $id) {
    id
    token
    email
    totalPrice {
      gross { amount currency }
      tax { amount currency }
    }
    subtotalPrice {
      gross { amount currency }
    }
    shippingPrice {
      gross { amount currency }
    }
    discount {
      amount
      currency
    }
    voucherCode
    lines {
      id
      quantity
      totalPrice {
        gross { amount currency }
      }
      variant {
        id
        name
        sku
        product {
          id
          name
          slug
          thumbnail(size: 256) { url }
        }
        pricing {
          price {
            gross { amount currency }
          }
        }
      }
    }
    shippingAddress {
      id
      firstName
      lastName
      streetAddress1
      city
      country { code country }
      phone
    }
    billingAddress {
      id
      firstName
      lastName
    }
    shippingMethods {
      id
      name
      price {
        amount
        currency
      }
      minimumDeliveryDays
      maximumDeliveryDays
    }
    deliveryMethod {
      ... on ShippingMethod {
        id
        name
      }
    }
    availablePaymentGateways {
      id
      name
      config {
        field
        value
      }
    }
    isShippingRequired
  }
}
```

### Mutations — إدارة سلة الشراء

| الـ Mutation | الوصف |
|-------------|-------|
| `checkoutCreate` | إنشاء سلة شراء جديدة |
| `checkoutLinesAdd` | إضافة منتجات للسلة |
| `checkoutLinesUpdate` | تحديث كمية المنتجات |
| `checkoutLinesDelete` | حذف منتجات من السلة |
| `checkoutEmailUpdate` | تحديث البريد الإلكتروني |
| `checkoutShippingAddressUpdate` | تحديث عنوان الشحن |
| `checkoutBillingAddressUpdate` | تحديث عنوان الفواتير |
| `checkoutDeliveryMethodUpdate` | اختيار طريقة التوصيل |
| `checkoutCustomerAttach` | ربط السلة بحساب مستخدم |
| `checkoutCustomerDetach` | فصل السلة عن حساب المستخدم |
| `checkoutCustomerNoteUpdate` | إضافة ملاحظة للطلب |
| `checkoutAddPromoCode` | تطبيق كود خصم |
| `checkoutRemovePromoCode` | إزالة كود الخصم |
| `checkoutLanguageCodeUpdate` | تحديث لغة السلة |
| `checkoutPaymentCreate` | إنشاء دفعة للسلة |
| `checkoutComplete` | إتمام الشراء |
| `checkoutCreateFromOrder` | إنشاء سلة من طلب سابق (إعادة الطلب) |
| `orderCreateFromCheckout` | تحويل السلة إلى طلب |

#### 📝 مثال: إنشاء سلة شراء

```graphql
mutation CreateCheckout($input: CheckoutCreateInput!) {
  checkoutCreate(input: $input) {
    checkout {
      id
      token
      totalPrice {
        gross { amount currency }
      }
      lines {
        id
        quantity
        variant {
          id
          name
          product { name }
        }
      }
    }
    errors {
      field
      message
      code
      variants
    }
  }
}
```

**المتغيرات:**
```json
{
  "input": {
    "channel": "default-channel",
    "email": "customer@example.com",
    "lines": [
      {
        "variantId": "UHJvZHVjdFZhcmlhbnQ6MQ==",
        "quantity": 2
      }
    ]
  }
}
```

#### 📝 مثال: إضافة منتجات للسلة

```graphql
mutation AddToCart($id: ID!, $lines: [CheckoutLineInput!]!) {
  checkoutLinesAdd(id: $id, lines: $lines) {
    checkout {
      id
      lines {
        id
        quantity
        variant {
          id
          name
        }
        totalPrice {
          gross { amount currency }
        }
      }
      totalPrice {
        gross { amount currency }
      }
    }
    errors {
      field
      message
      code
    }
  }
}
```

#### 📝 مثال: تطبيق كود خصم

```graphql
mutation ApplyPromo($id: ID!, $promoCode: String!) {
  checkoutAddPromoCode(id: $id, promoCode: $promoCode) {
    checkout {
      id
      discount { amount currency }
      voucherCode
      totalPrice {
        gross { amount currency }
      }
    }
    errors {
      field
      message
      code
    }
  }
}
```

#### 📝 مثال: إتمام الشراء

```graphql
mutation CompleteCheckout($id: ID!) {
  checkoutComplete(id: $id) {
    order {
      id
      number
      status
      total {
        gross { amount currency }
      }
    }
    confirmationNeeded
    confirmationData
    errors {
      field
      message
      code
    }
  }
}
```

---

## 📦 الطلبات (Orders)

### Queries

| الـ Query | الوصف | يحتاج مصادقة؟ |
|-----------|-------|---------------|
| `order` | جلب طلب بالـ ID | ✅ (المالك أو MANAGE_ORDERS) |

> [!NOTE]
> قائمة الطلبات للمستخدم العادي تُجلب عبر `me { orders }` وليس عبر `orders` query المخصصة للإدارة.

#### 📝 مثال: جلب طلبات المستخدم

```graphql
query MyOrders($first: Int!, $after: String) {
  me {
    orders(first: $first, after: $after) {
      totalCount
      pageInfo {
        hasNextPage
        endCursor
      }
      edges {
        node {
          id
          number
          created
          status
          statusDisplay
          total {
            gross { amount currency }
          }
          lines {
            id
            productName
            variantName
            quantity
            unitPrice {
              gross { amount currency }
            }
            thumbnail(size: 128) {
              url
            }
          }
          shippingAddress {
            firstName
            lastName
            streetAddress1
            city
            country { code country }
            phone
          }
          fulfillments {
            status
            trackingNumber
            lines {
              quantity
              orderLine {
                productName
              }
            }
          }
        }
      }
    }
  }
}
```

#### 📝 مثال: تفاصيل طلب واحد

```graphql
query OrderDetails($id: ID!) {
  order(id: $id) {
    id
    number
    created
    status
    statusDisplay
    isPaid
    paymentStatus
    total {
      gross { amount currency }
      tax { amount currency }
    }
    subtotal {
      gross { amount currency }
    }
    shippingPrice {
      gross { amount currency }
    }
    discount {
      amount
      currency
    }
    lines {
      id
      productName
      variantName
      productSku
      quantity
      unitPrice {
        gross { amount currency }
      }
      totalPrice {
        gross { amount currency }
      }
      thumbnail(size: 256) {
        url
      }
    }
    shippingAddress {
      firstName
      lastName
      streetAddress1
      streetAddress2
      city
      country { code country }
      phone
      postalCode
    }
    billingAddress {
      firstName
      lastName
      streetAddress1
      city
      country { code }
    }
    shippingMethodName
    fulfillments {
      id
      status
      trackingNumber
      created
      lines {
        id
        quantity
        orderLine {
          productName
          variantName
        }
      }
    }
    payments {
      id
      gateway
      paymentMethodType
      chargeStatus
    }
    events {
      date
      type
      message
    }
  }
}
```

---

## 💳 الدفع (Payment)

### Mutations

| الـ Mutation | الوصف |
|-------------|-------|
| `checkoutPaymentCreate` | إنشاء دفعة مرتبطة بسلة الشراء |
| `paymentInitialize` | بدء عملية الدفع |
| `paymentGatewayInitialize` | تهيئة بوابة الدفع |
| `transactionInitialize` | بدء معاملة جديدة |
| `transactionProcess` | معالجة معاملة قائمة |
| `bankTransferReceiptUpload` | ⭐ رفع إيصال تحويل بنكي |
| `storedPaymentMethodRequestDelete` | حذف طريقة دفع محفوظة |
| `paymentGatewayInitializeTokenization` | تهيئة ترميز بوابة الدفع |
| `paymentMethodInitializeTokenization` | تهيئة ترميز طريقة الدفع |
| `paymentMethodProcessTokenization` | معالجة ترميز طريقة الدفع |

#### 📝 مثال: إنشاء دفعة

```graphql
mutation CreatePayment($id: ID!, $input: PaymentInput!) {
  checkoutPaymentCreate(id: $id, input: $input) {
    payment {
      id
      gateway
      token
      chargeStatus
    }
    checkout {
      id
      totalPrice {
        gross { amount currency }
      }
    }
    errors {
      field
      message
      code
    }
  }
}
```

**المتغيرات:**
```json
{
  "id": "Q2hlY2tvdXQ6...",
  "input": {
    "gateway": "sawa.payments.bank-transfer",
    "amount": 150.00,
    "token": "optional-token"
  }
}
```

#### 📝 مثال: رفع إيصال تحويل بنكي (خاص بـ Sawa)

```graphql
mutation UploadReceipt(
  $paymentId: ID!
  $receipt: String!
  $notes: String
) {
  bankTransferReceiptUpload(
    paymentId: $paymentId
    receipt: $receipt
    notes: $notes
  ) {
    paymentId
    receiptUrl
    errors {
      field
      message
      code
    }
  }
}
```

**المتغيرات:**
```json
{
  "paymentId": "UGF5bWVudDox",
  "receipt": "data:image/png;base64,iVBORw0KGgo...",
  "notes": "تم التحويل من بنك الراجحي"
}
```

> [!IMPORTANT]
> الـ `receipt` يقبل base64 مباشرة أو بصيغة Data URI (`data:image/...;base64,...`).
> حالات الإيصال: `PENDING` → `APPROVED` أو `REJECTED`.

#### 📝 مثال: تهيئة بوابة الدفع

```graphql
mutation InitGateway($id: ID!, $paymentGateways: [PaymentGatewayToInitialize!]) {
  paymentGatewayInitialize(
    id: $id
    paymentGateways: $paymentGateways
  ) {
    gatewayConfigs {
      id
      data
      errors {
        field
        message
        code
      }
    }
    errors {
      field
      message
      code
    }
  }
}
```

---

## 🚚 الشحن (Shipping)

### Queries (متاحة عبر الـ Checkout)

> [!NOTE]
> طرق الشحن المتاحة تُجلب تلقائياً ضمن الـ `checkout` عبر حقل `shippingMethods` بعد تحديد عنوان الشحن.

#### 📝 مثال: جلب طرق الشحن المتاحة

```graphql
query AvailableShipping($id: ID!) {
  checkout(id: $id) {
    id
    shippingMethods {
      id
      name
      price {
        amount
        currency
      }
      minimumDeliveryDays
      maximumDeliveryDays
      type
    }
    deliveryMethod {
      ... on ShippingMethod {
        id
        name
      }
    }
  }
}
```

#### 📝 مثال: اختيار طريقة التوصيل

```graphql
mutation SetDeliveryMethod($id: ID!, $deliveryMethodId: ID!) {
  checkoutDeliveryMethodUpdate(
    id: $id
    deliveryMethodId: $deliveryMethodId
  ) {
    checkout {
      id
      deliveryMethod {
        ... on ShippingMethod {
          id
          name
        }
      }
      shippingPrice {
        gross { amount currency }
      }
      totalPrice {
        gross { amount currency }
      }
    }
    errors {
      field
      message
      code
    }
  }
}
```

### Mutation خاصة: حساب خيارات التوصيل

| الـ Mutation | الوصف |
|-------------|-------|
| `deliveryOptionsCalculate` | حساب خيارات التوصيل المتاحة |

---

## 🏪 القنوات (Channels)

### Queries

| الـ Query | الوصف | يحتاج مصادقة؟ |
|-----------|-------|---------------|
| `channel` | جلب قناة بالـ ID أو slug | ❌ |

#### 📝 مثال: جلب بيانات القناة

```graphql
query GetChannel($slug: String!) {
  channel(slug: $slug) {
    id
    slug
    name
    currencyCode
    defaultCountry {
      code
      country
    }
    countries {
      code
      country
    }
  }
}
```

> [!TIP]
> يجب تمرير `channel` slug في معظم queries المنتجات والأسعار. هذا يحدد العملة والأسعار المعروضة.

---

## 🏷️ التخفيضات والكوبونات (Discounts)

### الاستخدام في التطبيق

الكوبونات تُطبّق عبر `checkoutAddPromoCode` وتُزال عبر `checkoutRemovePromoCode` (انظر قسم Checkout أعلاه).

العروض الترويجية (Promotions) تُطبّق تلقائياً على الأسعار ويمكن رؤيتها في حقل `pricing.onSale` و `pricing.discount` في المنتج.

---

## 🎁 بطاقات الهدايا (Gift Cards)

### الاستخدام في التطبيق

بطاقات الهدايا تُطبّق كـ Promo Code عبر `checkoutAddPromoCode`:

```graphql
mutation ApplyGiftCard($id: ID!, $promoCode: String!) {
  checkoutAddPromoCode(id: $id, promoCode: $promoCode) {
    checkout {
      id
      giftCards {
        id
        displayCode
        currentBalance {
          amount
          currency
        }
      }
      totalPrice {
        gross { amount currency }
      }
    }
    errors { field message code }
  }
}
```

---

## 📑 القوائم (Menus)

### Queries

| الـ Query | الوصف |
|-----------|-------|
| `menu` | جلب قائمة بالـ ID أو الاسم أو slug |
| `menus` | قائمة جميع القوائم |
| `menuItem` | عنصر قائمة بالـ ID |
| `menuItems` | قائمة عناصر القائمة |

#### 📝 مثال: جلب قائمة التنقل

```graphql
query Navigation($slug: String!, $channel: String!) {
  menu(slug: $slug, channel: $channel) {
    id
    name
    items {
      id
      name
      url
      category {
        id
        name
        slug
      }
      collection {
        id
        name
        slug
      }
      page {
        id
        title
        slug
      }
      children {
        id
        name
        url
        category { id name slug }
        collection { id name slug }
      }
    }
  }
}
```

---

## 📄 الصفحات (Pages)

### Queries

| الـ Query | الوصف |
|-----------|-------|
| `page` | صفحة بالـ ID أو slug |
| `pages` | قائمة الصفحات |

#### 📝 مثال: جلب صفحة (مثل: سياسة الخصوصية)

```graphql
query GetPage($slug: String!) {
  page(slug: $slug) {
    id
    title
    slug
    content
    seoTitle
    seoDescription
    created
    publicationDate
  }
}
```

---

## 🏬 المتجر (Shop)

### Queries

| الـ Query | الوصف |
|-----------|-------|
| `shop` | معلومات المتجر العامة |

#### 📝 مثال: جلب معلومات المتجر

```graphql
query ShopInfo {
  shop {
    name
    description
    defaultCountry {
      code
      country
    }
    countries {
      code
      country
    }
    defaultMailSenderName
    defaultMailSenderAddress
    companyAddress {
      streetAddress1
      city
      country { code }
      phone
    }
    domain {
      host
      url
    }
  }
}
```

---

## 🏷️ السمات (Attributes)

### Queries

| الـ Query | الوصف |
|-----------|-------|
| `attributes` | قائمة السمات مع فلترة |
| `attribute` | سمة واحدة بالـ ID أو slug |

#### 📝 مثال: جلب السمات للفلترة

```graphql
query FilterAttributes($channel: String!) {
  attributes(
    filter: { inCategory: "Q2F0ZWdvcnk6MQ==" }
    channel: $channel
    first: 50
  ) {
    edges {
      node {
        id
        name
        slug
        inputType
        choices(first: 100) {
          edges {
            node {
              id
              name
              slug
              value
            }
          }
        }
      }
    }
  }
}
```

---

## 🌐 الترجمات (Translations)

الترجمات متاحة على معظم الكائنات عبر حقل `translation`:

```graphql
query ProductTranslated($slug: String!, $channel: String!, $lang: LanguageCodeEnum!) {
  product(slug: $slug, channel: $channel) {
    id
    name
    translation(languageCode: $lang) {
      name
      description
      seoTitle
      seoDescription
    }
  }
}
```

---

## 🗂️ Metadata

### Mutations

| الـ Mutation | الوصف |
|-------------|-------|
| `updateMetadata` | تحديث بيانات وصفية عامة |
| `deleteMetadata` | حذف بيانات وصفية عامة |
| `updatePrivateMetadata` | تحديث بيانات وصفية خاصة (للإدارة فقط) |
| `deletePrivateMetadata` | حذف بيانات وصفية خاصة |

#### 📝 مثال: تحديث Metadata

```graphql
mutation UpdateMeta($id: ID!, $input: [MetadataInput!]!) {
  updateMetadata(id: $id, input: $input) {
    item {
      metadata {
        key
        value
      }
    }
    errors {
      field
      message
    }
  }
}
```

---

## ⚠️ التعامل مع الأخطاء

جميع الـ mutations تعيد حقل `errors` بالهيكل التالي:

```graphql
errors {
  field       # الحقل المتعلق بالخطأ (أو null للأخطاء العامة)
  message     # رسالة الخطأ المقروءة
  code        # كود الخطأ (مثل: INVALID, NOT_FOUND, REQUIRED, UNIQUE)
}
```

### أكواد الأخطاء الشائعة

| الكود | المعنى |
|-------|--------|
| `REQUIRED` | حقل مطلوب ناقص |
| `INVALID` | قيمة غير صالحة |
| `NOT_FOUND` | العنصر غير موجود |
| `UNIQUE` | القيمة موجودة مسبقاً (مثل: بريد مكرر) |
| `GRAPHQL_ERROR` | خطأ في بنية الـ Query |
| `PERMISSION_DENIED` | صلاحيات غير كافية |
| `INSUFFICIENT_STOCK` | المخزون غير كافٍ |
| `VOUCHER_NOT_APPLICABLE` | الكوبون غير قابل للتطبيق |
| `CHECKOUT_NOT_FULLY_PAID` | السلة لم تُدفع بالكامل |
| `PRODUCT_NOT_PUBLISHED` | المنتج غير منشور |

---

## 🚀 أمثلة عملية

### التدفق الكامل للشراء (Full Purchase Flow)

```mermaid
graph TD
    A[تصفح المنتجات<br>products query] --> B[عرض تفاصيل المنتج<br>product query]
    B --> C[إنشاء سلة شراء<br>checkoutCreate]
    C --> D[إضافة منتجات<br>checkoutLinesAdd]
    D --> E[تحديث الكمية<br>checkoutLinesUpdate]
    E --> F{كود خصم؟}
    F -- نعم --> G[تطبيق كود<br>checkoutAddPromoCode]
    F -- لا --> H[تحديث عنوان الشحن<br>checkoutShippingAddressUpdate]
    G --> H
    H --> I[اختيار طريقة الشحن<br>checkoutDeliveryMethodUpdate]
    I --> J[تحديث عنوان الفواتير<br>checkoutBillingAddressUpdate]
    J --> K[إنشاء الدفعة<br>checkoutPaymentCreate]
    K --> L{تحويل بنكي؟}
    L -- نعم --> M[رفع الإيصال<br>bankTransferReceiptUpload]
    L -- لا --> N[إتمام الشراء<br>checkoutComplete]
    M --> N
    N --> O[عرض تأكيد الطلب<br>order query]
```

### ملخص الـ Pagination

جميع القوائم تستخدم Cursor-based pagination:

```graphql
# الصفحة الأولى
query { products(first: 20, channel: "default") { 
  pageInfo { hasNextPage endCursor }
  edges { node { id name } } 
}}

# الصفحة التالية
query { products(first: 20, after: "cursor_value", channel: "default") {
  pageInfo { hasNextPage endCursor }
  edges { node { id name } }
}}
```

| المعامل | الوصف |
|---------|-------|
| `first` | عدد العناصر من البداية |
| `after` | الـ cursor لجلب ما بعده |
| `last` | عدد العناصر من النهاية |
| `before` | الـ cursor لجلب ما قبله |

---

## 📊 ملخص جميع الـ Endpoints

### Queries (عمليات القراءة)

| الوحدة | الـ Endpoints | أهم الـ Queries للتطبيق |
|--------|--------------|-------------------------|
| **Account** | `me`, `addressValidationRules` | ✅ `me` |
| **Products** | `products`, `product`, `categories`, `category`, `collections`, `collection`, `productVariant`, `productVariants`, `productTypes`, `productType` | ✅ `products`, `product`, `categories`, `collections` |
| **Checkout** | `checkout` | ✅ `checkout` |
| **Orders** | `order` (+ `me.orders`) | ✅ `order`, `me.orders` |
| **Payment** | `payment`, `payments`, `transaction`, `transactions` | للإدارة فقط |
| **Channel** | `channel`, `channels` | ✅ `channel` |
| **Menu** | `menu`, `menus`, `menuItem`, `menuItems` | ✅ `menu` |
| **Page** | `page`, `pages`, `pageType`, `pageTypes` | ✅ `page`, `pages` |
| **Shop** | `shop` | ✅ `shop` |
| **Attribute** | `attributes`, `attribute` | ✅ `attributes` |
| **Translation** | `translations`, `translation` | للإدارة |

### Mutations (عمليات الكتابة)

| الوحدة | عدد الـ Mutations | أهم الـ Mutations للتطبيق |
|--------|-------------------|---------------------------|
| **Auth** | 14 | `tokenCreate`, `tokenRefresh`, `accountRegister`, `requestPasswordReset` |
| **Account** | 10 | `accountUpdate`, `accountAddressCreate/Update/Delete`, `accountSetDefaultAddress` |
| **Checkout** | 19 | `checkoutCreate`, `checkoutLinesAdd/Update/Delete`, `checkoutComplete` |
| **Payment** | 18 | `checkoutPaymentCreate`, `bankTransferReceiptUpload`, `transactionInitialize` |
| **Discount** | 2 (للمستخدم) | `checkoutAddPromoCode`, `checkoutRemovePromoCode` |
| **Metadata** | 4 | `updateMetadata`, `deleteMetadata` |
| **File** | 1 | `fileUpload` |

---

> [!TIP]
> **للبدء السريع:** ابدأ بتنفيذ: `tokenCreate` → `me` → `products` → `checkoutCreate` → `checkoutComplete`.
> هذا التدفق الأساسي يغطي 80% من وظائف التطبيق.

---

*آخر تحديث: مارس 2026*
*مبني على تحليل sawa-backend (Saleor-based GraphQL API)*
