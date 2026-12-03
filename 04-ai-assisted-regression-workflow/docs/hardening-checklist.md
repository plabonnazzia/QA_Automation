# Hardening Checklist — before any AI-generated test merges

Derived from the live review of `ai_drafts/test_ai_draft_v1.py` (9 of 11 tests wrong —
full analysis in `docs/ai-review-notes.md`). Use as a PR checklist.

## 1. Grounding
- [ ] Every assertion traces to a spec/AC line (cite the section in a comment).
- [ ] Anything plausible-but-unspecified is deleted or explicitly marked as a new
      requirement proposal — never merged as an assertion.
- [ ] Fixtures/enums/IDs used by tests exist in the real system (no invented catalog).

## 2. Determinism
- [ ] No `datetime.now()` / `date.today()` / `time.sleep()` / random without a seed.
- [ ] Clocks, randoms and third-party responses are injected parameters.
- [ ] Test passes with the same result at any hour, timezone, and calendar date.

## 3. Boundaries & equivalence classes
- [ ] Every numeric limit is tested at the limit, limit−1, limit+1, and mid-range.
- [ ] Both sides of every threshold (inclusive vs exclusive) are pinned.
- [ ] At least one invariant-style test (properties that must hold for *any* input).

## 4. Types & money
- [ ] Integer cents (or Decimal) for money; no float equality anywhere.
- [ ] Representations asserted (`isinstance(x, int)`), not just values.

## 5. Error contract
- [ ] Exception *types from the documented hierarchy* are asserted, imported for real.
- [ ] No matching on human-readable message strings.
- [ ] Negative side-effects asserted (state unchanged after a failed operation).

## 6. Mechanics
- [ ] No hard-coded sleeps; synchronization relies on explicit waits/expectations.
- [ ] No inter-test ordering dependencies; each test seeds the state it needs.
- [ ] Locators/selectors: semantic (test ids / roles), never generated CSS paths.
- [ ] Suite runs green twice in a row and red when the behavior is actually broken
      (mutation sanity-check: temporarily break the code and confirm the test notices).

## 7. Security angle
- [ ] User-controlled inputs exercised with hostile payloads (quotes, tautologies,
      oversized strings) — the AI rarely volunteers these unprompted.
