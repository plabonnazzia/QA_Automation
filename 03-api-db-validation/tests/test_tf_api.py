"""HTTP contract tests: status codes, response schemas, validation.

Principle: a REST contract has three layers that can each be wrong —
(1) status code, (2) body schema, (3) body semantics. These tests pin all
three for the core endpoints.
"""
import pytest
import requests

pytestmark = pytest.mark.api

FUTURE_DUE = "2027-03-01"


def test_health_is_open_and_unauthenticated(base_url):
    resp = requests.get(f"{base_url}/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "time" in body


def test_auth_token_ok(client, base_url):
    r = requests.post(f"{base_url}/auth/token",
                      json={"email": "pm@taskflow.dev", "api_key": "tf-key-pm-001"})
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["name"] == "Priya Menon"


def test_auth_bad_api_key_401(client, base_url):
    r = requests.post(f"{base_url}/auth/token",
                      json={"email": "pm@taskflow.dev", "api_key": "nope"})
    assert r.status_code == 401


def test_missing_token_401(client, base_url):
    r = requests.get(f"{base_url}/projects")
    assert r.status_code == 401


def test_garbage_token_401(client, base_url):
    r = requests.get(f"{base_url}/projects",
                     headers={"Authorization": "Bearer not-a-token"})
    assert r.status_code == 401


def test_create_project_201_schema(client):
    r = client.post(f"{client.base_url}/projects",
                    json={"name": f"Contract Probe {id(object)}", "description": "x"})
    assert r.status_code == 201
    body = r.json()
    for key in ("id", "name", "description", "owner_id"):
        assert key in body, f"response schema missing {key!r}: {body}"
    assert body["owner_id"] == 1


def test_create_project_name_too_short_422(client):
    r = client.post(f"{client.base_url}/projects", json={"name": "ab"})
    assert r.status_code == 422


def test_duplicate_project_name_409(client):
    client.post(f"{client.base_url}/projects", json={"name": "Unique Probe"})
    r = client.post(f"{client.base_url}/projects", json={"name": "Unique Probe"})
    assert r.status_code == 409


def test_get_unknown_project_404(client):
    r = client.get(f"{client.base_url}/projects/99999")
    assert r.status_code == 404


def test_task_create_201_schema(client):
    pid = client.post(f"{client.base_url}/projects",
                      json={"name": f"Task Schema {id(object)}"}).json()["id"]
    r = client.post(f"{client.base_url}/projects/{pid}/tasks",
                    json={"title": "Write contract tests", "due_date": FUTURE_DUE,
                          "priority": "high", "assignee_id": 2})
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "open"          # business default
    assert body["completed_at"] is None
    assert body["due_date"] == FUTURE_DUE


def test_task_missing_title_422(client):
    pid = client.post(f"{client.base_url}/projects",
                      json={"name": f"Missing Title {id(object)}"}).json()["id"]
    r = client.post(f"{client.base_url}/projects/{pid}/tasks",
                    json={"title": "ab", "due_date": FUTURE_DUE})
    assert r.status_code == 422


def test_task_past_due_date_422(client):
    pid = client.post(f"{client.base_url}/projects",
                      json={"name": f"Past Due {id(object)}"}).json()["id"]
    r = client.post(f"{client.base_url}/projects/{pid}/tasks",
                    json={"title": "Time travel task", "due_date": "2020-01-01"})
    assert r.status_code == 422
    assert "due_date" in r.text


def test_task_unknown_assignee_422(client):
    pid = client.post(f"{client.base_url}/projects",
                      json={"name": f"Bad Assignee {id(object)}"}).json()["id"]
    r = client.post(f"{client.base_url}/projects/{pid}/tasks",
                    json={"title": "Ghost assignee", "due_date": FUTURE_DUE,
                          "assignee_id": 424242})
    assert r.status_code == 422


def test_patch_title_response_is_updated(client):
    pid = client.post(f"{client.base_url}/projects",
                      json={"name": f"Patch Resp {id(object)}"}).json()["id"]
    tid = client.post(f"{client.base_url}/projects/{pid}/tasks",
                      json={"title": "Original title", "due_date": FUTURE_DUE}).json()["id"]
    r = client.patch(f"{client.base_url}/tasks/{tid}", json={"title": "Renamed title"})
    assert r.status_code == 200
    assert r.json()["title"] == "Renamed title"


def test_unknown_task_404(client):
    assert client.get(f"{client.base_url}/tasks/99999").status_code == 404
    assert client.patch(f"{client.base_url}/tasks/99999",
                        json={"title": "ghost"}).status_code == 404
