# BUG-03: Checkout with an empty cart creates a $0.00 order

| Field | Value |
|---|---|
| ID | BUG-03 |
| Component | Checkout (`POST /checkout`) |
| Severity | **High** (junk data in financial tables, downstream reporting/pipeline pollution) |
| Priority | P2 |
| Environment | BookHaven demo build (this repo), Chromium headless, 2026-12-03 |
| Status | Open — reproduced by `tests/test_bh_defects.py::test_empty_cart_checkout_is_blocked` (xfail strict) |
| Evidence | `reports/evidence/bug-03-empty-checkout.png` (order confirmed page with total **$0.00** and no items) |

## Summary
Submitting checkout with an empty cart redirects to an *order confirmed* page and persists an
order row with `total_cents = 0` and **zero order_items**. Spec (AC-6): checkout must reject
with *"Your cart is empty."* and keep the user on the cart page.

## Steps to reproduce
1. Register and log in (do **not** add anything to the cart).
2. Go to `/cart`, click **Checkout**.

## Observed (real run, 2026-12-03)
- POST `/checkout` → 302 → `GET /orders/1` → confirmation page rendered.
- Order total shown: **$0.00**; item rows: none.

## Root cause (first principles)
The endpoint computes totals from the (empty) cart and immediately inserts — there is **no
precondition guard**. Beyond the UI oddity, this is a **state-machine hole**: `orders` is
supposed to be reachable only from a `cart non-empty` state. Empty orders break the invariant
"every order has ≥ 1 item", which downstream consumers (reporting, fulfillment) implicitly
assume. Defensive design principle: *make illegal states unrepresentable* — guard clauses at
the entry point of every state transition.

## Suggested fix
First line of `checkout`: if the resolved cart is empty → `flash("Your cart is empty.")` and
redirect to `/cart` without touching the DB.

## Regression coverage
`xfail(strict=True)`; asserts the flash message *and* that the user remains on the cart page.
