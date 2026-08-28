# MVM Backend — Multi-Vendor Marketplace API

Django 5 + Django REST Framework API powering a multi-vendor marketplace: customers shop across
many independent sellers in one cart, each vendor fulfils their own order lines, and the platform
takes a per-vendor commission on every sale.

Frontend lives in [Multi-Vendor-Marketplace_FE](https://github.com/vaseem148/Multi-Vendor-Marketplace_FE).

## Stack

| Piece | Choice |
| --- | --- |
| Framework | Django 5.2 |
| API | Django REST Framework 3.16 |
| Auth | SimpleJWT (access + refresh, email login) |
| Filtering | django-filter |
| Database | SQLite (dev) — swap `DATABASES` for Postgres in prod |
| Images | Pillow, with URL fallbacks so seed data needs no uploads |

## Quick start

```bash
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt

python manage.py migrate
python manage.py seed          # demo vendors, products, orders, reviews
python manage.py runserver
```

API is served at `http://127.0.0.1:8000/api/`, Django admin at `/admin/`.

### Demo accounts (created by `seed`)

| Role | Email | Password |
| --- | --- | --- |
| Admin | `admin@mvm.com` | `admin123` |
| Vendor | `vendor@mvm.com` | `vendor123` |
| Customer | `customer@mvm.com` | `customer123` |

`python manage.py seed --fresh` wipes marketplace data and reseeds.

## Apps

| App | Responsibility |
| --- | --- |
| `accounts` | Email-based `User` (customer / vendor / admin roles), saved addresses |
| `vendors` | `Vendor` shop, approval workflow, per-vendor commission rate |
| `catalog` | Categories, products, product images, wishlist |
| `orders` | Cart, checkout, orders and per-vendor order lines |
| `reviews` | Product reviews with verified-purchase detection |
| `core` | Shared pagination, permission classes, seed command |

## How the marketplace logic works

**One cart, many sellers.** A cart can hold products from any number of vendors. At checkout the
cart is turned into a single `Order`, but each line becomes an `OrderItem` carrying its own
`vendor`, `status`, and money split — so vendors fulfil independently while the customer tracks one
order.

**Commission split.** Each vendor has a `commission_rate`. On checkout every line computes
`commission_amount` and `vendor_earning` from that rate, and the amounts are frozen onto the line —
changing a vendor's rate later never rewrites past earnings.

**Snapshots over joins.** Order lines copy the product title, image and price at purchase time, so
a later edit or deletion of the product does not corrupt order history.

**Status roll-up.** When a vendor moves one of their lines to `SHIPPED`, the parent order status is
recomputed from all its lines (`VendorOrderViewSet._sync_parent_order`).

## API map

### Auth — `/api/auth/`
| Method | Path | Purpose |
| --- | --- | --- |
| POST | `register/` | Create account, returns token pair + user |
| POST | `login/` | Email + password → token pair + user |
| POST | `refresh/` | Rotate access token |
| GET/PATCH | `me/` | Current user profile |
| POST | `change-password/` | Change password |
| CRUD | `addresses/` | Saved delivery addresses |
| GET | `admin/users/` | *(admin)* all accounts with order totals |

### Catalog — `/api/catalog/`
| Method | Path | Purpose |
| --- | --- | --- |
| GET | `products/` | Public catalog — filter, search, sort, paginate |
| GET | `products/<slug>/` | Product detail (increments view count) |
| GET | `products/featured/`, `products/trending/` | Curated rails |
| GET | `products/<slug>/related/` | Same category or same seller |
| GET | `products/facets/` | Brand list + price bounds for the filter sidebar |
| GET | `categories/` | Active categories with product counts |
| CRUD | `wishlist/`, `wishlist/toggle/` | Saved items |
| CRUD | `vendor/products/` | *(vendor)* own product management |
| CRUD | `admin/products/`, `admin/categories/` | *(admin)* oversight |

Product filters: `category`, `vendor`, `brand`, `min_price`, `max_price`, `min_rating`,
`in_stock`, `on_sale`, `is_featured`, `search`, `ordering`.

### Cart & orders — `/api/`
| Method | Path | Purpose |
| --- | --- | --- |
| GET/DELETE | `cart/` | Whole cart with computed totals |
| CRUD | `cart/items/` | Add / update quantity / remove (returns the full cart) |
| POST | `checkout/` | Cart → order, splitting lines per vendor |
| GET | `orders/`, `orders/<order_number>/` | Customer order history |
| POST | `orders/<order_number>/cancel/` | Cancel and restore stock |
| GET | `vendor/orders/` | *(vendor)* own order lines |
| POST | `vendor/orders/<id>/set_status/` | *(vendor)* advance a line |
| GET | `vendor/earnings/` | *(vendor)* payout breakdown by month |
| GET | `admin/orders/` | *(admin)* every order |

### Vendors — `/api/vendors/`
| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/`, `/<slug>/` | Public directory of approved shops |
| POST | `apply/` | Customer applies to open a shop (lands `PENDING`) |
| GET/PATCH | `me/shop/` | Vendor reads / edits their own shop |
| GET | `me/stats/` | Vendor dashboard figures |
| GET | `admin/shops/` | *(admin)* moderation queue |
| POST | `admin/shops/<id>/approve|reject|suspend/` | *(admin)* moderation actions |
| GET | `admin/stats/` | *(admin)* GMV, platform revenue, top vendors |

### Reviews — `/api/reviews/`
One review per user per product; `is_verified_purchase` is set automatically when the user has an
order line for that product. Saving a review refreshes the product's cached rating aggregate.

## Marketplace settings

Tunable in `config/settings.py`:

```python
PLATFORM_COMMISSION_RATE = 10.00   # fallback when a vendor has no rate
FREE_SHIPPING_THRESHOLD  = 999.00  # INR
SHIPPING_FLAT_RATE       = 49.00   # INR
TAX_RATE                 = 5.00    # percent (GST)
```

## Before deploying

- Move `SECRET_KEY` to the environment and set `DEBUG = False`
- Set a real `ALLOWED_HOSTS` and replace `CORS_ALLOW_ALL_ORIGINS` with `CORS_ALLOWED_ORIGINS`
- Switch `DATABASES` to Postgres and serve media from object storage
- Wire a real payment gateway — checkout currently marks non-COD orders `PAID` directly
