# Technical Learning Guide — QA Portfolio Monorepo

*First-principles explanations of every mechanism used across the four projects, including the
real defects the suites caught during bring-up. Cross-references: per-project guides in each
`<project>/docs/technical-learning-guide.md`, run evidence in `docs/run-log.md`.*

---

## 1. Requirements vs. Implementation Verification

### 1.1 The trap: testing what the code does instead of what it must do

A test that asserts current behavior can never fail — it is a mirror, not a gate. The
discipline that separates QA from scripting is deriving expectations from an **independent
source of truth**: a spec, an acceptance criterion, a business rule. Every project here has
one, deliberately:

| Project | Source of truth | Artifact |
|---|---|---|
| 01 | Test plan with 8 acceptance criteria | `01-…/docs/test-plan.md` |
| 02 | Banking rules (lockout=3, page size=10, exact error copy) | `02-…/README.md` + guide |
| 03 | REST contract + business rules + DB invariants | `03-…/tests/*` docstrings |
| 04 | Authoritative pricing spec | `04-…/docs/spec.md` |

### 1.2 Deriving tests from requirements, mechanically

Take AC-4 in project 01: *"cart quantity must satisfy 1 ≤ qty ≤ stock"*. First principles:

1. **Find the interval.** Valid range `[1, stock]` with `stock = 8` for book 2.
2. **Enumerate equivalence classes.** Valid: `{1}`, `{2..stock−1}`, `{stock}`. Invalid:
   `{qty ≤ 0}`, `{qty > stock}`, `{non-numeric}`. Every member of a class *should* behave the
   same — so one representative per class suffices, which is what keeps suites small.
3. **Test the edges of each class, not the middle.** Bugs cluster at boundaries: `0`, `1`,
   `stock`, `stock+1`. That is why the suite pins `qty=8` (accepted — the valid edge) and
   `qty=-2`/`qty=0` (rejected — BUG-01, the invalid edge).
4. **Assert the observable contract, not internals.** For "rejected" the user-visible contract
   is an error message + unchanged totals — not "the function returned False".

The same derivation produced project 04's coupon boundaries: expiry semantics *"valid ON the
expiry date, invalid the day after"* (spec §3.3) yields exactly two tests at `2026-12-31` and
`2027-01-01`.

### 1.3 Happy path is one class among many

The four suites contain ~90 tests; fewer than 20 are happy paths. The rest are rejections,
boundaries, invariants, and security payloads — because *defect density is highest where
input meets a rule*, and that is also where interviews want you to reason.

### 1.4 When implementation and spec disagree

Project 04 formalizes the protocol: the AI draft was reviewed test-by-test against the spec,
and every failure was classified **test bug vs product bug** (all 9 were test bugs — the draft
had invented rules). Rule: *expectations need a citation; anything uncited is a proposal, not
an assertion.*

### 1.5 Case study: the suites caught real bring-up bugs

Writing the targets honestly produced genuine finds, each a lesson:

- **Flask session pitfall (project 01, found by `test_update_quantity_recalculates`).**
  Flask only re-serializes the session cookie when it *detects* a mutation. `session["cart"][id]
  = qty` mutates a dict *inside* the session in place; Flask's change detection keys on the
  top-level object being replaced, so the edit was silently dropped and totals never updated.
  Fix: `session.modified = True`. Lesson: **serialization boundaries hide in-place edits** —
  the same class of bug as a DB row cached outside a transaction.
- **Seed data FK violation (project 03).** Two seeded tasks referenced project ids that did
  not exist; `PRAGMA foreign_keys = ON` correctly rejected them at boot. Lesson: enabling
  integrity checks surfaces bad fixtures immediately — keep FK enforcement ON *everywhere*,
  including seeding.
- **Test-module name collision (monorepo).** `from conftest import add_to_cart` resolved to
  the *wrong project's* conftest because pytest imports every `conftest.py` under the same
  module name. Fix: uniquely-named helper modules (`bh_steps.py`, `tf_dbtools.py`). Lesson:
  in a monorepo, module names are global — prefix or namespace everything.
- **Shared browser context (evidence script).** BUG-05's deliberate session leak contaminated
  the screenshots of subsequent journeys. Fix: fresh context per journey. Lesson: **isolation
  is a property you must preserve in scripts, not just suites.**
- **Playwright asyncio-loop collision (root `conftest.py`).** One `pytest` process running
  projects 01+02 errored all of 02 with "Playwright Sync API inside the asyncio loop": the
  sync API keeps a main-thread asyncio loop running for the whole life of its context
  manager, and 01's session-scoped context was still suspended at `yield` when 02's started.
  Fix: exactly one session-scoped `browser` fixture at the repo root, inherited by both UI
  projects. Lesson: **a sync-API context that spans a fixture `yield` holds a process-wide
  resource — scope such resources once per process, not once per project.**

