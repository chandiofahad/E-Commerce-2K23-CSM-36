# Sprint 2: Catalog Data Foundation

**Project:** StreetKart — Budget Streetwear E-Commerce Platform
**Course:** E-Commerce, University of Sindh, Jamshoro
**Stack (from Sprint 1):** Django + Django REST Framework, PostgreSQL, vanilla HTML/CSS/JS frontend (not touched in this sprint)

---

## 1. Sprint goal and scope boundary

**Goal:** an administrator can store categories, products, variants and SKUs in PostgreSQL without losing the identity, relationship, price or stock meaning of any record. Sprint 3 and the later cart and checkout will read from these tables.

**Built in Sprint 2**

- Category tree with unique slugs, deactivation and cycle prevention
- Product create/edit with status (draft / published / archived) and one category
- Variants (valid option combinations only) and SKUs (unique code, price, stock, active flag)
- Token-authenticated admin API for all of the above, plus the Django admin site for quick inventory edits
- Database constraints, migration, seed command, 73 automated tests

**Not built (Sprint 3 or later):** specification editing, asset upload, public catalog search, publication workflow, cart, checkout, payment, shipping.
Two things exist only as schema so the ERD is complete: the `assets` table and the `products.specifications` JSON column. There is no upload or editing for them yet.

---

## 2. Link to Sprint 1 decisions

Source: `docs/SPRINT_1.md`

| Sprint 1 decision | Sprint 2 status |
|---|---|
| Django backend | Reused. Models, migrations and the admin site are Django. DRF was added for the JSON API. |
| PostgreSQL, enforced foreign keys | Reused. Settings default to PostgreSQL. |
| Vanilla HTML/CSS/JS frontend | Unchanged. No frontend work this sprint. |
| MVP feature "Admin: Inventory Control" | This sprint is the backend foundation for it. |
| ERD: `CATEGORIES (id, name, slug)` | **Extended** with `parent_id`, `is_active`, timestamps (category tree). |
| ERD: `PRODUCTS (price, size, color, stock_quantity)` | **Changed.** Price, size, colour and stock cannot live on the product once a product has several sizes and colours. They moved to `VARIANTS` and `SKUS`. |
| ERD: `CART_ITEMS.product_id`, `ORDER_ITEMS.product_id` | **Changed (planned).** These will point to `sku_id` so a cart line or order line is one exact sellable item. |
| `ORDER_ITEMS.unit_price` snapshot | Kept. It is now copied from `SKUS.price` at order time. |
| Users, Cart, Orders | Not implemented here. They stay as planned tables in the ERD below. |

---

## 3. Updated ERD and data dictionary

Tables marked *(planned)* are the Sprint 1 tables that connect to this catalog later. They are not created in Sprint 2.

```mermaid
erDiagram
    CATEGORIES ||--o{ CATEGORIES : "parent of"
    CATEGORIES ||--o{ PRODUCTS : contains
    PRODUCTS ||--o{ VARIANTS : has
    PRODUCTS ||--|{ SKUS : sold_as
    VARIANTS |o--o{ SKUS : materializes
    PRODUCTS ||--o{ ASSETS : displays
    VARIANTS |o--o{ ASSETS : "optional image for"
    SKUS ||--o{ CART_ITEMS : selected_as
    SKUS ||--o{ ORDER_ITEMS : sold_in
    USERS ||--|| CARTS : owns
    CARTS ||--o{ CART_ITEMS : contains
    USERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains

    CATEGORIES {
        bigint id PK
        bigint parent_id FK "nullable, self reference"
        varchar name
        varchar slug "UNIQUE"
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }
    PRODUCTS {
        bigint id PK
        bigint category_id FK
        varchar name
        varchar slug "UNIQUE"
        text description
        varchar status "draft | published | archived"
        jsonb specifications "validated flat JSON"
        timestamptz created_at
        timestamptz updated_at
    }
    VARIANTS {
        bigint id PK
        bigint product_id FK
        jsonb option_values "e.g. color, size"
        varchar combo_key "UNIQUE with product_id"
        timestamptz created_at
        timestamptz updated_at
    }
    SKUS {
        bigint id PK
        bigint product_id FK
        bigint variant_id FK "nullable"
        varchar code "UNIQUE"
        numeric price "10,2 and greater than 0"
        integer stock_quantity "0 or more"
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }
    ASSETS {
        bigint id PK
        bigint product_id FK
        bigint variant_id FK "nullable"
        varchar storage_key
        varchar role
        varchar alt_text
        smallint sort_order
    }
    USERS {
        int id PK
    }
    CARTS {
        int id PK
        int user_id FK
    }
    CART_ITEMS {
        int id PK
        int cart_id FK
        bigint sku_id FK "was product_id in Sprint 1"
        int quantity
    }
    ORDERS {
        int id PK
        int user_id FK
        decimal total_amount
        string status
    }
    ORDER_ITEMS {
        int id PK
        int order_id FK
        bigint sku_id FK "was product_id in Sprint 1"
        int quantity
        decimal unit_price "price snapshot"
    }
```

