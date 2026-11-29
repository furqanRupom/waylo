## Waylo

**Backend Repository:** `waylo-api` | **Stack:** FastAPI + PostgreSQL + SQLAlchemy 2.x + Pydantic v2 + Alembic | **Market:** Bangladesh-focused multi-vendor retail marketplace

---

## Confirmed Decisions & Working Assumptions

| Item              | Decision                                                                                                                           | Source                           |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------- | -------------------------------- |
| Product           | Retail marketplace (pivoted from the transportation concept)                                                                       | Confirmed                        |
| Name              | Waylo                                                                                                                              | Confirmed                        |
| Business model    | Multi-vendor marketplace: sellers list products and fulfil orders; Waylo operates the platform                                     | Confirmed                        |
| Initial market    | Bangladesh                                                                                                                         | Confirmed                        |
| Payment           | Cash on Delivery (COD) only at launch; payment layer abstracted so online gateways (bKash, SSLCommerz, Stripe) can be added later  | Confirmed                        |
| Stack             | Python 3.13+, FastAPI, SQLAlchemy 2.0, Pydantic v2, PostgreSQL, Alembic, uv, pytest + HTTPX, Docker, GitHub Actions, FastAPI Cloud | Confirmed                        |
| Excluded from V1  | Redis, Celery, Kubernetes, microservices, PostGIS                                                                                  | Confirmed                        |
| Product images    | External image URLs or an inexpensive external image-storage service; no files stored on the app server                            | Confirmed                        |
| Currency          | Single currency (BDT); every money column paired with a `currency` column for future multi-currency                                | Assumption — confirm or override |
| Localization      | English API/messages at launch; Bangla later (no hardcoded user-facing strings in business logic)                                  | Assumption — confirm or override |
| Notifications     | In-app notifications stored in PostgreSQL at V1; email/SMS added later behind an interface                                         | Assumption — confirm or override |
| Seller onboarding | Seller applies, Admin approves before the seller can publish listings                                                              | Assumption — confirm or override |
| Multi-seller cart | One cart may contain items from several sellers; checkout splits it into one order per seller                                      | Assumption — confirm or override |
| Commission        | Platform commission is modelled in the schema (per-category rate) but not settled or paid out at V1                                | Assumption — confirm or override |
| Delivery          | Seller-managed delivery; Waylo tracks status only, no courier integration at V1                                                    | Assumption — confirm or override |

> These assumptions are load-bearing for schema and API design. Flag any that are wrong early — they are cheapest to change now.

---

# 1. Requirement Discovery Meeting (RDM)

## 1.1 Business Goals

- Launch a Bangladesh-focused multi-vendor marketplace where customers can discover products, ask sellers questions, buy with COD, and review what they bought.
- Build **trust** as the differentiator: verified-purchase reviews, a transparent seller reliability score, and a controlled order lifecycle.
- Keep the backend clean and market-agnostic enough to support other markets, currencies, and payment methods later without a schema rewrite.
- Minimize manual admin work: sellers self-manage listings and orders; Admin handles approval, moderation, and disputes.
- Serve as a portfolio-grade demonstration of relational design, transactions, concurrency control, RBAC, search, testing, and deployment.

## 1.2 Target Users

| Segment                    | Description                                                                                            |
| -------------------------- | ------------------------------------------------------------------------------------------------------ |
| Customers                  | Individuals buying everyday retail goods (electronics, fashion, home, grocery-style items)             |
| Small and mid-size sellers | Local businesses and individuals selling through the platform instead of building their own storefront |
| Platform operators         | Admin staff who approve sellers, moderate content, and monitor health                                  |

## 1.3 User Roles

| Role         | Description                                                                                                               |
| ------------ | ------------------------------------------------------------------------------------------------------------------------- |
| **Customer** | Registers, browses, searches, carts, orders, reviews, asks questions                                                      |
| **Seller**   | Manages store profile, products, variants, stock, orders, answers questions, responds to reviews. Requires Admin approval |
| **Admin**    | Approves sellers, manages categories, moderates Q&A and reviews, views reports, manages users                             |
| **System**   | Scheduled jobs (e.g. auto-cancel unconfirmed orders, recompute seller scores)                                             |

A user has one account. A seller is a customer account that additionally owns a `sellers` profile, so a seller can also shop.

## 1.4 Functional Requirements

- Registration, login (email + password), JWT access tokens with rotating refresh tokens, logout, password change, password reset.
- Customer profile and multiple saved delivery addresses.
- Seller registration, profile, Admin approval/rejection/suspension.
- Hierarchical product categories (parent/child).
- Product listings with description, images, variants (size, color, etc.), price, and per-variant stock.
- Full-text search with filters (category, price range, seller, rating, in-stock) and sorting; keyset or offset pagination.
- Inventory tracking with reservation at checkout and restoration on cancellation.
- Shopping cart: add, update quantity, remove, clear; price/stock re-validated at checkout.
- Checkout: choose address, place order(s) with COD; one order per seller.
- Order lifecycle with enforced state transitions and a status history trail.
- Verified-purchase reviews (one per product per order item), seller replies.
- Product Q&A: customers ask, sellers answer, customers mark answers helpful, Admin moderates.
- Seller reliability score derived from completion rate, cancellation rate, and response time.
- In-app notifications for order and Q&A events.
- Admin: manage users, sellers, categories, products, orders; moderation queue; platform reports.

## 1.5 Non-Functional Requirements

| Category       | Requirement                                                                                                                                                                 |
| -------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Availability   | 99% uptime target for the API at launch                                                                                                                                     |
| Performance    | P95 < 300ms for read endpoints, < 800ms for checkout; list endpoints always paginated                                                                                       |
| Scalability    | Stateless API, horizontally scalable; no in-process state; read replicas possible by design                                                                                 |
| Security       | Argon2/bcrypt hashing, JWT + hashed refresh tokens, RBAC, input validation via Pydantic, OWASP Top 10 mitigations, rate limiting on auth endpoints (in-app or at the proxy) |
| Data integrity | No overselling: stock decrements are atomic and guarded by a DB `CHECK (stock_quantity >= 0)` constraint                                                                    |
| Auditability   | Order status transitions and privileged admin actions are logged                                                                                                            |
| Observability  | Structured JSON logging, `/health` and `/ready` endpoints                                                                                                                   |
| Testability    | Automated tests against a real PostgreSQL instance; target 80%+ coverage on services                                                                                        |
| Portability    | Fully reproducible via Docker Compose; configuration via environment variables only                                                                                         |

## 1.6 Future Features (Out of Scope for V1, Design Must Not Block These)

- Online payments (bKash, Nagad, SSLCommerz, cards) and seller payouts.
- Courier integration and delivery tracking.
- Wishlist, coupons, flash sales, loyalty.
- Returns/refund workflow beyond the basic `returned` state.
- Seller storefront customization and seller analytics dashboard.
- Email/SMS/push notifications; Bangla localization.
- Image upload pipeline (S3-compatible storage with signed URLs).
- Redis caching, background workers, and a search engine (Meilisearch/Elasticsearch) once scale demands.
- Multi-currency and multi-country support.

## 1.7 Business Rules

- Only `approved` sellers can publish products; a `suspended` seller's listings are hidden and cannot receive new orders.
- A product has one or more variants; stock, SKU, and price override live on the variant. A product with no real options has a single default variant.
- Stock is reserved (decremented) atomically when an order is placed and restored if the order is cancelled, rejected, or auto-expired.
- A checkout creates **one order per seller**; each seller confirms or rejects only their own order.
- Order price is a **snapshot**: `order_items` store the unit price, product title, and variant label at purchase time and never change if the listing changes.
- Order transitions allowed: `pending → confirmed → processing → shipped → delivered`; `pending → rejected` (seller) ; `pending/confirmed/processing → cancelled` (customer before shipment, or seller/Admin); `delivered → returned` (Admin/seller, within a return window).
- A seller must confirm or reject a `pending` order within a configurable window (default 48h) or it auto-cancels and stock is restored.
- A review requires a `delivered` order containing the product; one review per `order_item`; rating 1–5; sellers may post one reply per review.
- Customers may mark an answer as helpful once per answer; sellers cannot mark their own answers helpful.
- Seller reliability score is recomputed from a rolling 90-day window and requires a minimum number of orders before it is displayed (e.g. 5), otherwise it shows as `new seller`.
- Cash on Delivery: payment status becomes `collected` when the order is marked `delivered`; the platform records it but does not process money.
- Cart items are re-validated at checkout; changes in price or availability block checkout with a clear error listing affected items.
- A customer cannot review, ask questions on, or purchase their own seller's products.

## 1.8 Constraints

- Single country, single currency, single language at launch.
- Build with the specified stack only: no Redis, Celery, or other infra beyond PostgreSQL in V1. Scheduled work (auto-cancel, score recompute) runs through a simple in-process scheduler or a protected cron-triggered endpoint/CLI command.
- Hosting and cost must stay minimal (FastAPI Cloud + a managed or free-tier PostgreSQL).

## 1.9 Assumptions

- Sellers are trusted enough after manual approval; no automated KYC at V1.
- Product images are provided as URLs; the backend validates URL format and count, not image content.
- Web is the primary client; the API is client-agnostic (REST + JSON, OpenAPI documented).
- Delivery fees are a flat per-order value set per seller (default 0) at V1.

## 1.10 Risks

| Risk                                             | Mitigation                                                                                                                                                                                    |
| ------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Overselling under concurrent checkouts           | Atomic `UPDATE ... SET stock = stock - :qty WHERE id = :id AND stock >= :qty` inside the checkout transaction, plus a `CHECK (stock_quantity >= 0)` constraint; concurrency test in the suite |
| Partial checkout failure across multiple sellers | Whole checkout runs in a single DB transaction; all orders succeed or none do                                                                                                                 |
| Fake or incentivized reviews                     | Verified-purchase gating, one review per order item, Admin moderation and removal                                                                                                             |
| Seller abandons orders                           | Auto-cancel window, cancellation-rate penalty in reliability score, Admin suspension                                                                                                          |
| Full-text search quality or speed degrades       | `tsvector` generated column + GIN index; abstract search behind a repository so an external engine can replace it                                                                             |
| Refresh token theft                              | Rotating refresh tokens stored hashed; reuse detection revokes the whole token family                                                                                                         |
| Scope creep                                      | Three-phase roadmap; Phase 3 features are explicitly deferrable                                                                                                                               |
| COD fraud / fake orders                          | Phone verification flag (later), per-customer cancellation tracking, Admin ability to restrict accounts                                                                                       |

