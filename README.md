# E-Commerce Engine

A high-scale, production-ready e-commerce REST API built with Flask. Designed for concurrency safety, explicit error handling, and zero-downtime deployments.

## Architecture Overview

### Row-Level Locking & Race Condition Prevention

The checkout endpoint (`POST /api/shop/checkout`) implements strict pessimistic locking to prevent overselling inventory under concurrent load.

**How it works:**

1. **Transaction Boundary**: The entire checkout operation runs inside a single database transaction (`db.session.begin_nested()`).

2. **Explicit Row Locking**: Before reading or modifying any product's `inventory_count`, we execute:
   ```python
   product = db.session.query(Product).with_for_update().filter(Product.id == item.product_id).first()
   ```
   This issues a `SELECT ... FOR UPDATE` at the database level, acquiring an exclusive row lock on each product row involved in the order.

3. **Lock Ordering**: Products are locked in a consistent order (by `id` ascending) to prevent deadlocks when multiple checkouts involve overlapping product sets.

4. **Validation Under Lock**: Inventory availability is checked *while the lock is held*. No other transaction can modify `inventory_count` for these products until the current transaction commits or rolls back.

5. **Atomic Deduction**: If stock is sufficient, `inventory_count` is decremented immediately within the same transaction. The `Order` and `OrderItem` records are created. All writes succeed or fail together.

6. **Failure Modes**:
   - **Insufficient stock** → `409 Conflict`, full rollback, locks released
   - **Product not found** → `404 Not Found`, full rollback
   - **Database error** (deadlock, constraint violation) → `500 Internal Server Error`, full rollback

**Why not optimistic locking?**  
Optimistic locking (version columns + retry loops) works for low-contention workflows. Checkout is high-contention by design — flash sales, limited drops, peak traffic. Pessimistic locking guarantees correctness without retry logic, and PostgreSQL's row locks are lightweight when held for <50ms (typical checkout path).

### Project Structure

```
.
├── app.py                 # Application factory
├── extensions.py          # Extension initialization (SQLAlchemy, JWT, Marshmallow)
├── models.py              # SQLAlchemy models
├── schemas.py             # Marshmallow schemas for validation/serialization
├── utils.py               # Standardized JSON response helpers
├── requirements.txt       # Python dependencies
├── routes/
│   ├── __init__.py        # Blueprint registration
│   └── shop.py            # Cart & checkout endpoints
└── README.md              # This file
```

## Local Setup

### Prerequisites

- Python 3.11+
- PostgreSQL 14+
- `pip` / `venv`

### Installation

```bash
# Clone and enter project
git clone <repo-url>
cd ecommerce-engine

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your values
```

### Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DATABASE_URL` | Yes | — | PostgreSQL connection string (`postgresql://user:pass@host:5432/dbname`) |
| `JWT_SECRET_KEY` | Yes | — | Secret for signing JWT access/refresh tokens (min 32 chars) |
| `FLASK_ENV` | No | `production` | `development` enables debug mode |
| `PORT` | No | `5000` | Port for the dev server |

Example `.env`:
```
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/ecommerce
JWT_SECRET_KEY=your-very-long-random-secret-key-here-min-32-chars
FLASK_ENV=development
PORT=5000
```

### Database Setup

```bash
# Create database (run once)
createdb ecommerce

# Run migrations (Alembic not included — use create_all for dev)
flask shell -c "from extensions import db; db.create_all()"
```

### Running the Server

```bash
# Development
flask run

# Production (Gunicorn)
gunicorn -w 4 -b 0.0.0.0:5000 "app:create_app()"
```

## API Route Reference

All routes prefixed with `/api`.

### Authentication

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/auth/register` | Register new user |
| `POST` | `/auth/login` | Login, returns access + refresh tokens |
| `POST` | `/auth/refresh` | Refresh access token (requires refresh token) |

**Headers**: `Authorization: Bearer <access_token>`

### Shop (Cart & Checkout)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/shop/cart` | View current cart |
| `POST` | `/shop/cart/items` | Add item to cart |
| `PATCH` | `/shop/cart/items/<product_id>` | Update item quantity |
| `DELETE` | `/shop/cart/items/<product_id>` | Remove item from cart |
| `DELETE` | `/shop/cart` | Clear entire cart |
| `POST` | `/shop/checkout` | **Bulletproof checkout** — locks inventory, creates order |

### Products (Read-Only)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/products` | List products (paginated) |
| `GET` | `/products/<id>` | Get product details |

### Orders

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/orders` | List user's orders (paginated) |
| `GET` | `/orders/<id>` | Get order details with items |

## Request/Response Examples

### Register
```bash
curl -X POST http://localhost:5000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "securepass123"}'
```

### Login
```bash
curl -X POST http://localhost:5000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "securepass123"}'
```

### Add to Cart
```bash
curl -X POST http://localhost:5000/api/shop/cart/items \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"product_id": 1, "quantity": 2}'
```

### Checkout
```bash
curl -X POST http://localhost:5000/api/shop/checkout \
  -H "Authorization: Bearer <token>"
```

**Success (201)**:
```json
{
  "order": {
    "id": 12,
    "status": "completed",
    "total_amount": "199.98",
    "items": [
      {"product_id": 1, "product_name": "Widget", "quantity": 2, "unit_price": "99.99"}
    ],
    "created_at": "2026-08-18T14:32:10.123Z"
  }
}
```

**Conflict (409)**:
```json
{
  "error": "Insufficient inventory for product 'Widget' (requested 5, available 2)"
}
```

## Error Response Format

All errors follow a consistent structure:
```json
{
  "error": "Human-readable message",
  "code": "ERROR_CODE",
  "details": {}
}
```

Common codes: `VALIDATION_ERROR`, `UNAUTHORIZED`, `FORBIDDEN`, `NOT_FOUND`, `CONFLICT`, `INTERNAL_ERROR`.

## Testing Concurrency

Simulate concurrent checkouts for the same product:
```bash
for i in {1..10}; do
  curl -X POST http://localhost:5000/api/shop/checkout \
    -H "Authorization: Bearer <token>" &
done
wait
```
Only checkouts with available inventory succeed. Others receive `409 Conflict`.

## Deployment Notes

- Run behind a reverse proxy (Nginx, Traefik) with TLS termination
- Use a connection pooler (PgBouncer) for high concurrency
- Set `FLASK_ENV=production`
- Rotate `JWT_SECRET_KEY` periodically; invalidate existing tokens on rotation
- Monitor `pg_locks` for lock contention during flash sales