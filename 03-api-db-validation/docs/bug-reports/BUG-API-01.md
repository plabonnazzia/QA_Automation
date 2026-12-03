# BUG-API-01: PATCH /tasks/{id} returns 200 with updated JSON but never persists (uncommitted transaction)

| Field | Value |
|---|---|
| ID | BUG-API-01 (seeded defect for the case study; fixed during the exercise) |
| Component | `taskflow/main.py::patch_task` |
| Severity | **Critical** (silent data loss — the API lies about durability) |
| Priority | P1 |
| Environment | TaskFlow demo build (this repo), 2026-12-03 |
| Status | **Fixed** — `conn.commit()` added; before/after reports preserved |
| Detection | `tests/test_tf_db.py::test_patch_is_persisted_to_database` — an *independent connection* test |

## Summary
The PATCH endpoint executed the UPDATE, read the row back on the **same connection**, and
returned 200 with the new values — "read your own writes" made the response look perfect.
But the transaction was never committed, so every *other* reader of the database (other
requests after the connection closed, background jobs, reports, restarts) still saw the old
value.

## How it was caught — and why API tests alone never would

All 15 HTTP-contract tests and 7 business-rule tests passed. The detector opens an
independent sqlite3 connection and compares durable state with the API's own response:

```
E   AssertionError: assert 'Persist me please' == 'Persisted via PATCH'
```

- **Before-fix run:** 1 failed, 26 passed → `reports/report-before.html/.json`
- **Fix:** one line — `conn.commit()` after the UPDATE + audit write
- **After-fix run:** 27 passed → `reports/report.html/.json`

## Root cause (first principles)
SQLite runs in deferred-transaction mode: writes on a connection are invisible to everyone
else until `commit()`. The connection itself *does* see its own uncommitted writes, which is
why read-back-then-respond testing through the same object can never detect this class of
bug. The general rule: **verify durable state through an independent reader, not through the
write path's own view.**

## Why this bug pattern is dangerous in production
- Symptoms are delayed and indirect: "the UI shows my change" (read-your-writes session) but
  "the nightly report is stale" / "my change vanished after restart".
- It passes every response-shaped test, code review focused on status codes, and smoke runs.
- It appears most often after refactors when `commit()` calls move out of helper functions,
  or when someone "removes redundant commits" for performance.

## Regression coverage
`test_patch_is_persisted_to_database` (and the DB suite generally) now guards the endpoint;
the before-fix report is kept as evidence of the failure signature.