### Cardinality and delete / update policy

Surrogate `id` values never change, so ON UPDATE is not needed (no foreign key ever has to follow a changed key).

| Relationship | Cardinality | On delete | Why |
|---|---|---|---|
| Category → Category (parent) | 1 : 0..N | PROTECT | A category with children cannot be removed by accident. We deactivate instead. |
| Category → Product | 1 : 0..N | PROTECT | Products must not lose their category. |
| Product → Variant | 1 : 0..N | CASCADE | A variant has no meaning without its product. |
| Product → SKU | 1 : 1..N when published | PROTECT | SKUs will be referenced by carts and orders. |
| Variant → SKU | 0..1 : 0..N | PROTECT | A variant with SKUs cannot be deleted. |
| Product → Asset | 1 : 0..N | CASCADE | Images belong to the product. |
| Variant → Asset | 0..1 : 0..N | SET NULL | Image stays with the product if the variant goes. |
| SKU → Cart_Item / Order_Item *(planned)* | 1 : 0..N | PROTECT | History must never point to a missing SKU. |

### Data dictionary (implemented tables)

**categories**

| Column | Type | Rule |
|---|---|---|
| id | bigint PK | |
| parent_id | bigint FK, null | CHECK `parent_id <> id`; cycle check in `Category.clean()` |
| name | varchar(100) | required |
| slug | varchar(120) | UNIQUE, lowercase-hyphen format |
| is_active | boolean | default true |
| created_at, updated_at | timestamptz | automatic |

**products**

| Column | Type | Rule |
|---|---|---|
| id | bigint PK | |
| category_id | bigint FK | required, PROTECT |
| name | varchar(200) | required |
| slug | varchar(220) | UNIQUE |
| description | text | optional |
| status | varchar(10) | CHECK in (`draft`, `published`, `archived`), default `draft` |
| specifications | jsonb | validation rule below |
| created_at, updated_at | timestamptz | automatic |

*Specification validation rule:* must be a flat JSON object, max 20 keys, keys are non-empty strings up to 50 characters, values are strings (up to 200 chars), numbers or booleans. We chose JSONB on Product (not EAV tables) because specs are only displayed and filtered by a few known keys, and one JSON column keeps the schema small. Implemented in `catalog/validators.py`.

**variants**

| Column | Type | Rule |
|---|---|---|
| id | bigint PK | |
| product_id | bigint FK | CASCADE |
| option_values | jsonb | non-empty object of text to text, e.g. `{"color": "Black", "size": "M"}` |
| combo_key | varchar(255) | lowercase, sorted copy of the options; UNIQUE together with `product_id` |

All variants of one product must use the same option names (a hoodie cannot have one variant with `color/size` and another with only `fit`).

**skus**

| Column | Type | Rule |
|---|---|---|
| id | bigint PK | |
| product_id | bigint FK | PROTECT |
| variant_id | bigint FK, null | PROTECT. Null for simple products with no variants. Must belong to the same product. |
| code | varchar(64) | UNIQUE, stored in capitals (`HOOD-BLK-M`) |
| price | numeric(10,2) | CHECK `price > 0`. Never float. |
| stock_quantity | integer | CHECK `stock_quantity >= 0` |
| is_active | boolean | default true |

