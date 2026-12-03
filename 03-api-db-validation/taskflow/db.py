"""TaskFlow persistence layer: schema, seed data, connection factory.

SQLite teaching points baked into this module (explained at length in
docs/technical-learning-guide.md §API & DB):

- SQLite enforces FOREIGN KEYS only when `PRAGMA foreign_keys = ON` is
  executed *on that connection* — it is OFF by default. get_conn() enables
  it for every connection, which is what makes ON DELETE CASCADE work.
- CHECK constraints are the database's last line of defense against
  application-layer bugs (defense in depth).
- Connections are short-lived and per-request. sqlite3 runs in its default
  "deferred transaction" mode: writes are NOT visible to other connections
  until conn.commit() is called — the root cause of BUG-API-01.
"""
from __future__ import annotations

import sqlite3
import tempfile
import os

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id      INTEGER PRIMARY KEY,
    email   TEXT NOT NULL UNIQUE,
    name    TEXT NOT NULL,
    api_key TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS projects (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    owner_id    INTEGER NOT NULL REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS tasks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id   INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title        TEXT NOT NULL CHECK(length(title) >= 3),
    status       TEXT NOT NULL CHECK(status IN ('open','in_progress','done','blocked')),
    priority     TEXT NOT NULL DEFAULT 'med' CHECK(priority IN ('low','med','high')),
    assignee_id  INTEGER REFERENCES users(id),
    due_date     TEXT NOT NULL,
    completed_at TEXT,
    created_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    entity     TEXT NOT NULL,
    entity_id  INTEGER NOT NULL,
    action     TEXT NOT NULL,
    actor      TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

SEED_USERS = [
    (1, "pm@taskflow.dev", "Priya Menon", "tf-key-pm-001"),
    (2, "dev@taskflow.dev", "Devon Wright", "tf-key-dev-002"),
]
SEED_PROJECT = (1, "Apollo Migration", "Move services to the new platform", 1)
SEED_TASKS = [
    # project_id, title, status, priority, assignee, due
    (1, "Write migration plan", "open", "high", 2, "2026-12-20"),
    (1, "Provision staging cluster", "in_progress", "med", 1, "2026-12-25"),
    (1, "Legacy firewall decommission", "blocked", "low", 2, "2026-12-31"),
]


def get_conn(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: str) -> None:
    conn = get_conn(db_path)
    conn.executescript(SCHEMA)
    for u in SEED_USERS:
        conn.execute("INSERT OR IGNORE INTO users (id, email, name, api_key) VALUES (?,?,?,?)", u)
    conn.execute("INSERT OR IGNORE INTO projects (id, name, description, owner_id) VALUES (?,?,?,?)",
                 SEED_PROJECT)
    import datetime as dt
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    for t in SEED_TASKS:
        conn.execute(
            "INSERT OR IGNORE INTO tasks (project_id, title, status, priority, assignee_id, "
            "due_date, created_at) VALUES (?,?,?,?,?,?,?)",
            (t[0], t[1], t[2], t[3], t[4], t[5], now))
    conn.commit()
    conn.close()


def default_db_path() -> str:
    return os.path.join(tempfile.gettempdir(), f"taskflow_{os.getpid()}.db")
