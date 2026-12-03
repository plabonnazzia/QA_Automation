# BUG-02: Promo BOOKLOVER truncates the discount instead of rounding half-up → 1-cent overcharge

| Field | Value |
|---|---|
| ID | BUG-02 |
| Component | Cart — promo discount (`bookhaven.server.cart_totals`) |
| Severity | **Medium** (money-accuracy defect; systemic — affects every non-integer 10% split) |
| Priority | P2 |
| Environment | BookHaven demo build (this repo), Chromium headless, 2026-12-03 |
| Status | Open — reproduced by `tests/test_bh_defects.py::test_promo_discount_uses_half_up_rounding` (xfail strict) |
| Evidence | `reports/evidence/bug-02-promo-rounding.png` (total shows **$40.46**, spec expects **$40.45**) |

## Summary
With promo `BOOKLOVER` (10% off) and a subtotal of **$44.95**, the correct discount is
449.5¢ → **450¢** under the spec's round-half-up rule, giving a total of **$40.45**. The app
truncates (`int(4495 * 0.10)` → 449¢), giving **$40.46** — the customer is overcharged 1¢.

## Steps to reproduce
1. Register, log in, add *Data Pipelines at Scale* ($44.95) to the cart.
2. Apply promo code `BOOKLOVER`.
3. Compare the Total row with the expected $40.45.

## Root cause (first principles)
`discount = int(subtotal * 0.10)` — `int()` **truncates toward zero** (449.5 → 449). The spec
requires ROUND_HALF_UP (449.5 → 450). Two independent mechanisms are wrong here:
1. **Rounding mode**: truncation is not half-up; it biases systematically against the customer
   (every fractional cent is lost from the discount).
2. **Binary float risk**: `4495 * 0.10` in IEEE-754 is `449.50000000000006`, so the value
   happens to sit just *above* the .5 boundary — but the same expression at other subtotals can
   land just *below* it (e.g. `667.5` stored as `667.49999999999994`), making results
   order/price dependent. Money must be computed with integer cents (or `Decimal`), never bare
   floats.

## Suggested fix
Compute in integer arithmetic with explicit half-up rounding, e.g.
`discount = (subtotal * 10 + 50) // 100` for a 10% promo, or generalize with
`Decimal(...).quantize(Decimal("1"), ROUND_HALF_UP)`.

## Impact analysis
Not cosmetic: the same truncation pattern inside a checkout path creates **invoice/ledger
mismatches** that are painful to reconcile and erode customer trust. Any auditor comparing
totals will flag it.

## Regression coverage
`xfail(strict=True)` linked to this report; the assertion pins the exact cent value $40.45.
