# BUG-01: Cart quantity update accepts zero and negative values → negative order totals

| Field | Value |
|---|---|
| ID | BUG-01 |
| Component | Cart — quantity update (`POST /cart/update`) |
| Severity | **Critical** (corrupts financial data; enables $0/negative checkout) |
| Priority | P1 |
| Environment | BookHaven demo build (this repo), Chromium headless, 2026-12-03 |
| Status | Open — reproduced by `tests/test_bh_defects.py::test_zero_and_negative_quantity_rejected` (xfail strict) |
| Evidence | `reports/evidence/bug-01-negative-quantity.png` |

## Summary
The quantity field on the cart page accepts any integer. Setting **qty = −2** makes the line
total, subtotal, and order total **negative (−$59.98)**, and the app then happily checks that
cart out. The spec (test-plan.md AC-4) requires `1 ≤ qty ≤ stock` with a visible validation
error for violations.

## Steps to reproduce
1. Register and log in (any user).
2. Add *The Pragmatic Coder* ($29.99) to the cart.
3. On `/cart`, set the quantity input to `-2` and click **Update**.
4. Observe the totals row.

## Expected vs actual
- **Expected:** server rejects the update with *"Quantity must be between 1 and available
  stock."* and leaves the quantity unchanged.
- **Actual:** totals render as −$59.98 (screenshot below); checkout proceeds and persists a
  negative-total order.

## Root cause (first principles)
`/cart/update` casts the form value straight to `int` and stores it — there is **no boundary
check at any layer**: not in the browser (no `min=`/`max=` attributes), not in the view, not in
a DB constraint. Server-side validation is the only kind an attacker cannot bypass, and it is
missing entirely. Any arithmetic downstream (discounts, tax, stock decrement) inherits garbage
input — this is why input validation belongs at the *boundary* of the system.

## Suggested fix
Validate server-side in `cart_update`: parse → range-check `1 <= qty <= book.stock` → on
failure `flash(...)` the error and redirect without mutating the session.

## Regression coverage
Marked `@pytest.mark.xfail(strict=True, reason="BUG-01 …")`. The test fails today (bug
present) and will **fail the suite** if the app is fixed without removing the marker, so the
bug can never silently regress or silently "disappear".