**assets** (schema only): `id, product_id, variant_id, storage_key, role, alt_text, sort_order`.

---

## 4. Administration route table

All routes are under `/api/v1/admin/`, need the header `Authorization: Token <token>`, and are for staff users only.

| Method | Route | Purpose | Success |
|---|---|---|---|
| POST | `/categories` | Create a category | 201 |
| GET | `/categories` | Category tree (nested `children`) | 200 |
| PATCH | `/categories/:id` | Edit; `is_active: false` also deactivates all children | 200 |
| DELETE | `/categories/:id` | Same as deactivate (no hard delete) | 204 |
| POST | `/products` | Create a **draft** product | 201 |
| GET | `/products` | Paged list; filters `?status=` and `?category=` | 200 |
| GET | `/products/:id` | Product with its variants and SKUs | 200 |
| PATCH | `/products/:id` | Edit content or status | 200 |
| DELETE | `/products/:id` | Archive (no hard delete) | 200 |
| POST | `/products/:id/variants` | Add a valid option combination | 201 |
| GET | `/products/:id/variants` | List variants of a product | 200 |
| PATCH / DELETE | `/variants/:id` | Edit / delete (409 if it still has SKUs) | 200 / 204 |
| POST | `/products/:id/skus` | Add a SKU (optional `variant`) | 201 |
| GET | `/products/:id/skus` | List SKUs of a product | 200 |
| GET | `/skus` | List SKUs; filters `?product=` and `?is_active=` | 200 |
| PATCH | `/skus/:id` | Update price, stock or `is_active` | 200 |
| DELETE | `/skus/:id` | Deactivate the SKU | 200 |

### Request fields

| Endpoint | Fields |
|---|---|
| Category | `name` (required), `slug` (required, unique), `parent` (id or null), `is_active` |
| Product | `name`, `slug`, `category` (all required), `description`, `status` (only `draft` on create) |
| Variant | `option_values` (required object) |
| SKU | `code`, `price` (required), `variant`, `stock_quantity` (default 0), `is_active` |

Money is returned as a string (`"3499.00"`) so no precision is lost in JSON.

### Error format and status codes

Every error uses the same shape:

```json
{"error": {"code": "validation_error", "message": "Validation failed.", "details": {"code": ["A SKU with this code already exists."]}}}
```

| Status | `code` | When |
|---|---|---|
| 400 | `validation_error` | Missing field, bad format, duplicate slug / SKU code, negative stock, price ≤ 0, cycle, publishing without a SKU |
| 401 | `not_authenticated` | No token or wrong token |
| 403 | `permission_denied` | Valid token but the user is not staff |
| 404 | `not_found` | Unknown id |
| 409 | `protected_reference` / `integrity_error` | Delete blocked by a foreign key, or the database constraint caught a duplicate that two requests created at the same time |

Duplicates are normally caught by validation first (400, clear message). The 409 handler exists so a race between two admins returns JSON instead of a server traceback.

---

## 5. Data integrity and authorization decisions

| Rule | Where it is enforced |
|---|---|
| Unique category / product slug | `UNIQUE` constraint + serializer message |
| Unique SKU code | `UNIQUE` constraint; code is trimmed and upper-cased before the check, so `hood-1` and `HOOD-1` are the same |
| Unique variant combination per product | `UNIQUE (product_id, combo_key)`; `Black/M` and `black/m` collide |
| Price greater than zero, exact decimals | `numeric(10,2)` + `CHECK price > 0` |
| Stock never negative | `CHECK stock_quantity >= 0` + serializer `min_value=0` + model check |
| Category cannot be its own parent | `CHECK parent_id <> id` |
| Category cannot be its own ancestor | `Category.clean()` walks up the parent chain (a CHECK cannot do this) |
| Valid status values | `CHECK status IN (...)` |
| Foreign keys | Delete policies in section 3 |