---

## 2. Page Object Model & UI Automation Mechanics

### 2.1 Why POM exists (the first-principles argument)

A UI test has three concerns tangled together: *how to reach a state* (navigation), *how to
act* (click/fill), and *what must be true* (assertions). When these live inline in 30 tests,
any markup change edits 30 files — the classic O(n) maintenance blow-up. POM's insight is
caching: each page's interaction vocabulary is implemented **once** in a page object; tests
consume intent (`accounts.open_transfer()`), not DOM plumbing. When the UI changes, you edit
one class; when the business rule changes, you edit the test. Two orthogonal axes of change,
two separate files.

### 2.2 Locator strategy — ranked, with reasons

1. **`data-testid` (used throughout).** A test-only hook: stable under styling/copy changes,
   greppable, and it makes automation a *product decision* (the team explicitly promises this
   surface to tests). Cost: requires app buy-in.
2. **ARIA roles + accessible names** (`get_by_role("button", name="Log in")`): best for
   a11y-contract tests; can lag on legacy markup.
3. **Text**: good for asserting user-visible copy; brittle if copy is decorative.
4. **CSS/XPath to structure**: last resort — couples tests to implementation details the user
   never sees.

What makes a locator *flaky* is not the syntax but **ambiguity** (matching N elements) and
**distance from the user's mental model** (matching `<div class="col-md-4">`).

### 2.3 Synchronization: why `sleep()` is always wrong

The UI is asynchronous: after a click, the DOM changes *eventually*. Two failed strategies:

- **Fixed sleep:** too short → flake (element not there yet); too long → suite wastes
  minutes. And it fails precisely under load — the environment where you need tests most.
- **Hand-rolled retry loops:** re-implements what the framework already does, with new bugs.