---

# 2. Application Feature Requirement Specification (AFRS)

## Authentication

| Feature                 | Purpose            | Description                                                                     | Priority | Dependencies           |
| ----------------------- | ------------------ | ------------------------------------------------------------------------------- | -------- | ---------------------- |
| Register                | Onboard users      | Email + password creates a customer account                                     | P0       | —                      |
| Login                   | Authenticate       | Email + password returns access JWT and refresh token                           | P0       | —                      |
| Refresh token           | Keep session alive | Rotates refresh token; detects reuse of a revoked token                         | P0       | `refresh_tokens` table |
| Logout                  | End session        | Revokes the refresh token (or its whole family)                                 | P0       | `refresh_tokens` table |
| Change password         | Account security   | Requires current password; revokes all refresh tokens                           | P0       | Auth                   |
| Forgot / reset password | Account recovery   | Time-limited single-use reset token (delivery mocked/logged at V1, email later) | P1       | Notification interface |
| RBAC dependency         | Access control     | Role and ownership checks enforced via FastAPI dependencies                     | P0       | Auth                   |

## User & Profile

| Feature              | Purpose                | Description                                                                                                      | Priority | Dependencies |
| -------------------- | ---------------------- | ---------------------------------------------------------------------------------------------------------------- | -------- | ------------ |
| Profile management   | Maintain customer data | Name, phone, avatar URL                                                                                          | P0       | Auth         |
| Address book         | Faster checkout        | Multiple addresses, one default; Bangladesh fields (division, district, upazila/area, address line, postal code) | P0       | Auth         |
| Account deactivation | Admin control          | Admin can deactivate/reactivate users                                                                            | P1       | Admin        |

## Seller Management

| Feature                  | Purpose                | Description                                                                 | Priority | Dependencies |
| ------------------------ | ---------------------- | --------------------------------------------------------------------------- | -------- | ------------ |
| Seller application       | Become a seller        | Authenticated user submits store name, description, contact, pickup address | P0       | Auth         |
| Admin approval           | Quality control        | Admin approves, rejects (with reason), or suspends                          | P0       | Admin        |
| Seller profile           | Public storefront info | Store name, slug, description, logo URL, reliability indicators             | P0       | Seller       |
| Seller reliability score | Trust signal           | Computed from completion rate, cancellation rate, response time             | P1       | Orders, Q&A  |

## Catalog

| Feature         | Purpose           | Description                                                                                                                        | Priority | Dependencies    |
| --------------- | ----------------- | ---------------------------------------------------------------------------------------------------------------------------------- | -------- | --------------- |
| Category tree   | Organize products | Admin CRUD on hierarchical categories with slug and optional commission rate                                                       | P0       | Admin           |
| Product CRUD    | Seller listings   | Seller creates/updates/archives own products; draft → active → archived                                                            | P0       | Seller approval |
| Variants        | Options and stock | Each variant has SKU, option values (JSON), price, stock                                                                           | P0       | Product         |
| Product images  | Presentation      | Ordered list of image URLs per product                                                                                             | P0       | Product         |
| Product detail  | Inform buying     | Product, variants, seller summary, rating summary, recent reviews, Q&A                                                             | P0       | Reviews, Q&A    |
| Search & filter | Discovery         | Full-text query; filter by category (incl. descendants), price, seller, rating, in-stock; sort by relevance, price, newest, rating | P0       | PostgreSQL FTS  |

## Inventory

| Feature             | Purpose               | Description                                                                                | Priority | Dependencies |
| ------------------- | --------------------- | ------------------------------------------------------------------------------------------ | -------- | ------------ |
| Stock management    | Accurate availability | Seller sets stock per variant; all changes recorded                                        | P0       | Variants     |
| Atomic reservation  | Prevent overselling   | Decrement stock at order placement within the checkout transaction                         | P0       | Orders       |
| Stock movements log | Traceability          | Ledger of every stock change with reason (`sale`, `restock`, `cancellation`, `adjustment`) | P1       | Inventory    |
| Low-stock flag      | Seller awareness      | Seller-defined threshold; surfaced in seller dashboard                                     | P2       | Inventory    |

## Cart & Checkout

| Feature             | Purpose          | Description                                                                                              | Priority | Dependencies |
| ------------------- | ---------------- | -------------------------------------------------------------------------------------------------------- | -------- | ------------ |
| Cart                | Collect items    | One active cart per customer; add/update/remove/clear                                                    | P0       | Catalog      |
| Cart validation     | Accuracy         | Flags price changes, inactive products, insufficient stock                                               | P0       | Inventory    |
| Checkout            | Place orders     | Select address, validate cart, create checkout group and one order per seller, reserve stock, clear cart | P0       | Cart, Orders |
| Idempotent checkout | Avoid duplicates | Client sends `Idempotency-Key`; repeated request returns the same result                                 | P1       | Checkout     |

## Orders

| Feature                 | Purpose               | Description                                                                                   | Priority | Dependencies |
| ----------------------- | --------------------- | --------------------------------------------------------------------------------------------- | -------- | ------------ |
| Order history           | Customer visibility   | List and detail of own orders with status timeline                                            | P0       | Checkout     |
| Seller order management | Fulfilment            | Seller lists own orders, confirms/rejects, moves to processing/shipped/delivered              | P0       | Orders       |
| State machine           | Lifecycle integrity   | Allowed transitions enforced in one service; every transition writes history                  | P0       | —            |
| Cancellation            | Reverse orders        | Customer cancels before shipment; stock restored; counted in seller/customer metrics          | P0       | Inventory    |
| Auto-expiry             | Seller accountability | Pending orders unconfirmed past the window are auto-cancelled                                 | P1       | Scheduler    |
| COD collection          | Payment record        | `payment_status` moves `pending → collected` on delivery, or `not_collected` on return/cancel | P0       | Orders       |

## Reviews

| Feature           | Purpose          | Description                                                                       | Priority | Dependencies |
| ----------------- | ---------------- | --------------------------------------------------------------------------------- | -------- | ------------ |
| Verified review   | Trusted feedback | Rating + comment tied to a delivered order item                                   | P0       | Orders       |
| Seller reply      | Accountability   | One reply per review from the product's seller                                    | P1       | Reviews      |
| Rating aggregates | Fast display     | Denormalized `rating_avg` and `rating_count` on products, updated transactionally | P1       | Reviews      |
| Review moderation | Quality          | Admin can hide a review                                                           | P1       | Admin        |

## Q&A

| Feature         | Purpose              | Description                                  | Priority | Dependencies |
| --------------- | -------------------- | -------------------------------------------- | -------- | ------------ |
| Ask question    | Pre-purchase clarity | Customer asks about a product                | P1       | Catalog      |
| Answer question | Seller support       | Seller answers; first-response time recorded | P1       | Q&A          |
| Helpful votes   | Surface best answers | One vote per customer per answer             | P2       | Q&A          |
| Moderation      | Safety               | Admin hides inappropriate questions/answers  | P1       | Admin        |

## Notifications

| Feature              | Purpose             | Description                                                             | Priority | Dependencies  |
| -------------------- | ------------------- | ----------------------------------------------------------------------- | -------- | ------------- |
| In-app notifications | Keep users informed | Created on order status changes, new question, new answer, review reply | P1       | Orders, Q&A   |
| Read/unread          | User control        | Mark one/all as read; unread count endpoint                             | P1       | Notifications |
| Delivery abstraction | Future channels     | `NotificationService` interface so email/SMS can be plugged in          | P2       | —             |

## Admin

| Feature                | Purpose          | Description                                              | Priority | Dependencies |
| ---------------------- | ---------------- | -------------------------------------------------------- | -------- | ------------ |
| User management        | Control accounts | List, search, deactivate, change role                    | P0       | Auth         |
| Seller approvals queue | Onboarding       | Pending applications with approve/reject                 | P0       | Sellers      |
| Category management    | Taxonomy         | CRUD on category tree                                    | P0       | Catalog      |
| Product moderation     | Safety           | Hide/unpublish any product                               | P1       | Catalog      |
| Order oversight        | Dispute handling | Search any order; force-cancel; mark returned            | P1       | Orders       |
| Moderation queue       | Content safety   | Flagged Q&A and reviews                                  | P1       | Q&A, Reviews |
| Reports                | Visibility       | GMV, orders by status, top sellers/categories, new users | P2       | Orders       |

## Platform

| Feature             | Purpose          | Description                                                    | Priority | Dependencies |
| ------------------- | ---------------- | -------------------------------------------------------------- | -------- | ------------ |
| Health/readiness    | Ops              | `/health` (liveness), `/ready` (DB connectivity)               | P0       | —            |
| Audit log           | Accountability   | Records privileged actions with actor, entity, and metadata    | P1       | Admin        |
| Error contract      | Consistent API   | Uniform error body: `code`, `message`, `details`, `request_id` | P0       | —            |
| Pagination contract | Consistent lists | `limit`/`offset` (or cursor) with `total` where affordable     | P0       | —            |

---

# 3. Data Flow Diagram (DFD)

## 3.1 External Actors

- **Customer** — browses, searches, carts, orders, reviews, asks questions
- **Seller** — manages store, products, stock, orders, answers questions
- **Admin** — approvals, moderation, configuration, reports
- **Image host (external)** — serves product images referenced by URL
- **Notification providers (future, external)** — email/SMS/push behind the `NotificationService` interface
- **Payment gateway (future, external)** — bKash/SSLCommerz/Stripe behind the `PaymentService` interface

## 3.2 Processes