**Authorization:** Token authentication (`rest_framework.authtoken`) and the `IsAdminUser` permission (`is_staff`) are set as the project-wide defaults in `settings.py`. Every catalog view inherits them, so a new endpoint cannot be added by mistake without protection. A missing or wrong token gives 401. A valid token for a non-staff user gives 403. Tokens are never stored in the repository.

---

## 6. Business rules and edge cases

**1. Can a draft product have no SKU? Can a published product have no sellable SKU?**
A draft can have zero SKUs (seed: *Cargo Joggers*). A published product cannot. Publishing needs at least one **active** SKU and an active category. The last active SKU of a published product cannot be deactivated; the admin must move the product to draft or archived first. "Sellable" here means active; stock 0 is still sellable-later, it is just out of stock.

**2. One category or many?**
One canonical category. It keeps the tree simple, gives one breadcrumb per product and avoids duplicate listings. Browsing in several places can be done later with tags or filters.

**3. What happens when a parent category is deactivated?**
All its descendants are deactivated in the same transaction. A child cannot be active under an inactive parent. Reactivating a parent does **not** reactivate children automatically (an admin may have turned some off on purpose). Products keep their own status; the public catalog in Sprint 3 must hide products whose category chain is inactive.

**4. How is an out-of-stock SKU shown?**
It stays in the data with `stock_quantity: 0` and `available: false`. It is not deleted or hidden, so the storefront can show "Out of stock" for that size. Example: `HOOD-BLK-XL` in the seed data.

**5. Can two SKUs share a price? A price override?**
Yes, they can share a price (the Black M and Black L hoodies are both 3499.00). There is no product-level price, so there is nothing to override; each SKU owns its price. The XL costs 3699.00 as a normal SKU price.

**6. What prevents negative stock and duplicate SKU codes?**
Three layers: the API (`min_value=0`, unique validator), the model (`clean()` runs on every `save()`), and the database (`CHECK` and `UNIQUE`). Tests hit each layer, including `QuerySet.update()` which skips model code and is stopped only by the database.

**7. What happens to a product referenced by a future cart or order after it is deactivated?**
Nothing is deleted. `DELETE` on a product archives it and `DELETE` on a SKU deactivates it. Foreign keys from cart and order lines to SKUs will be PROTECT. Order lines store a `unit_price` snapshot, so old orders stay correct. Carts can detect an inactive SKU and ask the shopper to remove it.

**Variant and combination rule (CAT04):** only combinations that are really sold exist. In the seed data the hoodie is sold in Black (M, L, XL) and Grey (M, L). **Grey / XL is not produced**, so no variant and no SKU row exists for it.

---

## 7. Seed data and demonstration

```bash
python manage.py migrate
python manage.py seed_catalog            # safe to run again
python manage.py seed_catalog --reset    # clean rebuild
```

Result: 7 categories (3 roots, 4 children), 4 products, 7 variants, 8 SKUs.

| Product | Status | Notes |
|---|---|---|
| Oversized Street Hoodie | published | 5 variants / SKUs. `HOOD-BLK-XL` out of stock. **Grey / XL intentionally missing.** |
| Neon City Graphic Tee | published | 2 variants, both 1299.00 |
| Street Beanie | published | simple product: no variants, one SKU attached directly |
| Cargo Joggers | draft | no SKU yet |

### Admin API demonstration

Request / response evidence from a real run (token redacted, timestamps trimmed). Commands were `curl` calls with `-H "Authorization: Token <TOKEN>"`.

**0. No token → 401**
```json
{"error": {"code": "not_authenticated", "message": "Authentication credentials were not provided.", "details": {}}}
```

**1. Create category** `POST /categories` `{"name":"Clothing","slug":"clothing"}` → 201, then child `{"name":"Hoodies","slug":"hoodies","parent":1}` → 201
```json
{"id": 2, "parent": 1, "name": "Hoodies", "slug": "hoodies", "is_active": true}
```

