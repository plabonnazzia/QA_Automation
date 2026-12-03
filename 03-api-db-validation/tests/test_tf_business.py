"""Business-rule tests: the state machine and workflow rules that live
ABOVE the HTTP contract.

Rules implemented by the API:
  BR-1  tasks start life as 'open'
  BR-2  blocked tasks cannot be completed (409) — must be unblocked first
  BR-3  a 'done' task cannot be completed twice (409)
  BR-4  completing a task stamps completed_at (UTC) and writes an audit row
  BR-5  deleting a project removes its tasks (cascade) — API view
"""
import pytest
import requests

pytestmark = pytest.mark.api

FUTURE_DUE = "2027-06-01"


def _make_project_task(client, name: str, title: str):
    pid = client.post(f"{client.base_url}/projects", json={"name": name}).json()["id"]
    tid = client.post(f"{client.base_url}/projects/{pid}/tasks",
                      json={"title": title, "due_date": FUTURE_DUE}).json()["id"]
    return pid, tid


def test_br1_new_task_is_open(client):
    _, tid = _make_project_task(client, f"BR1 {id(object)}", "Fresh task")
    body = client.get(f"{client.base_url}/tasks/{tid}").json()
    assert body["status"] == "open"
    assert body["completed_at"] is None


def test_br2_blocked_task_cannot_be_completed(client, base_url, headers):
    """Uses the SEEDED blocked task so the test never depends on PATCH
    persistence (which is BUG-API-01's territory)."""
    seeded_blocked = None
    for t in requests.get(f"{base_url}/tasks", headers=headers).json():
        if t["status"] == "blocked":
            seeded_blocked = t["id"]
            break
    r = requests.post(f"{base_url}/tasks/{seeded_blocked}/complete", headers=headers)
    assert r.status_code == 409
    assert "blocked" in r.json()["detail"].lower()


def test_br3_task_cannot_be_completed_twice(client):
    _, tid = _make_project_task(client, f"BR3 {id(object)}", "One-shot task")
    first = client.post(f"{client.base_url}/tasks/{tid}/complete")
    assert first.status_code == 200
    assert first.json()["status"] == "done"
    second = client.post(f"{client.base_url}/tasks/{tid}/complete")
    assert second.status_code == 409


def test_br4_completion_stamps_completed_at(client):
    _, tid = _make_project_task(client, f"BR4 {id(object)}", "Stamp me")
    body = client.post(f"{client.base_url}/tasks/{tid}/complete").json()
    assert body["completed_at"] is not None
    # completed_at must be a parseable ISO-8601 UTC timestamp
    from datetime import datetime
    datetime.fromisoformat(body["completed_at"].replace("Z", "+00:00"))


def test_br5_delete_project_cascades_via_api(client):
    pid, tid = _make_project_task(client, f"BR5 {id(object)}", "Doomed task")
    r = client.delete(f"{client.base_url}/projects/{pid}")
    assert r.status_code == 204
    assert client.get(f"{client.base_url}/projects/{pid}").status_code == 404
    assert client.get(f"{client.base_url}/tasks/{tid}").status_code == 404


def test_status_filter_returns_only_matching(client):
    pid, tid = _make_project_task(client, f"Filter {id(object)}", "Filterable task")
    client.post(f"{client.base_url}/tasks/{tid}/complete")
    done = client.get(f"{client.base_url}/tasks",
                      params={"project_id": pid, "status": "done"}).json()
    assert [t["id"] for t in done] == [tid]
    open_tasks = client.get(f"{client.base_url}/tasks",
                            params={"project_id": pid, "status": "open"}).json()
    assert open_tasks == []
