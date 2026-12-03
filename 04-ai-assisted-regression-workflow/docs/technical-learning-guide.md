# Project 04 Learning Guide — AI-Assisted Regression Workflow (QuotePilot)

*(The full case study lives in docs/ai-review-notes.md; this guide explains the design
decisions in the engine and the hardened suite.)*

## Money as integer cents (spec §1.1) — the representation IS the test strategy

Binary floats cannot represent most decimal cents (0.1 = 0.1000000000000000055…). At scale,
float totals drift by fractions of a cent and comparisons fail unpredictably. The engine
therefore takes/returns **integer cents** and rounds with `Decimal(str(value)).quantize(...,
ROUND_HALF_UP)` at exactly three spec-named points (per-line, tier discount, tax). The
hardened suite asserts `isinstance(x, int)` — pinning the representation, not just the value.

Why `Decimal(str(value))`: the float 667.5 is stored as 667.49999999999994; feeding that raw
into Decimal would round DOWN despite the decimal-literal intent. Converting through `str`
recovers the decimal the programmer meant. This one detail is the difference between the AI
draft's truncation expectations and the spec's half-up rule — see flaw class F2.

## Injected clock (spec §3.5) — determinism as an API property

`validate_coupon(code, today)` takes the date as a parameter. Production passes
`date.today()`; tests pass any date they like. The alternative — patching
`datetime` inside tests — is possible but fragile (module import paths, timezone seams).
Clock injection converts time from a global hidden input into an explicit argument, which is
why the coupon tests can pin "valid ON the expiry day, invalid the day after" forever.

## The six flaw classes and where they bite

F1 units · F2 rounding · F3 boundaries · F4 invented behavior · F5 time coupling · F6
error-type coupling. The live draft run put real numbers on them: 9 of 11 tests wrong. The
hardened suite neutralizes each: spec-cited vectors (F2/F4), both-sides parametrized
boundaries 9/10 and 49/50 (F3), clock injection (F5), imported exception classes
`CouponNotFound`/`CouponExpired`/`InvalidCouponFormat` asserted as the `CouponError` family
(F6), integer-cents assertions (F1).

## Invariant tests: expectations that scale

Three parametrized carts run the same property checks — `0 ≤ discount ≤ subtotal`,
`total = taxable + tax`, `taxable = subtotal − discount`, all-int-non-negative. Invariants
are the cheapest high-coverage tests you can write: they encode the spec's §4 identity
relations and fail on *any* cart that violates them, including carts no one thought to test.

## Risk-based regression selection (regression_selector.py)

The mapping file `test_map.json` is deliberately tiny and reviewable: pattern → risk →
suites → *why*. Design decisions worth defending in an interview:

- **First matching rule wins** — ordering is semantic and documented in the file.
- **Unknown files default to medium/full-suite** — conservatism beats cleverness for an
  unseen change.
- **Docs-only changes select nothing** — explicit, so a reviewer can *see* that omission was
  reasoned, not forgotten.
- Output is a JSON artifact + a copy-pasteable pytest command, so the selection survives into
  CI logs and PR descriptions.

## The workflow, end to end

1. Change lands → `git diff --name-only base > changed.txt`
2. `python3 regression_selector.py --changed changed.txt` → suites selected + JSON report
3. AI drafts new tests (prompt P-2/P-3: spec attached, boundaries tabulated first)
4. Human reviews with P-5's classification rubric and the hardening checklist
5. Hardened tests merge; suite runs; invariant + boundary tests guard the change