| #   | Process           | Description                                                  |
| --- | ----------------- | ------------------------------------------------------------ |
| P1  | Auth & Identity   | Registration, login, token rotation, RBAC                    |
| P2  | Seller Management | Applications, approval, profile, reliability score           |
| P3  | Catalog & Search  | Categories, products, variants, full-text search and filters |
| P4  | Inventory         | Stock levels, atomic reservation, stock movement ledger      |
| P5  | Cart & Checkout   | Cart, validation, checkout transaction, order splitting      |
| P6  | Order Management  | State machine, status history, cancellation, auto-expiry     |
| P7  | Reviews & Q&A     | Verified reviews, seller replies, questions, answers, votes  |
| P8  | Notifications     | In-app notification creation and read state                  |
| P9  | Admin & Reporting | Moderation, user/seller control, audit log, reports          |
| P10 | Scheduler         | Auto-cancel stale orders, recompute seller scores            |

## 3.3 Data Stores

| #   | Store                        | Contents                                                                                                                                            |
| --- | ---------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| D1  | PostgreSQL (single database) | users, sellers, categories, products, variants, inventory ledger, carts, checkouts, orders, reviews, Q&A, notifications, audit logs, refresh tokens |
| D2  | External image host          | Product, logo, and avatar images (only URLs stored in D1)                                                                                           |

No Redis in V1. Refresh-token revocation, rate counters (if needed), and idempotency keys all live in PostgreSQL.

## 3.4 System Boundary

Everything inside the **Waylo API** boundary (FastAPI app + PostgreSQL + the in-process/cron scheduler) is trusted. Clients (web, future mobile), image hosts, and any future payment/notification providers sit outside and communicate over authenticated HTTPS only.

## 3.5 Data Flow (textual)

```
Customer / Seller / Admin --HTTPS + JWT--> Waylo API (FastAPI)

Waylo API --P1 Auth-----------> PostgreSQL (users, refresh_tokens)
Waylo API --P3 Catalog/Search-> PostgreSQL (products, variants, FTS index)
Waylo API --P4/P5 Checkout----> PostgreSQL (single transaction: stock, orders, items, history)
Waylo API --P6 Orders---------> PostgreSQL (orders, order_status_history)
Waylo API --P7 Reviews/Q&A----> PostgreSQL (reviews, questions, answers)
Waylo API --P8 Notifications--> PostgreSQL (notifications)
Scheduler --P10---------------> PostgreSQL (auto-cancel, score recompute)
Waylo API --image URLs only---> External image host (never proxied)
```

**Key interactions explained:**

1. All actors authenticate through P1 and receive a short-lived access JWT plus a rotating refresh token stored only as a hash. Reuse of an already-rotated token revokes the whole token family.
2. Search (P3) runs against a generated `tsvector` column with a GIN index; category filters include all descendant categories via a recursive CTE.
3. Checkout (P5) is a single database transaction: lock and validate cart variants, atomically decrement stock, create a `checkout` group and one `order` per seller with snapshotted `order_items`, write status history and stock movements, create notifications, clear the cart. Any failure rolls back everything.
4. Order transitions (P6) all pass through one `OrderStateMachine` service, which validates the actor's role and ownership, writes `order_status_history`, adjusts stock on cancellation/rejection, and emits notifications.
5. Reviews (P7) are only creatable when the referenced `order_item` belongs to the caller and its order is `delivered`; the product's rating aggregates are updated in the same transaction.
6. The scheduler (P10) runs as a CLI command or protected endpoint triggered by cron, so no worker infrastructure is needed at V1.

---

# 4. User Journey Technical Flow (UJTF)

## 4.1 Customer — Discovery to Delivered Order

1. Register or log in → JWT + refresh token issued.
2. Search or browse categories → `GET /products?q=&category=&min_price=&max_price=&sort=` returns paginated results with rating and seller indicators.
3. Open product detail → variants, images, seller reliability badge, reviews, Q&A.
4. (Optional) Ask a seller a question → notification created for the seller.
5. Add variant to cart → `POST /cart/items`; cart responds with validated lines and totals.
6. Review cart → price/stock changes are flagged.
7. Select a delivery address → `POST /checkout` with `Idempotency-Key`.
8. System creates one order per seller (`pending`), reserves stock, clears cart, notifies each seller.
9. Seller confirms → customer notified. Seller processes and ships → customer notified at each step.
10. Delivery → order `delivered`, COD marked `collected`, review invitation notification sent.
11. Customer submits a review for each purchased product → rating aggregates update; seller notified and may reply.

**Alternate paths:** customer cancels while `pending`/`confirmed`/`processing` → stock restored; seller rejects → stock restored and customer notified; seller does not respond within the window → auto-cancel.

## 4.2 Seller — Onboarding to Fulfilment

1. Log in as a customer, submit seller application → `pending` seller profile.
2. Admin approves → seller notified, listing permissions enabled.
3. Create category-linked product (draft) → add variants with SKU, price, stock → add image URLs.
4. Publish product (`active`) → appears in search.
5. Receive new-order notification → confirm or reject within the window.
6. Move order through `processing` → `shipped` → `delivered`.
7. Answer customer questions → response time recorded.
8. Reply to reviews.
9. Monitor own reliability indicators (completion rate, cancellation rate, response time).

## 4.3 Admin — Oversight

1. Log in → review pending seller applications → approve/reject with reason.
2. Manage the category tree.
3. Review moderation queue → hide inappropriate questions, answers, or reviews.
4. Suspend sellers or deactivate users; suspended sellers' listings disappear from search.
5. Search any order → force-cancel or mark returned; every action written to `audit_logs`.
6. View platform reports (GMV, orders by status, top sellers and categories).

## 4.4 Order State Machine

| From         | To           | Allowed actor                          | Side effects                                                 |
| ------------ | ------------ | -------------------------------------- | ------------------------------------------------------------ |
| `pending`    | `confirmed`  | Seller (owner)                         | Notify customer                                              |
| `pending`    | `rejected`   | Seller (owner)                         | Restore stock, notify customer                               |
| `pending`    | `cancelled`  | Customer, Admin, System (timeout)      | Restore stock, notify seller                                 |
| `confirmed`  | `processing` | Seller                                 | Notify customer                                              |
| `confirmed`  | `cancelled`  | Customer, Seller, Admin                | Restore stock, notify                                        |
| `processing` | `shipped`    | Seller                                 | Notify customer                                              |
| `processing` | `cancelled`  | Seller, Admin                          | Restore stock, notify                                        |
| `shipped`    | `delivered`  | Seller, Admin                          | COD marked `collected`, enable reviews, notify               |
| `delivered`  | `returned`   | Admin (or seller within return window) | Restore stock optionally, COD marked `not_collected`, notify |

Any transition not listed is rejected with `409 INVALID_ORDER_TRANSITION`.

---

# 5. Database Schema Planning (DSP)

> Conventions: every table has `id` (UUID PK, generated by the app as UUIDv7 or by `gen_random_uuid()`), `created_at`, and `updated_at` (timestamptz). Soft delete (`deleted_at`) is used only on `users`, `sellers`, `products`, and `product_variants`. Money is `numeric(12,2)` with a paired `currency char(3)` default `'BDT'`. Enums are PostgreSQL native enums or `varchar` + `CHECK`; choose one and keep it consistent.

## 5.1 `users`

| Column                                  | Type                  | Null | Unique | Notes                                                        |
| --------------------------------------- | --------------------- | ---- | ------ | ------------------------------------------------------------ |
| id                                      | UUID PK               | No   | Yes    |                                                              |
| email                                   | varchar(255)          | No   | Yes    | Stored lowercase; unique index on `lower(email)`             |
| phone                                   | varchar(20)           | Yes  | Yes    | Bangladesh format validated in Pydantic                      |
| password\_hash                          | varchar(255)          | No   | No     | argon2/bcrypt                                                |
| full\_name                              | varchar(150)          | No   | No     |                                                              |
| avatar\_url                             | varchar(500)          | Yes  | No     |                                                              |
| role                                    | enum(customer, admin) | No   | No     | Seller capability comes from the `sellers` row, not the role |
| is\_active                              | boolean               | No   | No     | default true                                                 |
| created\_at / updated\_at / deleted\_at | timestamptz           |      |        |                                                              |

**Indexes:** unique `lower(email)`, `role`.

## 5.2 `refresh_tokens`

| Column           | Type                                 | Null | Notes                                            |
| ---------------- | ------------------------------------ | ---- | ------------------------------------------------ |
| id               | UUID PK                              | No   |                                                  |
| user\_id         | UUID FK → users.id ON DELETE CASCADE | No   | Indexed                                          |
| family\_id       | UUID                                 | No   | Groups rotated tokens; revoked together on reuse |
| token\_hash      | varchar(255)                         | No   | Unique                                           |
| expires\_at      | timestamptz                          | No   |                                                  |
| revoked\_at      | timestamptz                          | Yes  |                                                  |
| replaced\_by\_id | UUID FK → refresh\_tokens.id         | Yes  | Rotation chain                                   |
| created\_at      | timestamptz                          | No   |                                                  |

## 5.3 `addresses`

| Column                                  | Type               | Null | Notes                                      |
| --------------------------------------- | ------------------ | ---- | ------------------------------------------ |
| id                                      | UUID PK            | No   |                                            |
| user\_id                                | UUID FK → users.id | No   | Indexed                                    |
| recipient\_name                         | varchar(150)       | No   |                                            |
| phone                                   | varchar(20)        | No   |                                            |
| division                                | varchar(50)        | No   | e.g. Chattogram                            |
| district                                | varchar(50)        | No   |                                            |
| upazila\_area                           | varchar(100)       | No   |                                            |
| address\_line                           | text               | No   |                                            |
| postal\_code                            | varchar(10)        | Yes  |                                            |
| is\_default                             | boolean            | No   | Partial unique index: one default per user |
| created\_at / updated\_at / deleted\_at | timestamptz        |      |                                            |

## 5.4 `sellers`

