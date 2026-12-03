"""Fixtures for the TaskFlow API+DB suite.

The API runs in a background uvicorn thread on a free port chosen by the
OS (bind port 0, close, hand the port to uvicorn). Tests then talk to it
with `requests` exactly like a real client would — no TestClient shortcut —
while DB tests open *independent* sqlite3 connections to the same file,
which is what makes cross-layer divergence detectable.
"""
import socket
import sqlite3
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
import requests
import uvicorn

from taskflow.main import create_app

PM_AUTH = {"email": "pm@taskflow.dev", "api_key": "tf-key-pm-001"}


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture(scope="session")
def base_url():
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(create_app(), host="127.0.0.1",
                                           port=port, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(200):
        if server.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True


@pytest.fixture(scope="session")
def db_path():
    from taskflow.main import APP_DB
    return APP_DB


@pytest.fixture(scope="session")
def token(base_url) -> str:
    r = requests.post(f"{base_url}/auth/token", json=PM_AUTH)
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.fixture(scope="session")
def headers(token) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def client(base_url, headers):
    session = requests.Session()
    session.headers.update(headers)
    session.base_url = base_url  # type: ignore[attr-defined]
    return session

