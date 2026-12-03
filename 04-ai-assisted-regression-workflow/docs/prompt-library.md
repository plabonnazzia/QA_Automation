# Prompt Library — AI-Assisted Testing (project 04)

Prompts actually used in this project, with the reasoning behind each design choice.
Variables in `{curly braces}`.

## P-1 — Generate the first draft (deliberately spec-less; see ai-review-notes.md)

```
You are testing the Python module at <paste code>. Write a pytest suite covering:
discount tiers, bulk quantity discounts, tax computation, and coupon validation.
Include happy paths, boundaries, and error handling. Use plain pytest, no fixtures
beyond what you need.
```

**Why it works:** unconstrained prompts reveal the model's *default assumptions* — exactly the
assumptions a reviewer must probe. Run the draft, triage every failure into
test-bug vs product-bug, and you have a review checklist for free.

## P-2 — Spec-grounded regeneration (the fix for F4 "invented behavior")

```
Attached: spec.md (authoritative) and quote_engine.py (implementation).
Write pytest tests whose every expectation is derivable from spec.md. Cite the spec
section in a comment above each assertion. If the code and spec disagree, DO NOT pick
a side — emit a test marked xfail(reason="spec conflict: <section>") and list the
conflict separately.
```

**Why:** forcing per-assertion citations makes review mechanical — an assertion without a
section reference has no justification to exist. The xfail-escape hatch prevents the model
from silently "averaging" between spec and implementation.

## P-3 — Boundary expansion (the fix for F3)

```
For each numeric threshold or validation limit in the attached spec, generate a
parametrized pytest case containing: the exact boundary value, one below it, one above
it, and a typical mid-range value. Output one table of [input, expected] rows per
threshold before writing the test code.
```

**Why:** making the model *tabulate* boundaries before coding forces the both-sides coverage
that drafts systematically miss (9/10, 49/50 in this project).

## P-4 — Error-contract tests (the fix for F6)

```
For the attached module, list every public function's failure modes as a contract table:
trigger input -> exception type (from the module's exception hierarchy, not built-ins)
-> side effects that must NOT happen. Then generate tests asserting exactly that table.
Do not match on error message text.
```

**Why:** message-string assertions break on any copy change; exception *families* are the
stable public contract. Asking for "side effects that must NOT happen" also elicits
negative assertions (e.g. balance unchanged after failed transfer).

## P-5 — Test critic (second pair of eyes)

```
You are reviewing a pytest suite against the attached spec. For each test, classify:
[A] expectation derivable from the spec (cite section), [B] plausible but UNSPECIFIED,
[C] contradicts the spec, [D] tautological (would pass on broken code). Output the
classification table first; do not rewrite tests yet.
```

**Why:** separation of critique from rewriting prevents the model from rationalizing weak
assertions while it edits them. Class [D] hunts the worst failure mode: tests that can never
fail.

## P-6 — Refactor/hardening pass (applied to produce tests/test_qp_engine.py)

```
Apply this checklist to the draft suite: (1) integer cents only, no float equality;
(2) parameterize every boundary with both sides; (3) inject all clocks/dates as
parameters; (4) assert exception types via imported classes, never messages;
(5) add invariant tests over a sweep of inputs; (6) no sleeps, no ordering
dependencies between tests. Show a diff-style before/after for each change.
```

## Anti-patterns observed in the wild (do not copy)

- "Write tests for this code" with no spec, then merging green output — green means the
  *draft's own fictions* compiled, nothing more.
- Asking the AI to "fix failing tests" against the implementation as ground truth — that
  trains the suite to bless whatever the code currently does (spec amnesia).
- Letting the model invent mock return values for integration tests — mocks then encode
  imagined behavior and the test verifies the imagination.