| Column                                  | Type                                         | Null | Unique | Notes                             |
| --------------------------------------- | -------------------------------------------- | ---- | ------ | --------------------------------- |
| id                                      | UUID PK                                      | No   | Yes    |                                   |
| user\_id                                | UUID FK → users.id                           | No   | Yes    | One seller profile per user       |
| store\_name                             | varchar(150)                                 | No   | Yes    |                                   |
| slug                                    | varchar(160)                                 | No   | Yes    |                                   |
| description                             | text                                         | Yes  | No     |                                   |
| logo\_url                               | varchar(500)                                 | Yes  | No     |                                   |
| contact\_phone                          | varchar(20)                                  | No   | No     |                                   |
| pickup\_address                         | text                                         | No   | No     |                                   |
| status                                  | enum(pending, approved, rejected, suspended) | No   | No     | Indexed                           |
| status\_reason                          | text                                         | Yes  | No     | Admin note on reject/suspend      |
| approved\_at                            | timestamptz                                  | Yes  | No     |                                   |
| delivery\_fee                           | numeric(12,2)                                | No   | No     | default 0                         |
| reliability\_score                      | numeric(5,2)                                 | Yes  | No     | Null until minimum orders reached |
| completion\_rate                        | numeric(5,2)                                 | Yes  | No     | Cached                            |
| cancellation\_rate                      | numeric(5,2)                                 | Yes  | No     | Cached                            |
| avg\_response\_minutes                  | integer                                      | Yes  | No     | Cached                            |
| score\_updated\_at                      | timestamptz                                  | Yes  | No     |                                   |
| created\_at / updated\_at / deleted\_at | timestamptz                                  |      |        |                                   |

## 5.5 `categories`

| Column                    | Type                    | Null | Notes                    |
| ------------------------- | ----------------------- | ---- | ------------------------ |
| id                        | UUID PK                 | No   |                          |
| parent\_id                | UUID FK → categories.id | Yes  | Null = root; indexed     |
| name                      | varchar(100)            | No   |                          |
| slug                      | varchar(120)            | No   | Unique                   |
| commission\_rate          | numeric(5,2)            | Yes  | Modelled now, used later |
| sort\_order               | smallint                | No   | default 0                |
| is\_active                | boolean                 | No   | default true             |
| created\_at / updated\_at | timestamptz             |      |                          |

**Rule:** the app (or a trigger) prevents cycles in the hierarchy.

## 5.6 `products`

| Column                                  | Type                                  | Null | Notes                                               |
| --------------------------------------- | ------------------------------------- | ---- | --------------------------------------------------- |
| id                                      | UUID PK                               | No   |                                                     |
| seller\_id                              | UUID FK → sellers.id                  | No   | Indexed                                             |
| category\_id                            | UUID FK → categories.id               | No   | Indexed                                             |
| title                                   | varchar(200)                          | No   |                                                     |
| slug                                    | varchar(220)                          | No   | Unique                                              |
| description                             | text                                  | No   |                                                     |
| brand                                   | varchar(100)                          | Yes  |                                                     |
| status                                  | enum(draft, active, archived, hidden) | No   | `hidden` = Admin moderation; indexed                |
| base\_price                             | numeric(12,2)                         | No   | Display price; variants may override                |
| currency                                | char(3)                               | No   | default 'BDT'                                       |
| rating\_avg                             | numeric(3,2)                          | No   | default 0                                           |
| rating\_count                           | integer                               | No   | default 0                                           |
| search\_vector                          | tsvector                              | No   | Generated from title, brand, description; GIN index |
| created\_at / updated\_at / deleted\_at | timestamptz                           |      |                                                     |

**Indexes:** `(status, category_id)`, `(seller_id, status)`, GIN on `search_vector`, `base_price`, `created_at DESC`.

## 5.7 `product_variants`

| Column                                  | Type                                    | Null | Notes                                    |
| --------------------------------------- | --------------------------------------- | ---- | ---------------------------------------- |
| id                                      | UUID PK                                 | No   |                                          |
| product\_id                             | UUID FK → products.id ON DELETE CASCADE | No   | Indexed                                  |
| sku                                     | varchar(64)                             | No   | Unique per product (`(product_id, sku)`) |
| option\_values                          | jsonb                                   | No   | e.g. `{"size":"L","color":"Black"}`      |
| price                                   | numeric(12,2)                           | No   | CHECK `price >= 0`                       |
| stock\_quantity                         | integer                                 | No   | CHECK `stock_quantity >= 0`              |
| low\_stock\_threshold                   | integer                                 | No   | default 5                                |
| is\_active                              | boolean                                 | No   | default true                             |
| created\_at / updated\_at / deleted\_at | timestamptz                             |      |                                          |

## 5.8 `product_images`

| Column      | Type                                    | Null | Notes         |
| ----------- | --------------------------------------- | ---- | ------------- |
| id          | UUID PK                                 | No   |               |
| product\_id | UUID FK → products.id ON DELETE CASCADE | No   | Indexed       |
| image\_url  | varchar(500)                            | No   | Validated URL |
| alt\_text   | varchar(200)                            | Yes  |               |
| sort\_order | smallint                                | No   | default 0     |
| created\_at | timestamptz                             | No   |               |

## 5.9 `stock_movements`

| Column      | Type                                                  | Null | Notes              |
| ----------- | ----------------------------------------------------- | ---- | ------------------ |
| id          | UUID PK                                               | No   |                    |
| variant\_id | UUID FK → product\_variants.id                        | No   | Indexed            |
| delta       | integer                                               | No   | Negative for sales |
| reason      | enum(sale, cancellation, restock, adjustment, return) | No   |                    |
| order\_id   | UUID FK → orders.id                                   | Yes  |                    |
| actor\_id   | UUID FK → users.id                                    | Yes  | Null if system     |
| created\_at | timestamptz                                           | No   |                    |

## 5.10 `carts` and `cart_items`

**`carts`:** `id`, `user_id` (FK, **unique**: one active cart per user), `created_at`, `updated_at`.

| Column (`cart_items`)     | Type                                 | Null | Notes                             |
| ------------------------- | ------------------------------------ | ---- | --------------------------------- |
| id                        | UUID PK                              | No   |                                   |
| cart\_id                  | UUID FK → carts.id ON DELETE CASCADE | No   | Indexed                           |
| variant\_id               | UUID FK → product\_variants.id       | No   | Unique `(cart_id, variant_id)`    |
| quantity                  | integer                              | No   | CHECK `quantity > 0`              |
| unit\_price\_at\_add      | numeric(12,2)                        | No   | Used only to detect price changes |
| created\_at / updated\_at | timestamptz                          |      |                                   |

## 5.11 `checkouts`

**Purpose:** Groups the per-seller orders created by one checkout and provides idempotency.

| Column            | Type               | Null | Notes                                   |
| ----------------- | ------------------ | ---- | --------------------------------------- |
| id                | UUID PK            | No   |                                         |
| customer\_id      | UUID FK → users.id | No   | Indexed                                 |
| idempotency\_key  | varchar(100)       | No   | Unique `(customer_id, idempotency_key)` |
| shipping\_address | jsonb              | No   | Snapshot of the chosen address          |
| subtotal          | numeric(12,2)      | No   |                                         |
| delivery\_total   | numeric(12,2)      | No   |                                         |
| grand\_total      | numeric(12,2)      | No   |                                         |
| currency          | char(3)            | No   |                                         |
| created\_at       | timestamptz        | No   |                                         |

## 5.12 `orders`

**Purpose:** One order per seller per checkout.

| Column                    | Type                                                                                    | Null | Notes                                             |
| ------------------------- | --------------------------------------------------------------------------------------- | ---- | ------------------------------------------------- |
| id                        | UUID PK                                                                                 | No   |                                                   |
| order\_number             | varchar(20)                                                                             | No   | Unique, human-friendly (e.g. `WL-20260412-00017`) |
| checkout\_id              | UUID FK → checkouts.id                                                                  | No   | Indexed                                           |
| customer\_id              | UUID FK → users.id                                                                      | No   | Indexed                                           |
| seller\_id                | UUID FK → sellers.id                                                                    | No   | Indexed                                           |
| status                    | enum(pending, confirmed, processing, shipped, delivered, cancelled, rejected, returned) | No   | Indexed                                           |
| payment\_method           | enum(cod)                                                                               | No   | default cod; extensible                           |
| payment\_status           | enum(pending, collected, not\_collected, refunded)                                      | No   | default pending                                   |
| subtotal                  | numeric(12,2)                                                                           | No   |                                                   |
| delivery\_fee             | numeric(12,2)                                                                           | No   |                                                   |
| total                     | numeric(12,2)                                                                           | No   |                                                   |
| currency                  | char(3)                                                                                 | No   |                                                   |
| shipping\_address         | jsonb                                                                                   | No   | Snapshot                                          |
| confirm\_deadline         | timestamptz                                                                             | No   | Auto-cancel threshold                             |
| cancelled\_by             | UUID FK → users.id                                                                      | Yes  |                                                   |
| cancel\_reason            | text                                                                                    | Yes  |                                                   |
| delivered\_at             | timestamptz                                                                             | Yes  |                                                   |
| created\_at / updated\_at | timestamptz                                                                             |      |                                                   |

**Indexes:** `(seller_id, status, created_at DESC)`, `(customer_id, created_at DESC)`, `(status, confirm_deadline)` for the auto-expiry job.

## 5.13 `order_items`

| Column         | Type                                  | Null | Notes                      |
| -------------- | ------------------------------------- | ---- | -------------------------- |
| id             | UUID PK                               | No   |                            |
| order\_id      | UUID FK → orders.id ON DELETE CASCADE | No   | Indexed                    |
| product\_id    | UUID FK → products.id                 | No   | Indexed                    |
| variant\_id    | UUID FK → product\_variants.id        | No   |                            |
| product\_title | varchar(200)                          | No   | Snapshot                   |
| variant\_label | varchar(200)                          | Yes  | Snapshot, e.g. `Black / L` |
| sku            | varchar(64)                           | No   | Snapshot                   |
| unit\_price    | numeric(12,2)                         | No   | Snapshot                   |
| quantity       | integer                               | No   | CHECK `quantity > 0`       |
| line\_total    | numeric(12,2)                         | No   |                            |

## 5.14 `order_status_history`

