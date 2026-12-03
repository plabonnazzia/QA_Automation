# Project 03 Learning Guide — API & Database Validation (TaskFlow)

## Why the API runs as a real uvicorn server (not TestClient)

Tests speak HTTP with `requests` against a server bound to a free port — same transport as
production clients. TestClient bypasses the network stack and can hide real defects (header
casing, content-type negotiation, connection handling). The server boots in a background
thread from a session fixture; `server.should_exit = True` tears it down cleanly.

## The three-layer contract, per endpoint

`test_create_project_201_schema` asserts **201** (status), the presence of `id/name/
description/owner_id` (schema), and `owner_id == 1` (semantics). Splitting the three means a
failure pinpoints the broken layer immediately. `test_task_create_201_schema` additionally
asserts server-assigned defaults (`status == "open"`, `completed_at is None`) — defaults are
part of the contract even though the client never sends them.

## Why 409 vs 422 vs 401 (decision table in root guide §3.2)

- Duplicate project name → **409**: the payload is valid; the *world* moved on.
- Past due date / unknown assignee → **422**: the payload itself violates rules.
- Bad token → **401**, never 403 with detail: do not leak *which part* of the credential was
  wrong.

## BUG-API-01 anatomy (the star of this project)

`patch_task` executed `UPDATE …` and read the row back **on the same connection**, so the
response contained the new values ("read your own writes") — while the transaction was never
committed, so every other reader saw old data. The detector
(`test_patch_is_persisted_to_database`) does the only thing that can see the truth: it opens
an **independent** sqlite3 connection. Real before/after:

- Before: `assert 'Persist me please' == 'Persisted via PATCH'` → FAILED
  (`reports/report-before.html/json`)
- Fix: `conn.commit()` after the update + audit write
- After: 27/27 green (`reports/report.html/json`)

Generalization: whenever a write path exists, *verify the durable state, not the response*.
Responses are what the server **says**; the DB is what it **did**.

## Why an audit-log assertion belongs in the DB suite

`test_audit_log_written_on_completion` checks `audit_log` rows through SQL, not through an
`/audit` endpoint — if the audit write is in the same uncommitted transaction as the bug
above, an endpoint reading through the same connection would *also* lie. Independent
connections end-to-end.

## CHECK constraints as defense in depth

`test_check_constraint_blocks_invalid_status` inserts `status='cancelled'` directly via SQL
and expects `IntegrityError`. The point: a rule enforced only in FastAPI/Pydantic is lost the
day any script, migration, or colleague writes to the DB directly. The DB is the last writer
in the chain, so it must enforce the invariants that matter (status enum, title length).

## Seeding choices that make the suite deterministic

Seed users have fixed API keys; the seed DB is a fresh file per process boot; the blocked
seeded task lets `test_br2_blocked_task_cannot_be_completed` exercise a *seeded* state instead
of depending on PATCH (which was, at review time, the buggy path) — an intentional
decoupling of test setup from the operation under suspicion.
