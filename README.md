# Waylo Retail API

Backend API for **Waylo**, a multi-vendor retail and Cash-on-Delivery (COD) e-commerce platform built with **FastAPI**, **PostgreSQL**, **SQLAlchemy**, **Redis**, and **FastAPI-Mail**.

---

## Features

- **Auth & Security**: JWT authentication, role-based access (`CUSTOMER`, `ADMIN`, approved `SELLER`), and OTP password reset via Redis + HTML email templates.
- **Multi-Vendor Catalog**: Categories, seller storefronts, products with variants & images, PostgreSQL full-text search (`TSVECTOR`), and stock movement tracking.
- **Cart & Idempotent Checkout**: Per-user cart, row-locked stock validation (`FOR UPDATE`), and automatic order splitting per seller.
- **Order Lifecycle**: Customer cancellation, seller fulfillment transitions (`PENDING → CONFIRMED → PROCESSING → SHIPPED → DELIVERED`), and automatic stock restoration on cancel/reject/return.
- **Engagement & Ops**: Product reviews (verified deliveries), Q&A with helpful votes, in-app notifications, and admin audit logs.

---

## Tech Stack

- **Framework**: FastAPI
- **Database**: PostgreSQL + SQLAlchemy 2.x
- **Cache / OTP**: Redis
- **Email**: FastAPI-Mail + Jinja2 HTML templates
- **Auth**: PyJWT + Passlib (bcrypt)

---

## Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/furqanRupom/waylo.git
cd waylo
```

### 2. Environment Variables

Copy `.env.example` to `.env` and update the values for your local environment:

```bash
cp .env.example .env
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Run Database Migrations

```bash
alembic upgrade head
```

### 5. Seed Demo Data

Populate the database with categories, customers, sellers, products, variants, and initial stock:

```bash
python -m app.db.seed
```

### 6. Start the Server

```bash
uvicorn app.main:app --reload
```

Interactive API docs will be available at:

- **Swagger UI**: `http://127.0.0.1:8000/docs`
- **ReDoc**: `http://127.0.0.1:8000/redoc`

---

## Demo Credentials

All seeded accounts share the password **`Password123!`**:

| Role         | Email                 | Password       | Notes                                                                |
| :----------- | :-------------------- | :------------- | :------------------------------------------------------------------- |
| **Admin**    | `admin@waylo.com`     | `Password123!` | Full admin access (approve sellers, hide products, view audit logs)  |
| **Seller**   | `seller1@waylo.com`   | `Password123!` | Approved seller (`seller1` – `seller5@waylo.com`)                    |
| **Customer** | `customer1@waylo.com` | `Password123!` | Customer with default address (`customer1` – `customer20@waylo.com`) |

---

## API Overview

| Module              | Endpoints                                                                                                                                   |
| :------------------ | :------------------------------------------------------------------------------------------------------------------------------------------ |
| **Auth**            | `POST /auth/register`, `POST /auth/login`, `POST /auth/forgot-password`, `POST /auth/reset-password`                                        |
| **Users**           | `GET /users/me`, `PATCH /users/me`                                                                                                          |
| **Addresses**       | `GET /addresses`, `POST /addresses`, `PATCH /addresses/{id}`, `DELETE /addresses/{id}`                                                      |
| **Sellers**         | `POST /sellers/apply`, `GET /sellers/me`, `PATCH /sellers/me`, `GET /sellers/{slug}`                                                        |
| **Categories**      | `GET /categories`, `POST /categories`, `PATCH /categories/{id}`, `DELETE /categories/{id}`                                                  |
| **Catalog**         | `GET /products`, `GET /products/{slug}`, `POST /seller/products`, `POST /seller/products/{id}/variants`, `POST /seller/variants/{id}/stock` |
| **Cart & Checkout** | `GET /cart`, `POST /cart/items`, `PATCH /cart/items/{id}`, `DELETE /cart/items/{id}`, `POST /checkout`                                      |
| **Orders**          | `GET /orders`, `POST /orders/{id}/cancel`, `GET /seller/orders`, `PATCH /seller/orders/{id}/status`                                         |
| **Engagement**      | `POST /reviews`, `GET /products/{id}/reviews`, `POST /products/{id}/questions`, `POST /questions/{id}/answers`, `POST /answers/{id}/vote`   |
| **Notifications**   | `GET /notifications`, `PATCH /notifications/{id}/read`, `POST /notifications/read-all`                                                      |
| **Admin**           | `GET /sellers`, `PATCH /sellers/{id}/status`, `PATCH /admin/products/{id}/status`, `GET /admin/audit-logs`                                  |