| Column       | Type                                  | Null | Notes             |
| ------------ | ------------------------------------- | ---- | ----------------- |
| id           | UUID PK                               | No   |                   |
| order\_id    | UUID FK → orders.id ON DELETE CASCADE | No   | Indexed           |
| from\_status | varchar(20)                           | Yes  | Null for creation |
| to\_status   | varchar(20)                           | No   |                   |
| changed\_by  | UUID FK → users.id                    | Yes  | Null if system    |
| reason       | text                                  | Yes  |                   |
| created\_at  | timestamptz                           | No   |                   |

## 5.15 `reviews`

| Column                    | Type                      | Null | Notes                                     |
| ------------------------- | ------------------------- | ---- | ----------------------------------------- |
| id                        | UUID PK                   | No   |                                           |
| order\_item\_id           | UUID FK → order\_items.id | No   | **Unique**: one review per purchased item |
| product\_id               | UUID FK → products.id     | No   | Indexed                                   |
| customer\_id              | UUID FK → users.id        | No   | Indexed                                   |
| rating                    | smallint                  | No   | CHECK `rating BETWEEN 1 AND 5`            |
| title                     | varchar(150)              | Yes  |                                           |
| comment                   | text                      | Yes  |                                           |
| is\_hidden                | boolean                   | No   | default false (moderation)                |
| seller\_reply             | text                      | Yes  |                                           |
| seller\_replied\_at       | timestamptz               | Yes  |                                           |
| created\_at / updated\_at | timestamptz               |      |                                           |

## 5.16 `questions`, `answers`, `answer_votes`

**`questions`**

| Column                    | Type                  | Null | Notes                                  |
| ------------------------- | --------------------- | ---- | -------------------------------------- |
| id                        | UUID PK               | No   |                                        |
| product\_id               | UUID FK → products.id | No   | Indexed                                |
| seller\_id                | UUID FK → sellers.id  | No   | Denormalized for seller inbox; indexed |
| customer\_id              | UUID FK → users.id    | No   |                                        |
| body                      | text                  | No   |                                        |
| is\_hidden                | boolean               | No   | default false                          |
| first\_answered\_at       | timestamptz           | Yes  | Drives response-time metric            |
| created\_at / updated\_at | timestamptz           |      |                                        |

**`answers`**

| Column                    | Type                                     | Null | Notes                      |
| ------------------------- | ---------------------------------------- | ---- | -------------------------- |
| id                        | UUID PK                                  | No   |                            |
| question\_id              | UUID FK → questions.id ON DELETE CASCADE | No   | Indexed                    |
| author\_id                | UUID FK → users.id                       | No   | Normally the seller's user |
| body                      | text                                     | No   |                            |
| helpful\_count            | integer                                  | No   | default 0                  |
| is\_hidden                | boolean                                  | No   | default false              |
| created\_at / updated\_at | timestamptz                              |      |                            |

**`answer_votes`:** `id`, `answer_id` FK, `user_id` FK, `created_at`; unique `(answer_id, user_id)`.

## 5.17 `notifications`

| Column      | Type               | Null | Notes                                       |
| ----------- | ------------------ | ---- | ------------------------------------------- |
| id          | UUID PK            | No   |                                             |
| user\_id    | UUID FK → users.id | No   | Indexed                                     |
| type        | varchar(50)        | No   | e.g. `order.confirmed`, `question.answered` |
| title       | varchar(150)       | No   |                                             |
| body        | text               | Yes  |                                             |
| data        | jsonb              | Yes  | Entity ids for deep links                   |
| read\_at    | timestamptz        | Yes  | Null = unread; partial index on unread      |
| created\_at | timestamptz        | No   |                                             |

## 5.18 `audit_logs`

| Column       | Type               | Null | Notes                                   |
| ------------ | ------------------ | ---- | --------------------------------------- |
| id           | UUID PK            | No   |                                         |
| actor\_id    | UUID FK → users.id | No   | Indexed                                 |
| action       | varchar(100)       | No   | e.g. `seller.approved`, `review.hidden` |
| entity\_type | varchar(50)        | No   |                                         |
| entity\_id   | UUID               | No   |                                         |
| metadata     | jsonb              | Yes  |                                         |
| created\_at  | timestamptz        | No   | Indexed                                 |

## 5.19 Entity Relationship Summary

- `users` 1——\* `addresses`, `refresh_tokens`, `notifications`; 1——1 `carts`; 1——0..1 `sellers`.
- `sellers` 1——\* `products` 1——\* `product_variants`; `products` 1——\* `product_images`.
- `categories` self-referencing tree; 1——\* `products`.
- `carts` 1——\* `cart_items` \*——1 `product_variants`.
- `checkouts` 1——\* `orders` (one per seller) 1——\* `order_items`; `orders` 1——\* `order_status_history`.
- `order_items` 1——0..1 `reviews`.
- `products` 1——\* `questions` 1——\* `answers` 1——\* `answer_votes`.
- `product_variants` 1——\* `stock_movements`.

---

# 6. SQL DDL Planning

**Migration order (Alembic):** `users` → `refresh_tokens` → `addresses` → `sellers` → `categories` → `products` → `product_variants` → `product_images` → `carts` → `cart_items` → `checkouts` → `orders` → `order_items` → `order_status_history` → `stock_movements` → `reviews` → `questions` → `answers` → `answer_votes` → `notifications` → `audit_logs`. There are no circular dependencies, since `stock_movements.order_id` is created after `orders`.

Below are the DDL fragments that carry real design decisions; the remaining tables follow the column specs in Section 5.

```sql
-- Extensions
CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid()
CREATE EXTENSION IF NOT EXISTS pg_trgm;    -- optional: fuzzy/typo-tolerant search

-- Enums (or use varchar + CHECK)
CREATE TYPE seller_status  AS ENUM ('pending','approved','rejected','suspended');
CREATE TYPE product_status AS ENUM ('draft','active','archived','hidden');
CREATE TYPE order_status   AS ENUM ('pending','confirmed','processing','shipped','delivered','cancelled','rejected','returned');
CREATE TYPE payment_status AS ENUM ('pending','collected','not_collected','refunded');

-- Case-insensitive unique email
CREATE UNIQUE INDEX uq_users_email_lower ON users (lower(email));

-- One default address per user
CREATE UNIQUE INDEX uq_addresses_one_default
  ON addresses (user_id) WHERE is_default AND deleted_at IS NULL;

-- Products: generated full-text vector + GIN index
ALTER TABLE products ADD COLUMN search_vector tsvector
  GENERATED ALWAYS AS (
    setweight(to_tsvector('simple', coalesce(title,'')), 'A') ||
    setweight(to_tsvector('simple', coalesce(brand,'')), 'B') ||
    setweight(to_tsvector('simple', coalesce(description,'')), 'C')
  ) STORED;
CREATE INDEX ix_products_search ON products USING gin (search_vector);
CREATE INDEX ix_products_active_category ON products (category_id, base_price)
  WHERE status = 'active' AND deleted_at IS NULL;

-- Inventory integrity
ALTER TABLE product_variants
  ADD CONSTRAINT ck_variant_stock_nonneg CHECK (stock_quantity >= 0),
  ADD CONSTRAINT ck_variant_price_nonneg CHECK (price >= 0);
CREATE UNIQUE INDEX uq_variant_sku ON product_variants (product_id, sku) WHERE deleted_at IS NULL;

-- Cart uniqueness
ALTER TABLE cart_items ADD CONSTRAINT uq_cart_variant UNIQUE (cart_id, variant_id);

-- Idempotent checkout
ALTER TABLE checkouts ADD CONSTRAINT uq_checkout_idem UNIQUE (customer_id, idempotency_key);

-- Orders: hot paths
CREATE INDEX ix_orders_seller_status ON orders (seller_id, status, created_at DESC);
CREATE INDEX ix_orders_customer ON orders (customer_id, created_at DESC);
CREATE INDEX ix_orders_expiry ON orders (confirm_deadline) WHERE status = 'pending';

-- Reviews: verified-purchase, one per order item
ALTER TABLE reviews
  ADD CONSTRAINT uq_review_order_item UNIQUE (order_item_id),
  ADD CONSTRAINT ck_review_rating CHECK (rating BETWEEN 1 AND 5);

-- Helpful votes: once per user per answer
ALTER TABLE answer_votes ADD CONSTRAINT uq_answer_vote UNIQUE (answer_id, user_id);

-- Unread notifications
CREATE INDEX ix_notifications_unread ON notifications (user_id, created_at DESC) WHERE read_at IS NULL;
```

**Atomic stock reservation (used inside the checkout transaction):**

```sql
UPDATE product_variants
SET stock_quantity = stock_quantity - :qty, updated_at = now()
WHERE id = :variant_id
  AND is_active AND deleted_at IS NULL
  AND stock_quantity >= :qty
RETURNING stock_quantity;   -- 0 rows returned => insufficient stock => abort and roll back
```

This single statement is race-safe without explicit locks. To keep deadlocks away when a cart holds several variants, process variants **ordered by `variant_id`**.

**Category subtree for filtering (recursive CTE):**

```sql
WITH RECURSIVE subtree AS (
  SELECT id FROM categories WHERE id = :category_id
  UNION ALL
  SELECT c.id FROM categories c JOIN subtree s ON c.parent_id = s.id
)
SELECT p.* FROM products p
WHERE p.category_id IN (SELECT id FROM subtree) AND p.status = 'active';
```

**Seller reliability score (computed over a rolling 90 days, minimum 5 orders):**

```text
completion_rate   = delivered_orders / (orders that reached a final state)
cancellation_rate = seller_cancelled_or_rejected / total_orders
response_score    = clamp(1 - avg_response_minutes / 1440, 0, 1)   -- 24h answer window
reliability_score = 100 * (0.50 * completion_rate
                         + 0.30 * (1 - cancellation_rate)
                         + 0.20 * response_score)
```

Weights are configuration constants, not magic numbers in code. Customer-initiated cancellations are excluded from the seller's cancellation rate.

## 6.1 SQLAlchemy 2.x Models

The models below implement the Section 5 schema with typed `Mapped[...]` columns. Alembic's `--autogenerate` reads them, so the DDL above is the design reference and these classes are the source of truth in code. Layout: `app/db/base.py` (base + mixins), `app/models/enums.py`, one module per domain, and `app/models/__init__.py` re-exporting every model so Alembic sees them all.

