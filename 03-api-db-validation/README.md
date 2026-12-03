# 03 — API & Database Validation: TaskFlow

![Python](https://img.shields.io/badge/Python-3.13-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white)
![Tests](https://img.shields.io/badge/tests-27-9B9B9A)
![Before fix](https://img.shields.io/badge/before_fix-1_failed/26_passed-red)
![After fix](https://img.shields.io/badge/after_fix-27_passed-success)
![Cross-layer bug](https://img.shields.io/badge/BUG--API--01-caught_&_fixed-critical)

> [!IMPORTANT]
> A FastAPI + SQLite task-management API whose `PATCH /tasks/{id}` was seeded with a subtle
> cross-layer bug: it returned **200 with the updated JSON** while never committing the
> transaction — the database kept the old value. The API-level tests were **100% green**;
> only the independent-connection DB suite caught it. Both runs are preserved below.

## The bug, demonstrated (real runs, 2026-12-03)

```mermaid
sequenceDiagram
    participant T as Test (requests)
    participant API as PATCH /tasks/4 (FastAPI)
    participant C as SQLite connection
    participant DB as DB file (independent reader)
    T->>API: PATCH {"title": "Persisted via PATCH"}
    API->>C: UPDATE tasks SET title=... WHERE id=4
    Note over C: no commit (BUG-API-01)
    API->>C: SELECT ... (same connection)
    C-->>API: row with NEW title
    API-->>T: 200 {"title": "Persisted via PATCH"}  ✅ looks perfect
    T->>DB: SELECT title FROM tasks WHERE id=4  (own connection)
    DB-->>T: "Persist me please"  ❌ old value
```

| Run | Command | Result | Report |
|---|---|---|---|
| **Before fix** | `pytest tests` | **1 failed, 26 passed** — failure: `assert 'Persist me please' == 'Persisted via PATCH'` | [`reports/report-before.html`](reports/report-before.html) |
| **After fix** (`conn.commit()` — one line) | `pytest tests` | **27 passed** | [`reports/report.html`](reports/report.html) |

## Three test layers, three different guarantees

| File | Layer | Asserts | Tests |
|---|---|---|---|
| `test_tf_api.py` | HTTP contract | status (201/401/404/409/422), body **schema**, body semantics | 15 |
| `test_tf_business.py` | Business rules | BR-1 new tasks are open · BR-2 blocked ⇒ cannot complete (409) · BR-3 no double-completion · BR-4 `completed_at` stamp · BR-5 project delete cascades · status filter | 7 |
| `test_tf_db.py` | Durable state | PATCH **persists** · completion state · audit rows · cascade rows gone · `PRAGMA foreign_key_check` clean · CHECK constraint blocks rogue writes | 6 |

## Sample: the test that sees through the API

```python
def test_patch_is_persisted_to_database(client, db_path):
    pid, tid = _make_project_task(client, f"DB Patch {id(object)}", "Persist me please")
    r = client.patch(f"{client.base_url}/tasks/{tid}", json={"title": "Persisted via PATCH"})
    assert r.status_code == 200
    assert r.json()["title"] == "Persisted via PATCH"   # API layer agrees...

    rows = db_query(db_path, "SELECT title FROM tasks WHERE id = ?", (tid,))
    assert rows[0]["title"] == "Persisted via PATCH"    # ...but did the DB?
```

`db_query` opens an **independent sqlite3 connection** — what any other reader (report,
restart, second service) actually sees. This is the diagnostic method for the production
symptom *"the UI shows the change but the report doesn't."*

## Sample: schema-level defense in depth

```sql
-- even a rogue direct-DB writer cannot create invalid workflow state:
CREATE TABLE tasks (
    status TEXT NOT NULL CHECK(status IN ('open','in_progress','done','blocked')),
    title  TEXT NOT NULL CHECK(length(title) >= 3),
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE
);
-- test_check_constraint_blocks_invalid_status proves IntegrityError on
-- INSERT ... status='cancelled'      → 27th test, passing
```

## Directory tree

```
03-api-db-validation/
├── README.md
├── taskflow/                  ← target API (FastAPI + SQLite)
│   ├── main.py                ← routes; BUG-API-01 location (now fixed & documented)
│   └── db.py                  ← schema, seeds, PRAGMA foreign_keys = ON per connection
├── tests/
│   ├── conftest.py            ← boots real uvicorn server on a free port
│   ├── tf_dbtools.py          ← independent-connection DB reader
│   ├── test_tf_api.py         ← HTTP contract
│   ├── test_tf_business.py    ← business rules (BR-1..BR-5)
│   └── test_tf_db.py          ← durable-state & integrity tests
├── docs/
│   ├── technical-learning-guide.md
│   └── bug-reports/BUG-API-01.md   ← full diagnosis & fix write-up
└── reports/
    ├── report-before.html / .json   ← the failure run (kept as evidence)
    └── report.html / .json          ← post-fix green run
```

## Setup & run

```bash
pip install -r ../requirements.txt

python3 -m pytest tests -v \
  --html=reports/report.html --self-contained-html \
  --json-report --json-report-file=reports/report.json

# manual exploration:  python3 -m uvicorn taskflow.main:app --port 8003
# auth:  POST /auth/token {"email":"pm@taskflow.dev","api_key":"tf-key-pm-001"}
# interactive docs at /docs
```

**Learning guide:** [`docs/technical-learning-guide.md`](docs/technical-learning-guide.md)
· **Bug report:** [`docs/bug-reports/BUG-API-01.md`](docs/bug-reports/BUG-API-01.md)