**2. Create product** `POST /products` → 201
```json
{"id": 1, "category": 2, "name": "Oversized Street Hoodie", "slug": "oversized-street-hoodie", "status": "draft", "sku_count": 0}
```

**3. Publish with no SKU** `PATCH /products/1 {"status":"published"}` → 400
```json
{"error": {"code": "validation_error", "message": "Validation failed.", "details": {"status": ["A published product needs at least one active SKU."]}}}
```

**4. Create variant** `POST /products/1/variants {"option_values":{"color":"Black","size":"M"}}` → 201
```json
{"id": 1, "product": 1, "option_values": {"color": "Black", "size": "M"}, "label": "Black / M"}
```

**5. Create SKU** `POST /products/1/skus {"variant":1,"code":"HOOD-BLK-M","price":"3499.00","stock_quantity":25}` → 201
```json
{"id": 1, "product": 1, "variant": 1, "code": "HOOD-BLK-M", "price": "3499.00", "stock_quantity": 25, "is_active": true, "available": true}
```

**6. Duplicate SKU code (`hood-blk-m`)** → 400
```json
{"error": {"code": "validation_error", "message": "Validation failed.", "details": {"code": ["A SKU with this code already exists."]}}}
```

**7. Negative stock** `PATCH /skus/1 {"stock_quantity":-4}` → 400
```json
{"error": {"code": "validation_error", "message": "Validation failed.", "details": {"stock_quantity": ["Ensure this value is greater than or equal to 0."]}}}
```

**8. Publish again** `PATCH /products/1 {"status":"published"}` → 200, `"status": "published", "sku_count": 1`

**9. Category cycle** `PATCH /categories/1 {"parent":2}` → 400
```json
{"error": {"code": "validation_error", "message": "Validation failed.", "details": {"parent": ["A category cannot be its own parent or the parent of one of its ancestors."]}}}
```

**10. Retrieve** `GET /categories` → 200 (nested tree), `GET /products/1` → 200
```json
{"id": 1, "name": "Oversized Street Hoodie", "status": "published",
 "variants": [{"id": 1, "option_values": {"color": "Black", "size": "M"}, "label": "Black / M"}],
 "skus": [{"id": 1, "variant": 1, "code": "HOOD-BLK-M", "price": "3499.00", "stock_quantity": 25, "available": true}]}
```

---

## 8. Test strategy, command and result

Tests live in `catalog/tests/` and cover success paths and rejection paths.

| File | What it proves |
|---|---|
| `test_models.py` | Slug / code uniqueness, cycle prevention, deactivation cascade, publish rules, price and stock constraints (including database-only checks), missing combinations, PROTECT deletes |
| `test_admin_api.py` | Create / edit / list through the API, duplicate and invalid input returns clear 400s, 404 and 409 responses |
| `test_authorization.py` | Every admin endpoint returns 401 without a token and 403 for a non-staff user; rejected writes change nothing |
| `test_seed.py` | Seed meets the sprint minimums, the unavailable combination has no rows, running it twice gives the same counts |

```bash
python manage.py test
```

```
Found 73 test(s).
Ran 73 tests in 6.7s

OK
```

> Re-run this on the team's PostgreSQL database before the review and replace the output above with your own run if the time or count differs.

---

## 9. Known limitations and Sprint 3 backlog

**Limitations**

- Variants have no PATCH rules beyond option editing; renaming an option set for a product with many variants is manual.
- Stock is set as an absolute number. When orders arrive, stock reduction must use an atomic `F()` update inside the checkout transaction to avoid overselling.
- Category deactivation does not yet hide products by itself. The public API must filter on the category chain.
- Tokens are issued with `drf_create_token`; there is no login endpoint yet.
- Currency is a single store currency (no multi-currency).

**Sprint 3 backlog**

1. Specification editing and filtering on `products.specifications`
2. Asset upload and the `assets` admin routes
3. Public catalog read endpoints (published, in-stock, active-category only) with search and filters
4. Publication rules and workflow
5. Catalog-to-cart readiness: `cart_items.sku_id` and `order_items.sku_id` with the PROTECT policy above
