# Project 01 Learning Guide — E2E QA Case Study (BookHaven)

*Root guide (`docs/technical-learning-guide.md`) covers the general principles; this file
explains the concrete decisions in THIS project's code.*

## Why these acceptance criteria (test-plan.md AC-1..AC-8)

Each AC maps to a *rule that can be violated in exactly one observable way* — that is what
makes it testable. AC-4 ("1 ≤ qty ≤ stock") produces two valid-edge tests (`qty=1`,
`qty=stock=8`) and one invalid-edge probe (`qty=-2`, `qty=0`). The invalid-edge test is the
one that found BUG-01; note it asserts the **error message and unchanged totals** — the
user-visible contract — rather than any internal state.

## Locator decisions

Every interactive element carries `data-testid` (`add-1`, `cart-qty-1`, `cart-total`…).
Rationale (root guide §2.2): test-ids decouple the suite from presentation. The catalog rows
are located with a **prefix selector** `[data-testid^='catalog-book-']` to count search
results — robust because the id encodes the row's identity, not its CSS position.

## Synchronization decisions

- After `add` → `expect(page.get_by_test_id("cart-table")).to_be_visible()` inside the shared
  `add_to_cart` step: one authoritative wait per navigation instead of scattered sleeps.
- Totals assertions use `expect(...).to_have_text("$40.45")` — Playwright retries against the
  live DOM (root guide §2.3). Exact-string match on money values is deliberate: a subtotal
  that momentarily shows a stale value must not pass.

## Why xfail(strict=True) instead of skipping

A skipped test is documentation; an xfail test is a **live guard**. Each defect test asserts
spec behavior and today fails for exactly the documented reason. `strict=True` means an
unexpected pass (someone fixed the app) *fails the suite* until the marker is removed — so
the bug log can never silently drift from reality. This is the standard "known-defect
quarantine" pattern; it keeps `--exitfirst` CI runs meaningful while bugs are open.

## The session.modified bring-up bug (why totals tests exist)

`test_update_quantity_recalculates` failed on first run: update set qty=3 but the total stayed
$29.99. Playwright's failure log showed the element present and stable at the wrong value —
ruling out locator/wait issues and pointing at server state. Root cause: Flask does not
re-serialize the session cookie on in-place dict edits. Lesson recorded in root guide §1.5.

## Exploratory charters

1. **Cart arithmetic & boundaries** — found BUG-01, BUG-02 (the class boundary where
   truncation and half-up diverge: subtotals whose 10% is not an integer cent).
2. **Auth & session lifecycle** — found BUG-05 (state ownership across identity transitions).
3. **Search input fuzzing** — found BUG-04 (quote char → 500; tautology → full catalog).
Each charter is one *risk area*, not a random crawl — exploratory testing is hypothesis-driven.