```python
# app/db/base.py
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Numeric, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    # Python type -> column type, so Mapped[Decimal] is always numeric(12,2).
    type_annotation_map = {
        Decimal: Numeric(12, 2),
        dict: JSONB,
        datetime: DateTime(timezone=True),
    }


class UUIDMixin:
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class SoftDeleteMixin:
    deleted_at: Mapped[datetime | None] = mapped_column()
```

```python
# app/models/enums.py
from enum import StrEnum, auto

from sqlalchemy import Enum


def pg_enum(cls):
    # Persist enum *values*, with a readable PostgreSQL type name.
    return Enum(cls, name=cls.__name__.lower(), values_callable=lambda e: [m.value for m in e])


class UserRole(StrEnum):
    customer = auto()
    admin = auto()


class SellerStatus(StrEnum):
    pending = auto()
    approved = auto()
    rejected = auto()
    suspended = auto()


class ProductStatus(StrEnum):
    draft = auto()
    active = auto()
    archived = auto()
    hidden = auto()


class OrderStatus(StrEnum):
    pending = auto()
    confirmed = auto()
    processing = auto()
    shipped = auto()
    delivered = auto()
    cancelled = auto()
    rejected = auto()
    returned = auto()


class PaymentMethod(StrEnum):
    cod = auto()


class PaymentStatus(StrEnum):
    pending = auto()
    collected = auto()
    not_collected = auto()
    refunded = auto()


class StockReason(StrEnum):
    sale = auto()
    cancellation = auto()
    restock = auto()
    adjustment = auto()
    return_ = 'return'
```

```python
# app/models/user.py
import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, SoftDeleteMixin, TimestampMixin, UUIDMixin
from app.models.enums import SellerStatus, UserRole, pg_enum


class User(UUIDMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = 'users'
    __table_args__ = (Index('uq_users_email_lower', text('lower(email)'), unique=True),)

    email: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(20), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(150))
    avatar_url: Mapped[str | None] = mapped_column(String(500))
    role: Mapped[UserRole] = mapped_column(pg_enum(UserRole), default=UserRole.customer, index=True)
    is_active: Mapped[bool] = mapped_column(default=True)

    seller: Mapped['Seller | None'] = relationship(back_populates='user')
    addresses: Mapped[list['Address']] = relationship(back_populates='user')


class RefreshToken(UUIDMixin, Base):
    __tablename__ = 'refresh_tokens'

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    family_id: Mapped[uuid.UUID] = mapped_column(index=True)
    token_hash: Mapped[str] = mapped_column(String(255), unique=True)
    expires_at: Mapped[datetime] = mapped_column()
    revoked_at: Mapped[datetime | None] = mapped_column()
    replaced_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('refresh_tokens.id'))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Address(UUIDMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = 'addresses'
    __table_args__ = (
        Index('uq_addresses_one_default', 'user_id', unique=True,
              postgresql_where=text('is_default AND deleted_at IS NULL')),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), index=True)
    recipient_name: Mapped[str] = mapped_column(String(150))
    phone: Mapped[str] = mapped_column(String(20))
    division: Mapped[str] = mapped_column(String(50))
    district: Mapped[str] = mapped_column(String(50))
    upazila_area: Mapped[str] = mapped_column(String(100))
    address_line: Mapped[str] = mapped_column(Text)
    postal_code: Mapped[str | None] = mapped_column(String(10))
    is_default: Mapped[bool] = mapped_column(default=False)

    user: Mapped['User'] = relationship(back_populates='addresses')


class Seller(UUIDMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = 'sellers'

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), unique=True)
    store_name: Mapped[str] = mapped_column(String(150), unique=True)
    slug: Mapped[str] = mapped_column(String(160), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    logo_url: Mapped[str | None] = mapped_column(String(500))
    contact_phone: Mapped[str] = mapped_column(String(20))
    pickup_address: Mapped[str] = mapped_column(Text)
    status: Mapped[SellerStatus] = mapped_column(pg_enum(SellerStatus), default=SellerStatus.pending, index=True)
    status_reason: Mapped[str | None] = mapped_column(Text)
    approved_at: Mapped[datetime | None] = mapped_column()
    delivery_fee: Mapped[Decimal] = mapped_column(default=Decimal('0.00'))
    reliability_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    completion_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    cancellation_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    avg_response_minutes: Mapped[int | None] = mapped_column()
    score_updated_at: Mapped[datetime | None] = mapped_column()

    user: Mapped['User'] = relationship(back_populates='seller')
```

```python
# app/models/catalog.py
import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, Computed, ForeignKey, Index, Numeric, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, SoftDeleteMixin, TimestampMixin, UUIDMixin
from app.models.enums import ProductStatus, StockReason, pg_enum

SEARCH_EXPR = (
    "setweight(to_tsvector('simple', coalesce(title, '')), 'A') || "
    "setweight(to_tsvector('simple', coalesce(brand, '')), 'B') || "
    "setweight(to_tsvector('simple', coalesce(description, '')), 'C')"
)


class Category(UUIDMixin, TimestampMixin, Base):
    __tablename__ = 'categories'

    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('categories.id'), index=True)
    name: Mapped[str] = mapped_column(String(100))
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    commission_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    sort_order: Mapped[int] = mapped_column(default=0)
    is_active: Mapped[bool] = mapped_column(default=True)


class Product(UUIDMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = 'products'
    __table_args__ = (
        Index('ix_products_search', 'search_vector', postgresql_using='gin'),
        Index('ix_products_status_category', 'status', 'category_id'),
        Index('ix_products_seller_status', 'seller_id', 'status'),
    )

    seller_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('sellers.id'), index=True)
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('categories.id'), index=True)
    title: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(220), unique=True)
    description: Mapped[str] = mapped_column(Text)
    brand: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[ProductStatus] = mapped_column(pg_enum(ProductStatus), default=ProductStatus.draft)
    base_price: Mapped[Decimal] = mapped_column()
    currency: Mapped[str] = mapped_column(String(3), default='BDT')
    rating_avg: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=Decimal('0'))
    rating_count: Mapped[int] = mapped_column(default=0)
    search_vector: Mapped[str] = mapped_column(TSVECTOR, Computed(SEARCH_EXPR, persisted=True))

    variants: Mapped[list['ProductVariant']] = relationship(back_populates='product', cascade='all, delete-orphan')
    images: Mapped[list['ProductImage']] = relationship(
        order_by='ProductImage.sort_order', cascade='all, delete-orphan'
    )


class ProductVariant(UUIDMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = 'product_variants'
    __table_args__ = (
        CheckConstraint('stock_quantity >= 0', name='ck_variant_stock_nonneg'),
        CheckConstraint('price >= 0', name='ck_variant_price_nonneg'),
        Index('uq_variant_sku', 'product_id', 'sku', unique=True, postgresql_where=text('deleted_at IS NULL')),
    )

    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('products.id', ondelete='CASCADE'), index=True)
    sku: Mapped[str] = mapped_column(String(64))
    option_values: Mapped[dict] = mapped_column(default=dict)
    price: Mapped[Decimal] = mapped_column()
    stock_quantity: Mapped[int] = mapped_column(default=0)
    low_stock_threshold: Mapped[int] = mapped_column(default=5)
    is_active: Mapped[bool] = mapped_column(default=True)

    product: Mapped['Product'] = relationship(back_populates='variants')


class ProductImage(UUIDMixin, Base):
    __tablename__ = 'product_images'

    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('products.id', ondelete='CASCADE'), index=True)
    image_url: Mapped[str] = mapped_column(String(500))
    alt_text: Mapped[str | None] = mapped_column(String(200))
    sort_order: Mapped[int] = mapped_column(default=0)


class StockMovement(UUIDMixin, Base):
    __tablename__ = 'stock_movements'

    variant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('product_variants.id'), index=True)
    delta: Mapped[int] = mapped_column()
    reason: Mapped[StockReason] = mapped_column(pg_enum(StockReason))
    order_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('orders.id'))
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('users.id'))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
```

```python
# app/models/orders.py
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin
from app.models.enums import OrderStatus, PaymentMethod, PaymentStatus, pg_enum


class Cart(UUIDMixin, TimestampMixin, Base):
    __tablename__ = 'carts'

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), unique=True)  # one cart per user
    items: Mapped[list['CartItem']] = relationship(cascade='all, delete-orphan')


class CartItem(UUIDMixin, TimestampMixin, Base):
    __tablename__ = 'cart_items'
    __table_args__ = (
        UniqueConstraint('cart_id', 'variant_id', name='uq_cart_variant'),
        CheckConstraint('quantity > 0', name='ck_cart_item_qty'),
    )

    cart_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('carts.id', ondelete='CASCADE'), index=True)
    variant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('product_variants.id'))
    quantity: Mapped[int] = mapped_column()
    unit_price_at_add: Mapped[Decimal] = mapped_column()


class Checkout(UUIDMixin, Base):
    __tablename__ = 'checkouts'
    __table_args__ = (UniqueConstraint('customer_id', 'idempotency_key', name='uq_checkout_idem'),)

    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(100))
    shipping_address: Mapped[dict] = mapped_column()
    subtotal: Mapped[Decimal] = mapped_column()
    delivery_total: Mapped[Decimal] = mapped_column()
    grand_total: Mapped[Decimal] = mapped_column()
    currency: Mapped[str] = mapped_column(String(3), default='BDT')
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Order(UUIDMixin, TimestampMixin, Base):
    __tablename__ = 'orders'
    __table_args__ = (
        Index('ix_orders_seller_status', 'seller_id', 'status', text('created_at DESC')),
        Index('ix_orders_customer', 'customer_id', text('created_at DESC')),
        Index('ix_orders_expiry', 'confirm_deadline', postgresql_where=text("status = 'pending'")),
    )

    order_number: Mapped[str] = mapped_column(String(24), unique=True)
    checkout_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('checkouts.id'), index=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'))
    seller_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('sellers.id'))
    status: Mapped[OrderStatus] = mapped_column(pg_enum(OrderStatus), default=OrderStatus.pending)
    payment_method: Mapped[PaymentMethod] = mapped_column(pg_enum(PaymentMethod), default=PaymentMethod.cod)
    payment_status: Mapped[PaymentStatus] = mapped_column(pg_enum(PaymentStatus), default=PaymentStatus.pending)
    subtotal: Mapped[Decimal] = mapped_column()
    delivery_fee: Mapped[Decimal] = mapped_column()
    total: Mapped[Decimal] = mapped_column()
    currency: Mapped[str] = mapped_column(String(3), default='BDT')
    shipping_address: Mapped[dict] = mapped_column()
    confirm_deadline: Mapped[datetime] = mapped_column()
    cancelled_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('users.id'))
    cancel_reason: Mapped[str | None] = mapped_column(Text)
    delivered_at: Mapped[datetime | None] = mapped_column()

    items: Mapped[list['OrderItem']] = relationship(back_populates='order', cascade='all, delete-orphan')
    history: Mapped[list['OrderStatusHistory']] = relationship(
        order_by='OrderStatusHistory.created_at', cascade='all, delete-orphan'
    )


class OrderItem(UUIDMixin, Base):
    __tablename__ = 'order_items'
    __table_args__ = (CheckConstraint('quantity > 0', name='ck_order_item_qty'),)

    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('orders.id', ondelete='CASCADE'), index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('products.id'), index=True)
    variant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('product_variants.id'))
    product_title: Mapped[str] = mapped_column(String(200))   # snapshot
    variant_label: Mapped[str | None] = mapped_column(String(200))  # snapshot
    sku: Mapped[str] = mapped_column(String(64))              # snapshot
    unit_price: Mapped[Decimal] = mapped_column()             # snapshot
    quantity: Mapped[int] = mapped_column()
    line_total: Mapped[Decimal] = mapped_column()

    order: Mapped['Order'] = relationship(back_populates='items')


class OrderStatusHistory(UUIDMixin, Base):
    __tablename__ = 'order_status_history'

    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('orders.id', ondelete='CASCADE'), index=True)
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20))
    changed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('users.id'))
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
```