Playwright's model is *awaitability*: every action auto-waits for the element to be visible,
stable, and enabled; `expect(locator).to_have_text(...)` **retries the assertion** against the
live DOM until the timeout. The suites therefore contain zero sleeps and zero explicit waits —
waiting is declarative ("this text must appear within 5 s") instead of procedural ("sleep 2 s
and hope").

The subtle flake this eliminates: assertions that check state *once* race the network. A
retried `expect` converts that race into a bounded wait. When an assertion is *not* retried
(e.g. Python's `assert loc.inner_text() == "x"`), you reintroduce the race — which is why the
POM methods wrap everything in `expect`.

### 2.4 Separating actions from assertions — and why tests read like journeys

In project 02, a transfer test reads:

```python
accounts = transfer.fill("ACC-2001", "ACC-2002", "150.25", "Rent share").submit()
expect(accounts.page.get_by_test_id("flash")).to_contain_text("Transfer of $150.25 … completed")
```

The *action* (fill/submit) and the *oracle* (flash text) are different objects from different
layers. Benefits you can point to in an interview:

- **Refactor safety:** renaming a button edits `TransferPage` only.
- **Oracle clarity:** a reviewer sees the business assertion in one line, not buried in DOM
  calls.
- **Return-the-next-page convention:** methods return the page the app actually navigated to
  (`login()` → `AccountsPage` or `LoginPage`), so the suite mirrors real navigation and
  type-checks against wrong-page assumptions.

### 2.5 Isolation mechanics

Each test gets a **fresh browser context** (new cookie jar → new server session). Server-side
state is isolated by *data partitioning* instead of reboots: lockout tests use dedicated user
`carol` (whose state no other test depends on), pagination tests read `alice`'s seeded 35
transactions, transfer tests mutate `bob`'s balances and assert **deltas** (before/after)
rather than absolute values — so test order can never corrupt expectations.

---

## 3. API & Database Validation Mechanics

### 3.1 The three layers of a REST contract — each can be wrong independently

1. **Status code** — routing + policy layer (`201` created vs `409` conflict vs `422` invalid).
2. **Body schema** — field names/types present (`id`, `owner_id`…). Pydantic enforces inbound;
   the tests enforce outbound, because the client only sees the response.
3. **Body semantics** — values that are *correct-shaped but wrong* (`status: "done"` on a task
   that was never completed).

Project 03 pins all three per endpoint. Why `409` and not `422` for double-completion? The
request is *well-formed* (422 means malformed) but *conflicts with current state* — REST's
semantic distinction between "you sent garbage" and "the world has moved on". Using them
interchangeably forces clients to parse prose to decide what to do.

### 3.2 Status codes as a decision tree (what the tests assert)

| Situation | Code | Rationale |
|---|---|---|
| Resource created | 201 | location semantics; tests assert 201 **and** the body |
| Auth missing/invalid | 401 | identity unknown — never leak *why* (401 on bad key, not 403) |
| Well-formed but violates a rule | 422 | schema/business validation failure |
| Valid request, state conflict | 409 | blocked-task completion, duplicate name |
| Missing resource | 404 | existence failure, after auth (id existence is not leaked pre-auth) |

### 3.3 Why DB tests must open an *independent* connection

The seeded cross-layer bug (BUG-API-01) is the deepest lesson in this repo. `PATCH /tasks/{id}`
updated the row, read it back, returned 200 with the new values — and **never committed**.
SQLite's default transaction mode means the write sat in the connection's private view:

- The same connection *sees its own uncommitted writes* ("read your own writes") → the API's
  response looked perfect.
- Every **other** connection saw the pre-PATCH row → the database had silently diverged.

The test that catches this does the one thing an API-level test cannot: it opens an
**independent connection** (`tests/tf_dbtools.db_query`) and asks the database directly.
This is exactly how you diagnose the production version of this bug: "the UI shows the change,
the report doesn't" → check durability at the storage layer, not the API layer. The before/after
runs are preserved in `reports/report-before.*` and `reports/report.*` — a real failure
signature (`'Persist me please' == 'Persisted via PATCH'`) and the one-line fix (`conn.commit()`).

### 3.4 Defense in depth: what each layer guarantees

- **HTTP layer:** rejects malformed/unauthorized input → protects UX and rate of abuse.
- **API validation (Pydantic):** types, lengths, enums → protects the DB from structurally bad
  rows.
- **DB constraints** (`NOT NULL`, `UNIQUE`, `CHECK`, `FK`): the last line of defense that
  holds even against *rogue clients* writing directly to the DB — `test_check_constraint_
  blocks_invalid_status` proves a raw `INSERT` of status `'cancelled'` raises
  `IntegrityError`. If a rule is money- or integrity-critical, it must exist in **both** the
  app and the schema, because each layer fails independently.
- **`PRAGMA foreign_key_check`** as a periodic audit: FKs only protect when they are *enabled
  per connection* (SQLite's default is OFF — an entire class of silent orphans comes from that
  default alone).

### 3.5 Diagnosing mismatches across layers (the method)

When API and DB disagree, walk the write path in order — the failure lives at the first layer
whose guarantee is broken:

1. **Wire:** did the request reach the server? (server logs, HTTP access log)
2. **Validation:** was it rejected? (`4xx` — then the DB is *fine* and the client is wrong)
3. **Business logic:** did the transaction run at all? (audit rows, app logs)
4. **Commit:** did it *durably* commit? (`conn.commit` present? DB tests with independent
   connection — BUG-API-01 lives here)
5. **Read path:** is a different connection serving stale data? (connection pooling, caching)

---

## 4. AI-Assisted Testing & Code Review

*(Full case study: `04-…/docs/ai-review-notes.md`; prompts: `docs/prompt-library.md`.)*

### 4.1 The empirical result to anchor on

An LLM asked to "write a pytest suite" **without the spec** produced 11 tests: **2 correct,
9 wrong** — truncation instead of half-up rounding, exclusive instead of inclusive thresholds,
a hallucinated 15% discount tier, case-insensitive coupons that don't exist, `KeyError`
instead of the documented `CouponError` family, and a `date.today()` time bomb. None of the
9 failures were product bugs; all were *confident, plausible fictions*.

### 4.2 Why AI drafts fail this way (mechanism, not moralizing)

- The model optimizes for *plausibility* against patterns in its training data, not for
  fidelity to a document it never saw. Gap-filling produces statistically-average rules
  ("most discount tables have more tiers; most thresholds are exclusive; most APIs raise
  ValueError").
- Tests are the perfect hiding place for such errors: a wrong assertion **passes** if the
  model's fiction is consistent with its own expectations of the output — or fails in ways
  that look like product bugs.
- Time coupling (`date.today()`) passes on the day of generation and rots silently — the
  worst failure mode because CI stays green until the calendar does the damage.

### 4.3 The review→harden→verify loop (what the project demonstrates)

1. **Run the draft as-is** — the failures are a free checklist of assumption classes
   (F1 units, F2 rounding, F3 boundaries, F4 inventions, F5 time, F6 error-coupling).
2. **Classify each failure:** test bug vs product bug — *with the spec as referee*.
3. **Harden with the checklist** (`04-…/docs/hardening-checklist.md`): spec citations per
   assertion, both-sides boundaries, injected clocks, exception families, invariant tests.
4. **Verify by mutation:** a good suite must go red when the code breaks. The hardened suite
   fails against any engine that truncates instead of half-up rounds — that is its point.

### 4.4 Where AI genuinely helps (and the prompts that unlock it)

Drafting *shape* (structure, fixtures, parametrize scaffolding), expanding boundaries once a
human names the thresholds (P-3), producing error-contract tables (P-4), and acting as a
critic with a classification rubric (P-5). The pattern: **AI widens, human decides.**

### 4.5 Selectors and locators from AI: an extra warning

Generated CSS/XPath paths mirror the current DOM — they are correct the day they are written
and wrong the day a developer renames a class. The hardening checklist forbids them: rewrite
to test-ids/roles before merge, because locator rot is invisible in review (it looks like
working code) and surfaces as flake later.

---

## 5. Failure Diagnosis & Interview Walkthrough

### 5.1 Reading a failure like an engineer

Playwright's failure output (real example from this repo's bring-up):

```
Locator expected to have text '$89.97'
Actual value: $29.99
Call log: 14 × locator resolved to <td data-testid="cart-line-1">$29.99</td>
```

Decompose it: *expected vs actual* tells you **what** diverged; *14 × locator resolved*
tells you the element **was** there and stable (so not a wait/locator problem — an app-behavior
problem). The 14 retries also rule out a race: the value sat at $29.99 for the full 5 s. That
reasoning chain — not the traceback itself — is what found the Flask `session.modified` bug.

A triage order for any red test:

1. **Reproducible?** Re-run alone, then in suite order. Alone-green = ordering/isolation bug
   (see §1.5's conftest lesson).
2. **Environment or code?** Does the same flow work manually? (BUG-04's 500 reproduces in
   curl → product, not test.)
3. **Expected-vs-actual semantics:** is the *assertion* derived from the spec (→ suspect the
   app) or from the code's current behavior (→ suspect the test)?
4. **Evidence:** screenshots, HAR, server logs — this repo attaches them to every bug report
   (`reports/evidence/*.png`).

### 5.2 Product bug vs flake vs test bug

| Signal | Product bug | Environment flake | Test bug |
|---|---|---|---|
| Fails deterministically on manual repro | ✔ | ✘ | ✘ (manual flow is fine) |
| Fails ~sometimes, passes on retry | possible (race) | ✔ | ✘ |
| Fails only in suite order | possible (state leak) | ✔ | ✔ (shared fixtures) |
| Assertion contradicts spec | ✔ if code wrong | — | ✔ if spec right |
| Stack trace inside app code | ✔ | — | — (trace in fixture/test code) |

The five seeded BookHaven bugs are all deterministic product bugs — their xfail markers are
the durable record. BUG-API-01 is the subtlest kind: the API test suite is 100% green while
the system is broken, which is precisely why independent DB tests exist.

### 5.3 The 60-second interview walkthrough of each project

- **01 — E2E case study:** "I derived 8 acceptance criteria into equivalence classes and
  boundaries, automated the happy paths with Playwright, and found 5 defects — including a
  SQL injection reachable from the search box and a 1-cent money-rounding defect. Each has a
  bug report with screenshot evidence and a strict-xfail regression guard that fails CI if
  the bug returns."
- **02 — POM:** "A banking portal suite where the page objects model user intent, all
  synchronization is Playwright's auto-waiting (zero sleeps), and data isolation is by
  partitioned users and delta assertions — 18 tests, stable, order-independent."
- **03 — API + DB:** "The suite pins the REST contract at three layers — status, schema,
  semantics — plus business rules, then verifies persistence through *independent database
  connections*. That design caught a seeded bug where PATCH returned 200 and updated nothing
  durable; I preserved the before/after reports."
- **04 — AI-assisted:** "I generated an unreviewed AI suite deliberately, ran it (2/11
  correct), classified every failure into six flaw classes, then hardened it against the spec
  into 34 passing tests with invariant properties, injected clocks, and a mutation-checked
  oracle. Plus a risk-based regression selector that maps changed files to suites."

### 5.4 What to emphasize when asked "how do you prevent flaky tests?"

The honest, layered answer this repo embodies: (1) test-ids over structural selectors;
(2) declarative retried assertions instead of sleeps; (3) fresh browser contexts per test;
(4) data partitioning and delta assertions instead of absolute values; (5) deterministic
targets (fresh DB per boot, seeded RNG); (6) treating an intermittent failure as a *bug in
isolation* first — reproducible twice is flake, reproducible on main is a P1.
