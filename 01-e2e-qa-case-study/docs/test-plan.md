# BookHaven — QA Test Plan (Project 01: E2E QA Case Study)

## 1. Scope

**In scope:** the customer journey on the BookHaven web storefront —
registration, login/logout, catalog browsing & search, cart management
(add / update quantity / promo codes), checkout, and order history —
verified both by automated Playwright E2E tests and structured
exploratory testing.

**Out of scope:** payment gateway integration (mock app charges $0 real
money), performance/load testing, accessibility audit (tracked separately),
admin/back-office pages (not implemented).

## 2. Business rules under test (acceptance criteria)

| ID | Rule | Verified by |
|----|------|-------------|
| AC-1 | Email must be syntactically valid, unique (case-insensitive); password ≥ 8 chars | `test_register_short_password_rejected`, `test_duplicate_email_rejected` |
| AC-2 | Registered user can log in and out; session shows the user's name | `test_register_login_logout_cycle` |
| AC-3 | Cart line total = unit price × qty; subtotal = Σ line totals; total = subtotal − discount | `test_add_item_and_cart_math`, `test_update_quantity_recalculates` |
| AC-4 | Cart quantity must satisfy **1 ≤ qty ≤ stock**; violations are rejected with a visible error | `test_boundary_qty_equals_stock_is_accepted` (valid edge) + BUG-01 test (invalid edge) |
| AC-5 | Promo `BOOKLOVER` = 10% off, **rounded half-up to the nearest cent**; expired/unknown codes rejected | BUG-02 test (contract) |
| AC-6 | Checkout requires a non-empty cart and persists an order with items and a correct total | `test_checkout_creates_order` + BUG-03 test (empty-cart guard) |
| AC-7 | Search accepts any input: no matches → friendly "no results"; **never HTTP 500**; must not be SQL-injectable | `test_search_filters_results`, `test_search_no_results_is_graceful` + BUG-04 test |
| AC-8 | Cart state must not survive logout into another user's session | BUG-05 test |

## 3. Boundary & equivalence-class analysis (why these values)

For cart quantity (AC-4) the valid interval is `[1, stock]`:

- **Valid equivalence classes:** 1 (minimum), typical value (2–5), stock (maximum edge).
- **Invalid classes to probe:** `0` (just below the min), `-1`/`-2` (negative),
  `stock + 1` (overselling), non-numeric (`"abc"`), empty string.

For promo rounding (AC-5) the interesting inputs are subtotals where
`subtotal × 10%` is **not** an integer number of cents — e.g. `$44.95 → 449.5¢`
— because that is where truncation and half-up rounding diverge. A happy-path
total like `$59.98 × 10% = 599.8¢` also diverges, so *any* promo test with a
real price exercises the rounding seam.

For search (AC-7) we probe: benign word, gibberish (no results), and the two
canonical SQL-meta inputs — a quote character (`'`) and a tautology payload
(`' OR '1' LIKE '1`).

## 4. Test approach

1. **Automated E2E (Playwright, headless Chromium):** `tests/test_bh_happy.py`
   guards the spec; `tests/test_bh_defects.py` reproduces every found bug as a
   strict `xfail` (fails today, CI-fails if the bug silently returns).
2. **Exploratory sessions:** 3 charters — (a) cart arithmetic & boundaries,
   (b) authentication & session lifecycle, (c) search input fuzzing.
3. **Evidence:** every defect test screenshots the live UI into
   `reports/evidence/`; `scripts/capture_evidence.py` re-runs the journeys
   standalone.

## 5. Entry / exit criteria

- **Entry:** app boots, catalog renders, registration works.
- **Exit:** all happy-path tests pass; every discovered defect has a bug
  report with repro steps, evidence, severity, and root cause; no untriaged
  failures in the report.

## 6. Defect log conventions

Bugs are IDs `BUG-01…BUG-05` (see `docs/bug-reports/`). Severity scale:
Critical (data loss/money wrong/security), High (feature broken), Medium
(feature usable but incorrect output), Low (cosmetic). A failing automated
test that matches a filed bug is marked `xfail(strict=True, reason="BUG-xx …")`
rather than deleted — the suite keeps documenting the bug until it is fixed.