```python
# app/models/engagement.py
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin


class Review(UUIDMixin, TimestampMixin, Base):
    __tablename__ = 'reviews'
    __table_args__ = (
        UniqueConstraint('order_item_id', name='uq_review_order_item'),  # one review per purchased item
        CheckConstraint('rating BETWEEN 1 AND 5', name='ck_review_rating'),
    )

    order_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('order_items.id'))
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('products.id'), index=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), index=True)
    rating: Mapped[int] = mapped_column()
    title: Mapped[str | None] = mapped_column(String(150))
    comment: Mapped[str | None] = mapped_column(Text)
    is_hidden: Mapped[bool] = mapped_column(default=False)
    seller_reply: Mapped[str | None] = mapped_column(Text)
    seller_replied_at: Mapped[datetime | None] = mapped_column()


class Question(UUIDMixin, TimestampMixin, Base):
    __tablename__ = 'questions'

    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('products.id'), index=True)
    seller_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('sellers.id'), index=True)  # seller inbox
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'))
    body: Mapped[str] = mapped_column(Text)
    is_hidden: Mapped[bool] = mapped_column(default=False)
    first_answered_at: Mapped[datetime | None] = mapped_column()  # drives response-time metric

    answers: Mapped[list['Answer']] = relationship(cascade='all, delete-orphan')


class Answer(UUIDMixin, TimestampMixin, Base):
    __tablename__ = 'answers'

    question_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('questions.id', ondelete='CASCADE'), index=True)
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'))
    body: Mapped[str] = mapped_column(Text)
    helpful_count: Mapped[int] = mapped_column(default=0)
    is_hidden: Mapped[bool] = mapped_column(default=False)


class AnswerVote(UUIDMixin, Base):
    __tablename__ = 'answer_votes'
    __table_args__ = (UniqueConstraint('answer_id', 'user_id', name='uq_answer_vote'),)

    answer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('answers.id', ondelete='CASCADE'))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Notification(UUIDMixin, Base):
    __tablename__ = 'notifications'
    __table_args__ = (
        Index('ix_notifications_unread', 'user_id', text('created_at DESC'), postgresql_where=text('read_at IS NULL')),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), index=True)
    type: Mapped[str] = mapped_column(String(50))
    title: Mapped[str] = mapped_column(String(150))
    body: Mapped[str | None] = mapped_column(Text)
    data: Mapped[dict | None] = mapped_column()
    read_at: Mapped[datetime | None] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class AuditLog(UUIDMixin, Base):
    __tablename__ = 'audit_logs'

    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), index=True)
    action: Mapped[str] = mapped_column(String(100))
    entity_type: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[uuid.UUID] = mapped_column()
    metadata_: Mapped[dict | None] = mapped_column('metadata')  # 'metadata' is reserved on declarative classes
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)
```

**Notes on the models:**

- `metadata` is a reserved attribute on declarative classes, so `AuditLog.metadata_` maps to the `metadata` column.
- `User.seller` and `Seller.user` are the only two-way relationships on accounts; most other relationships are one-way to keep loading explicit. Use `selectinload` for lists and avoid lazy loading in async code.
- `Product.variants` and `Order.items` use `delete-orphan` cascades; users, sellers, and orders themselves are never hard-deleted.
- Autogenerate does not detect changes to generated-column expressions or partial-index predicates reliably, so review those migration diffs by hand.

---

# 7. Test Data Preparation (TDP)

Test data is created in Python through the SQLAlchemy models in Section 6.1, not raw SQL. The same `seed()` function serves local development (`uv run python -m scripts.seed`) and the pytest fixtures, so the constraints, defaults, and relationships are exercised exactly as the app will use them. IDs are generated by the models, and rows reference each other through objects and relationships instead of hardcoded UUIDs.

