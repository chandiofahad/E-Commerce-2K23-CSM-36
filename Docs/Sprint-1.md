# Sprint 1: System Architecture & Scope Definition

## Project: StreetKart — Budget Streetwear E-Commerce Platform

---

## Section 1: Target Audience & Market Focus

**Primary Persona**
The platform is built for college-age shoppers, roughly 18 to 24 years old, who follow current streetwear trends but are working with a limited budget. Most of these users are students or early-career individuals who shop primarily from their phones and compare prices across multiple sites before buying.

**Core Pain Point**
Fast-fashion retailers push high volume at low prices but often sacrifice fit consistency and material quality, while smaller independent streetwear brands offer better quality but at prices this age group usually cannot justify. There is no simple platform positioned in between that focuses specifically on affordable streetwear with a curated, trend-focused catalog rather than a massive generic inventory.

**Domain Scope**
Apparel — specifically casual and streetwear clothing (hoodies, graphic tees, joggers, sneakers, and accessories). The platform will not handle formal wear, footwear outside of sneakers, or unrelated categories such as electronics or home goods.

---

## Section 2: MVP Feature Scope

The following five workflows define the Minimum Viable Product. This scope is intentionally limited to what is achievable within a single academic semester.

| Category | Feature Name | Description | Priority |
|---|---|---|---|
| Authentication | User Registration & Login | Account creation and login using hashed passwords, with session-based or JWT authentication. | High (MVP) |
| Catalog | Product Browse & Search | Browsing interface with filtering by category, size, and price range. | High (MVP) |
| Cart | Cart Management | Persistent cart tied to the user account, supporting item addition, quantity updates, and removal. | High (MVP) |
| Checkout | Order Processing | Mock payment flow that converts a cart into an order record with a calculated total. | High (MVP) |
| Admin | Inventory Control | Admin-only CRUD operations for managing products, categories, and stock levels. | Medium |

---

## Section 3: Tech Stack Selection & Justification

**Frontend Framework: HTML, CSS, JavaScript (Vanilla)**
Justification: Since the MVP scope is limited to five core workflows, a full frontend framework would add unnecessary build tooling overhead for a semester-length project. Vanilla HTML/CSS/JS keeps the frontend lightweight, easy for all team members to understand regardless of prior framework experience, and sufficient for the catalog, cart, and checkout pages this platform requires.

**Backend Infrastructure: Django (Python)**
Justification: Django was chosen over alternatives like FastAPI or Node/Express because it ships with a built-in admin panel, which directly covers the Inventory Control feature without needing to build a custom admin interface from scratch. Its ORM also maps cleanly onto the relational schema this project needs, which reduces the gap between the ERD design and the actual model implementation. FastAPI is faster for pure API workloads, but Django's batteries-included approach fits a small team working under a semester deadline better.

**Database Management System: PostgreSQL**
Justification: The data in this application is inherently relational — users place orders, orders contain multiple products, and products belong to categories. These relationships require enforced foreign key constraints and normalized tables, which a relational database handles more reliably than a document-based store like MongoDB. PostgreSQL also integrates natively with Django's ORM.

**Caching & Asynchronous Processing (Optional): Redis**
Justification: Redis can be used to cache active cart sessions so cart lookups don't hit the database on every request. This is optional for the MVP and would only be added if time permits after the core five features are complete.

---

## Section 4: Entity-Relationship Diagram (ERD)

The schema below covers six entity groups: Users, Products, Categories, Orders, Order_Items, and Cart/Cart_Items.

```mermaid
erDiagram
    USERS ||--o{ ORDERS : places
    USERS ||--|| CART : owns
    CART ||--o{ CART_ITEMS : contains
    PRODUCTS ||--o{ CART_ITEMS : added_to
    CATEGORIES ||--o{ PRODUCTS : categorizes
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : ordered_in

    USERS {
        int id PK
        string full_name
        string email
        string password_hash
        timestamp created_at
    }

    CATEGORIES {
        int id PK
        string name
        string slug
    }

    PRODUCTS {
        int id PK
        int category_id FK
        string name
        string description
        decimal price
        string size
        string color
        int stock_quantity
        timestamp created_at
    }

    CART {
        int id PK
        int user_id FK
        timestamp created_at
    }

    CART_ITEMS {
        int id PK
        int cart_id FK
        int product_id FK
        int quantity
    }

    ORDERS {
        int id PK
        int user_id FK
        decimal total_amount
        string status
        timestamp created_at
    }

    ORDER_ITEMS {
        int id PK
        int order_id FK
        int product_id FK
        int quantity
        decimal unit_price
    }
```

**Key Constraints and Cardinality**

- USERS to ORDERS: 1:N — one user can place multiple orders.
- USERS to CART: 1:1 — each user has a single active cart.
- CART to CART_ITEMS: 1:N — one cart holds multiple cart items.
- PRODUCTS to CART_ITEMS: 1:N — one product can appear in many different carts.
- CATEGORIES to PRODUCTS: 1:N — one category groups multiple products.
- ORDERS to ORDER_ITEMS: 1:N — one order can contain multiple line items.
- PRODUCTS to ORDER_ITEMS: 1:N — one product can appear across many order line items.

`ORDER_ITEMS` and `CART_ITEMS` both act as associative entities resolving the many-to-many relationship between products and orders/carts respectively, each carrying its own `quantity` and, in the case of `ORDER_ITEMS`, a locked-in `unit_price` so historical order totals remain accurate even if a product's price changes later.
