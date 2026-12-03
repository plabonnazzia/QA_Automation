"""Database-state tests — verifying the API by looking PAST it.

The pattern: perform an action through the HTTP API, then read the rows
back through an INDEPENDENT sqlite3 connection. If the API's persistence
and its responses ever diverge, these are the tests that catch it.

Integrity checks included:
  - PATCH actually persists (BUG-API-01 detector)
  - completion sets status + completed_at in the row itself
  - audit_log receives an entry per workflow action
  - FK cascade really removes child rows
  - PRAGMA foreign_key_check is clean
  - CHECK constraints block invalid status values (defense in depth)
"""
import pytest
import sqlite3

from tf_dbtools import db_query

pytestmark = pytest.mark.db

FUTURE_DUE = "2027-09-01"


def _make_project_task(client, name: str, title: str):
    pid = client.post(f"{client.base_url}/projects", json={"name": name}).json()["id"]
    tid = client.post(f"{client.base_url}/projects/{pid}/tasks",
                      json={"title": title, "due_date": FUTURE_DUE}).json()["id"]
    return pid, tid


def test_patch_is_persisted_to_database(client, db_path):
    """BUG-API-01 detector. The API responds 200 with the new title, but the
    UPDATE is never committed, so an independent reader still sees the old
    value. Fails before the fix, passes after (see docs/bug-reports/)."""
    pid, tid = _make_project_task(client, f"DB Patch {id(object)}", "Persist me please")
    r = client.patch(f"{client.base_url}/tasks/{tid}", json={"title": "Persisted via PATCH"})
    assert r.status_code == 200
    assert r.json()["title"] == "Persisted via PATCH"   # API layer agrees...

    rows = db_query(db_path, "SELECT title FROM tasks WHERE id = ?", (tid,))
    assert rows[0]["title"] == "Persisted via PATCH"    # ...but does the DB?


def test_completion_state_in_database(client, db_path):
    pid, tid = _make_project_task(client, f"DB Done {id(object)}", "Complete me")
    client.post(f"{client.base_url}/tasks/{tid}/complete")
    row = db_query(db_path, "SELECT status, completed_at FROM tasks WHERE id = ?", (tid,))[0]
    assert row["status"] == "done"
    assert row["completed_at"] is not None


def test_audit_log_written_on_completion(client, db_path):
    pid, tid = _make_project_task(client, f"DB Audit {id(object)}", "Audit me")
    client.post(f"{client.base_url}/tasks/{tid}/complete")
    rows = db_query(db_path, "SELECT action, actor FROM audit_log WHERE entity='task' "
                             "AND entity_id = ? ORDER BY id", (tid,))
    actions = [r["action"] for r in rows]
    assert "created" in actions
    assert "completed" in actions


def test_cascade_delete_removes_task_rows(client, db_path):
    pid, tid = _make_project_task(client, f"DB Cascade {id(object)}", "Cascade me")
    client.delete(f"{client.base_url}/projects/{pid}")
    assert db_query(db_path, "SELECT id FROM tasks WHERE id = ?", (tid,)) == []


def test_foreign_key_check_is_clean(client, db_path):
    assert db_query(db_path, "PRAGMA foreign_key_check") == []


def test_check_constraint_blocks_invalid_status(db_path):
    """Defense in depth: even a buggy/rogue client writing straight to the DB
    cannot create an invalid workflow state. (This connection deliberately
    disables the FK pragma to simulate a raw writer.)"""
    conn = sqlite3.connect(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO tasks (project_id, title, status, priority, due_date, created_at) "
                "VALUES (1, 'Rogue insert probe', 'cancelled', 'med', '2027-01-01', '2026-01-01')")
        conn.rollback()
    finally:
        conn.close()