```python
# scripts/seed.py
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy.orm import Session

from app.core.security import hash_password  # assumed helper (argon2/bcrypt)
from app.db.base import Base
from app.db.session import SessionLocal
from app.models import (
    Address, Answer, AnswerVote, Cart, CartItem, Category, Checkout, Notification,
    Order, OrderItem, OrderStatusHistory, Product, ProductImage, ProductVariant,
    Question, Review, Seller, StockMovement, User,
)
from app.models.enums import (
    OrderStatus, PaymentStatus, ProductStatus, SellerStatus, StockReason, UserRole,
)


def reset(session: Session) -> None:
    for table in reversed(Base.metadata.sorted_tables):
        session.execute(table.delete())


def line(product: Product, variant: ProductVariant, qty: int = 1) -> OrderItem:
    # Order items snapshot title, label, SKU and price at purchase time.
    return OrderItem(
        product_id=product.id,
        variant_id=variant.id,
        product_title=product.title,
        variant_label=' / '.join(variant.option_values.values()),
        sku=variant.sku,
        unit_price=variant.price,
        quantity=qty,
        line_total=variant.price * qty,
    )


def history(actor_id, *steps: tuple[str | None, str]) -> list[OrderStatusHistory]:
    return [OrderStatusHistory(from_status=a, to_status=b, changed_by=actor_id) for a, b in steps]


def seed(session: Session) -> SimpleNamespace:
    now = datetime.now(timezone.utc)
    days = lambda n: timedelta(days=n)
    pw = hash_password('Passw0rd!')  # hash once; argon2 is deliberately slow

    # --- Users -------------------------------------------------------------
    admin = User(email='admin@waylo.app', phone='+8801700000001', password_hash=pw,
                 full_name='Admin User', role=UserRole.admin)
    rafiq = User(email='seller1@waylo.app', phone='+8801700000002', password_hash=pw, full_name='Rafiq Islam')
    nusrat = User(email='seller2@waylo.app', phone='+8801700000003', password_hash=pw, full_name='Nusrat Jahan')
    tanvir = User(email='customer1@example.com', phone='+8801700000004', password_hash=pw, full_name='Tanvir Ahmed')
    farhana = User(email='customer2@example.com', phone='+8801700000005', password_hash=pw, full_name='Farhana Akter')
    imran = User(email='pending.seller@example.com', phone='+8801700000006', password_hash=pw, full_name='Imran Hossain')
    session.add_all([admin, rafiq, nusrat, tanvir, farhana, imran])
    session.flush()

    # --- Sellers (two approved, one pending) -------------------------------
    technest = Seller(user_id=rafiq.id, store_name='TechNest CTG', slug='technest-ctg',
                      contact_phone='+8801700000002', pickup_address='GEC Circle, Chattogram',
                      status=SellerStatus.approved, approved_at=now - days(60), delivery_fee=Decimal('80.00'))
    urban = Seller(user_id=nusrat.id, store_name='Urban Threads', slug='urban-threads',
                   contact_phone='+8801700000003', pickup_address='Dhanmondi, Dhaka',
                   status=SellerStatus.approved, approved_at=now - days(45), delivery_fee=Decimal('60.00'))
    pending = Seller(user_id=imran.id, store_name='Pending Mart', slug='pending-mart',
                     contact_phone='+8801700000006', pickup_address='Sylhet Sadar',
                     status=SellerStatus.pending)
    session.add_all([technest, urban, pending])

    # --- Categories (tree) -------------------------------------------------
    electronics = Category(name='Electronics', slug='electronics')
    fashion = Category(name='Fashion', slug='fashion')
    session.add_all([electronics, fashion])
    session.flush()
    accessories = Category(name='Mobile Accessories', slug='mobile-accessories', parent_id=electronics.id)
    mens = Category(name='Men\'s Clothing', slug='mens-clothing', parent_id=fashion.id)
    session.add_all([accessories, mens])
    session.flush()

    # --- Products, variants, images ---------------------------------------
    charger_v = ProductVariant(sku='GAN65-BLK', option_values={'color': 'Black'}, price=Decimal('2800.00'), stock_quantity=25)
    charger = Product(
        seller_id=technest.id, category_id=accessories.id, title='65W GaN Fast Charger',
        slug='65w-gan-fast-charger', description='Compact dual-port USB-C fast charger.',
        brand='Anker', status=ProductStatus.active, base_price=Decimal('2800.00'),
        variants=[charger_v],
        images=[ProductImage(image_url='https://cdn.example.com/waylo/gan-charger-1.jpg')],
    )
    cable_v = ProductVariant(sku='USBC-1M-GRY', option_values={'color': 'Grey'}, price=Decimal('650.00'), stock_quantity=100)
    cable = Product(
        seller_id=technest.id, category_id=accessories.id, title='Braided USB-C Cable 1m',
        slug='braided-usb-c-cable-1m', description='Durable braided cable, 100W rated.',
        brand='Baseus', status=ProductStatus.active, base_price=Decimal('650.00'),
        variants=[cable_v],
        images=[ProductImage(image_url='https://cdn.example.com/waylo/usbc-cable-1.jpg')],
    )
    polo_m = ProductVariant(sku='POLO-NVY-M', option_values={'color': 'Navy', 'size': 'M'}, price=Decimal('950.00'), stock_quantity=12)
    polo_l = ProductVariant(sku='POLO-NVY-L', option_values={'color': 'Navy', 'size': 'L'}, price=Decimal('950.00'), stock_quantity=0)   # out of stock
    polo_w = ProductVariant(sku='POLO-WHT-M', option_values={'color': 'White', 'size': 'M'}, price=Decimal('950.00'), stock_quantity=1)  # last unit
    polo = Product(
        seller_id=urban.id, category_id=mens.id, title='Cotton Polo Shirt', slug='cotton-polo-shirt',
        description='Breathable pique cotton polo.', brand='Urban Threads',
        status=ProductStatus.active, base_price=Decimal('950.00'),
        variants=[polo_m, polo_l, polo_w],
        images=[ProductImage(image_url='https://cdn.example.com/waylo/polo-navy-1.jpg')],
    )
    draft = Product(
        seller_id=urban.id, category_id=mens.id, title='Draft Denim Jacket', slug='draft-denim-jacket',
        description='Not yet published.', brand='Urban Threads',
        status=ProductStatus.draft, base_price=Decimal('3200.00'),
        variants=[ProductVariant(sku='DENIM-BLU-M', option_values={'size': 'M'}, price=Decimal('3200.00'), stock_quantity=5)],
    )
    session.add_all([charger, cable, polo, draft])

    home = Address(user_id=tanvir.id, recipient_name='Tanvir Ahmed', phone='+8801700000004',
                   division='Chattogram', district='Chattogram', upazila_area='Agrabad',
                   address_line='House 12, Road 3, Agrabad C/A', is_default=True)
    session.add(home)
    session.flush()
    ship_to = {'recipient_name': home.recipient_name, 'phone': home.phone, 'district': home.district,
               'upazila_area': home.upazila_area, 'address_line': home.address_line}

    # --- Checkouts and orders (delivered, pending, cancelled) -------------
    co1 = Checkout(customer_id=tanvir.id, idempotency_key='seed-key-001', shipping_address=ship_to,
                   subtotal=Decimal('3450.00'), delivery_total=Decimal('80.00'), grand_total=Decimal('3530.00'))
    co2 = Checkout(customer_id=tanvir.id, idempotency_key='seed-key-002', shipping_address=ship_to,
                   subtotal=Decimal('950.00'), delivery_total=Decimal('60.00'), grand_total=Decimal('1010.00'))
    co3 = Checkout(customer_id=farhana.id, idempotency_key='seed-key-003', shipping_address=ship_to,
                   subtotal=Decimal('950.00'), delivery_total=Decimal('60.00'), grand_total=Decimal('1010.00'))
    session.add_all([co1, co2, co3])
    session.flush()

    delivered = Order(
        order_number='WL-SEED-00001', checkout_id=co1.id, customer_id=tanvir.id, seller_id=technest.id,
        status=OrderStatus.delivered, payment_status=PaymentStatus.collected,
        subtotal=Decimal('3450.00'), delivery_fee=Decimal('80.00'), total=Decimal('3530.00'),
        shipping_address=ship_to, confirm_deadline=now - days(12), delivered_at=now - days(8),
        items=[line(charger, charger_v), line(cable, cable_v)],
        history=history(tanvir.id, (None, 'pending'), ('pending', 'confirmed'), ('confirmed', 'processing'),
                        ('processing', 'shipped'), ('shipped', 'delivered')),
    )
    waiting = Order(
        order_number='WL-SEED-00002', checkout_id=co2.id, customer_id=tanvir.id, seller_id=urban.id,
        status=OrderStatus.pending, payment_status=PaymentStatus.pending,
        subtotal=Decimal('950.00'), delivery_fee=Decimal('60.00'), total=Decimal('1010.00'),
        shipping_address=ship_to, confirm_deadline=now + days(2),
        items=[line(polo, polo_m)],
        history=history(tanvir.id, (None, 'pending')),
    )
    cancelled = Order(
        order_number='WL-SEED-00003', checkout_id=co3.id, customer_id=farhana.id, seller_id=urban.id,
        status=OrderStatus.cancelled, payment_status=PaymentStatus.not_collected,
        subtotal=Decimal('950.00'), delivery_fee=Decimal('60.00'), total=Decimal('1010.00'),
        shipping_address=ship_to, confirm_deadline=now - days(5), cancelled_by=farhana.id,
        cancel_reason='Ordered by mistake',
        items=[line(polo, polo_m)],
        history=history(farhana.id, (None, 'pending'), ('pending', 'cancelled')),
    )
    session.add_all([delivered, waiting, cancelled])
    session.flush()

    session.add_all([
        StockMovement(variant_id=charger_v.id, delta=-1, reason=StockReason.sale, order_id=delivered.id, actor_id=tanvir.id),
        StockMovement(variant_id=cable_v.id, delta=-1, reason=StockReason.sale, order_id=delivered.id, actor_id=tanvir.id),
    ])

    # --- Verified review + seller reply ------------------------------------
    session.add(Review(
        order_item_id=delivered.items[0].id, product_id=charger.id, customer_id=tanvir.id, rating=5,
        title='Fast and compact', comment='Charges my phone and laptop quickly.',
        seller_reply='Thanks for the feedback, Tanvir!', seller_replied_at=now - days(6),
    ))

    # --- Q&A: one answered (with a helpful vote), one unanswered ----------
    answered = Question(product_id=charger.id, seller_id=technest.id, customer_id=farhana.id,
                        body='Does this support PD 3.0 for laptops?', first_answered_at=now - days(20),
                        answers=[Answer(author_id=rafiq.id, body='Yes, it supports PD 3.0 and PPS up to 65W.', helpful_count=1)])
    unanswered = Question(product_id=polo.id, seller_id=urban.id, customer_id=tanvir.id, body='Is the M size true to fit?')
    session.add_all([answered, unanswered])
    session.flush()
    session.add(AnswerVote(answer_id=answered.answers[0].id, user_id=tanvir.id))

    # --- Cart spanning both sellers (multi-seller checkout tests) ---------
    session.add(Cart(user_id=farhana.id, items=[
        CartItem(variant_id=charger_v.id, quantity=1, unit_price_at_add=charger_v.price),
        CartItem(variant_id=polo_w.id, quantity=1, unit_price_at_add=polo_w.price),
    ]))

    # --- Notifications -----------------------------------------------------
    session.add_all([
        Notification(user_id=rafiq.id, type='order.created', title='New order received',
                     body='Order WL-SEED-00001 is waiting for confirmation.', data={'order_id': str(delivered.id)}),
        Notification(user_id=tanvir.id, type='order.delivered', title='Order delivered',
                     body='Your order WL-SEED-00001 was delivered. Leave a review!', data={'order_id': str(delivered.id)}),
    ])
    session.flush()

    return SimpleNamespace(
        admin=admin, rafiq=rafiq, nusrat=nusrat, tanvir=tanvir, farhana=farhana,
        technest=technest, urban=urban, pending_seller=pending,
        charger=charger, polo=polo, draft=draft,
        charger_v=charger_v, polo_m=polo_m, polo_l=polo_l, polo_w=polo_w,
        delivered=delivered, waiting=waiting, cancelled=cancelled,
    )


if __name__ == '__main__':
    with SessionLocal() as session, session.begin():
        reset(session)
        seed(session)
```

**Pytest fixture (same data, rolled back after each test):**

```python
# tests/conftest.py
import pytest
from scripts.seed import seed


@pytest.fixture
def data(db_session):
    return seed(db_session)   # returns a namespace of the key objects


def test_last_unit_cannot_be_oversold(db_session, data):
    ...  # data.polo_w has stock_quantity == 1
```

For bulk or randomized data later (load tests, pagination tests), add `polyfactory` or `factory_boy` factories over the same models; keep this deterministic `seed()` for the scenarios below.

**Scenarios the seed data supports:**

| Scenario                              | Data used                                                                              |
| ------------------------------------- | -------------------------------------------------------------------------------------- |
| Approved vs pending seller visibility | `TechNest CTG`, `Urban Threads` vs `Pending Mart`                                      |
| Draft products excluded from search   | `Draft Denim Jacket`                                                                   |
| Out-of-stock and last-unit race tests | `POLO-NVY-L` (0 stock), `POLO-WHT-M` (1 stock)                                         |
| Multi-seller checkout split           | Cart containing items from both approved sellers                                       |
| Verified-purchase review rules        | Delivered order item with an existing review; pending order item that must be rejected |
| Order state machine                   | Orders in `delivered`, `pending`, `cancelled`                                          |
| Q&A response-time metric              | Answered vs unanswered question                                                        |
| Reliability score minimum threshold   | Sellers with fewer than 5 orders show `new seller`                                     |

---

# 8. Next Documents in the Series

With requirements and data model set, the remaining architecture-first deliverables are:

1. **API Contract** — endpoint list, request/response schemas, error codes, pagination and auth conventions (OpenAPI-oriented).
2. **Project Structure & Module Boundaries** — `app/` layout (routers, services, repositories, models, schemas, core), dependency rules, settings.
3. **Testing Strategy** — unit vs integration split, test database fixtures, concurrency tests for checkout and stock.
4. **Implementation Roadmap** — Phase 1 Foundation, Phase 2 Marketplace, Phase 3 Advanced, with a milestone checklist per phase.
5. **DevOps** — Docker Compose, GitHub Actions pipeline, environment configuration, FastAPI Cloud deployment.
