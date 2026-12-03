# BUG-05: Logout pops the user but keeps the session cart → cart leaks to the next user

| Field | Value |
|---|---|
| ID | BUG-05 |
| Component | Session lifecycle (`GET /logout`) |
| Severity | **High** (privacy/data-leak class; worst case: shared or public computer) |
| Priority | P2 |
| Environment | BookHaven demo build (this repo), Chromium headless, 2026-12-03 |
| Status | Open — reproduced by `tests/test_bh_defects.py::test_logout_clears_cart_for_next_user` (xfail strict) |
| Evidence | `reports/evidence/bug-05-cart-leak.png` (fresh user's cart already contains the previous user's item) |

## Summary
After user A adds a book and logs out, user B logging in **on the same browser** inherits A's
cart. Verified live: fresh user's `/cart` shows **1 item row** (spec expects 0).

## Steps to reproduce
1. Log in as user A, add *APIs for Humans* to the cart.
2. Click **Logout**, then register/log in as user B in the same browser session.
3. Open `/cart` — A's item is there.

## Root cause (first principles)
`logout()` only pops `session["user"]`/`session["name"]` — the cart key stays in the Flask
session cookie, so it survives the identity switch. The bug is a **state-ownership violation**:
cart state belongs to a user (or at least to one identity's lifetime), but the logout
transition does not reset state owned by that identity. Rule of thumb: *on any identity
transition (login/logout/switch), clear or re-key every piece of per-user state.*

## Suggested fix
`session.pop("cart", None)` and `session.pop("promo", None)` in `logout()`
(or `session.clear()` followed by re-flashing the logout message).

## Regression coverage
`xfail(strict=True)`; the test models the exact attack path (same browser, new identity) and
asserts the fresh user's cart is empty.
