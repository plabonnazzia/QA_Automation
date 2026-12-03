# AI Test-Draft Review Notes — quote_engine v1 draft (runs of 2026-12-03)

**Draft under review:** `ai_drafts/test_ai_draft_v1.py` (LLM output, unreviewed)
**Real run result:** `9 failed, 2 passed` (see `reports/report-ai-draft.html` / `.json`)
**Hardened replacement:** `tests/test_qp_engine.py` → `34 passed` (see `reports/report.html`)

The draft was produced from the prompt in `docs/prompt-library.md` P-1 **without** attaching
`docs/spec.md` — deliberately, because that is how AI tests are often generated in practice.
Every failure below is classified with a *flaw class* so the lesson generalizes beyond this
engine.

## Failure-by-failure review

| # | Draft test | Real outcome | Class | Verdict | Spec-correct replacement |
|---|---|---|---|---|---|
| 1 | `test_bronze_discount_rate` asserts `== 99.95` | FAILED — engine returns `100` | **F1 units confusion** (dollars/floats vs integer cents) | Test bug | §1.1 money is integer cents; §2.1 example: 99.95 → half-up → **100** |
| 2 | `test_gold_discount_truncates` asserts `667` | FAILED — engine returns `668` | **F2 rounding drift** (assumed truncation) | Test bug | §1.2 the only rounding rule is ROUND_HALF_UP (667.5 → 668) |
| 3 | `test_bulk_discount_starts_after_10_units` asserts `pct(10) == 0` | FAILED — returns `5` | **F3 boundary semantics** (assumed exclusive threshold) | Test bug | §2.2 thresholds are inclusive: qty 10 ⇒ 5% |
| 4 | `test_bulk_50_units_gets_15_percent` asserts `15` | FAILED — returns `10` | **F4 invented behavior** (hallucinated 15% tier) | Test bug | §2.2 defines only 0/5/10% — no 15% exists |
| 5 | `test_compute_total_rounds_tax_down` asserts total `4277` | FAILED — engine returns `4278` | **F2 again**, now inside the total (tax truncated) | Test bug | §2.3 tax is half-up once: half-up(279.86) = 280 |
| 6 | `test_expired_coupon_still_accepted` (uses `date.today()`) | FAILED — `CouponExpired` raised | **F5 time coupling** + ignored expiry | Test bug | §3.3 OLD10 expired 2025-01-31; §3.5 inject the clock |
| 7 | `test_coupon_format_is_case_insensitive` | FAILED — `InvalidCouponFormat` | **F4 again** (invented case-insensitivity) | Test bug | §3.1 format is uppercase-only |
| 8 | `test_unknown_coupon_is_key_error` (`pytest.raises(KeyError)`) | FAILED — `CouponNotFound` raised | **F6 error-type coupling** (guessed impl detail) | Test bug | §3.4 errors are `CouponError` subclasses, deliberately NOT KeyError |
| 9 | `test_bad_format_coupon_is_value_error` (`pytest.raises(ValueError)`) | FAILED — `InvalidCouponFormat` | **F6 again** | Test bug | same as #8 |
| 10 | `test_none_tier_no_discount` asserts `0` | PASSED | — | OK (kept, tightened) | correct per §2.1 |
| 11 | `test_bulk_below_threshold_no_discount` asserts `pct(9) == 0` | PASSED | — | OK (kept, widened) | correct per §2.2 |

**Score: 2/11 tests were correct; 9 encoded plausible-sounding fictions.**
None of the 9 failures indicate product bugs — the engine matches the spec; the *expectations*
were wrong. That is the signature risk of AI-generated assertions.

## Flaw classes (generalized)

- **F1 — units/representation confusion.** LLMs mix dollars/cents, floats/ints, °C/°F. Fix:
  pin representations in the prompt AND assert `isinstance(x, int)`.
- **F2 — rounding assumption drift.** Truncation, banker's rounding and half-up all
  "look right". Fix: quote the spec's rounding rule verbatim in the assertion comment and use
  the spec's own worked examples as test vectors.
- **F3 — boundary semantics.** Exclusive vs inclusive thresholds is the single most common
  off-by-one in generated tests. Fix: always test *both sides* of the boundary (9/10, 49/50).
- **F4 — invented behavior.** With no spec attached, the model fills gaps with plausible
  defaults (a 15% tier, case-insensitive coupons). Fix: attach the spec; anything not in it is
  a test bug, not a product bug.
- **F5 — time coupling.** `date.today()`/`datetime.now()` makes tests nondeterministic — they
  pass today and rot later. Fix: dependency-inject the clock; freeze it in tests.
- **F6 — error-type coupling.** Guessing `KeyError`/`ValueError` couples tests to
  implementation internals. Fix: assert the *contract* (spec-named exception families), import
  the real classes, and never match on message strings alone.

## Hardening decisions applied (→ tests/test_qp_engine.py)

1. Every expectation cites a spec section; two tests use the spec's own worked examples
   (4495→450, 4450→668, 1999→100) as vectors.
2. Parametrized boundary sweeps: qty 1, 9, 10, 49, 50, 51, 1000.
3. Invariant tests (spec §4): `0 ≤ discount ≤ subtotal`, `total = taxable + tax`, all-ints,
   run over multiple carts — catches classes F1/F2 *generically*.
4. Injected clock: every coupon test passes an explicit `today`; nothing can rot with time.
5. Error contract: `CouponNotFound` / `CouponExpired` / `InvalidCouponFormat` imported and
   asserted as the spec's `CouponError` family.
6. Structural asserts: `isinstance(..., int)` for money, deterministic fixtures, zero sleeps.

## Reviewer's rule of thumb

> Treat AI test output like a junior engineer's PR with great velocity and no spec memory:
> merge the *shape*, verify every *expectation*, delete anything the spec cannot justify.
