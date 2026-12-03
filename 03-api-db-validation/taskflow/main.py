"""
TaskFlow API — FastAPI + SQLite (target app for project 03).

Seeded defect: BUG-API-01 — PATCH /tasks/{id} returns 200 with the updated
JSON, but the SQLite transaction is never committed, so the database keeps
the old value. The API layer *looks* correct (right status, right schema,
right body) while the persistence layer silently diverges. The DB test
tests/test_tf_db.py::test_patch_is_persisted_to_database catches it by
opening an independent connection — exactly how you diagnose this class of
bug in production. Run the suite BEFORE the fix (reports/report-before.*),
apply the one-line fix, and re-run to see it pass.

Run standalone:  python3 -m uvicorn taskflow.main:app --host 0.0.0.0 --port 8003
"""
from __future__ import annotations

import datetime as dt
import secrets

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from pydantic import BaseModel, Field
from typing import Literal, Optional

from taskflow.db import get_conn, init_db, default_db_path

TOKENS: dict[str, int] = {}  # token -> user id (in-memory session store)

VALID_STATUSES = ("open", "in_progress", "done", "blocked")


# ---------------------------- request models ------------------------------

class TokenIn(BaseModel):
    email: str
    api_key: str


class ProjectIn(BaseModel):
    name: str = Field(min_length=3, max_length=80)
    description: str = Field(default="", max_length=500)


class TaskIn(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    due_date: dt.date
    priority: Literal["low", "med", "high"] = "med"
    assignee_id: Optional[int] = None


class TaskPatch(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=120)
    status: Optional[Literal["open", "in_progress", "done", "blocked"]] = None
    priority: Optional[Literal["low", "med", "high"]] = None
    assignee_id: Optional[int] = None
    due_date: Optional[dt.date] = None


# ---------------------------- auth dependency ------------------------------

def current_user(authorization: str = Header(default="")) -> dict:
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing bearer token")
    user_id = TOKENS.get(authorization.removeprefix("Bearer ").strip())
    if user_id is None:
        raise HTTPException(401, "Invalid or expired token")
    conn = get_conn(APP_DB)
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(row)


# ------------------------------- helpers -----------------------------------

def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def task_out(row) -> dict:
    return {
        "id": row["id"], "project_id": row["project_id"], "title": row["title"],
        "status": row["status"], "priority": row["priority"],
        "assignee_id": row["assignee_id"], "due_date": row["due_date"],
        "completed_at": row["completed_at"], "created_at": row["created_at"],
    }


def write_audit(conn, entity: str, entity_id: int, action: str, actor: str) -> None:
    conn.execute(
        "INSERT INTO audit_log (entity, entity_id, action, actor, created_at) "
        "VALUES (?, ?, ?, ?, ?)", (entity, entity_id, action, actor, utcnow()))


# -------------------------------- app --------------------------------------

APP_DB = default_db_path()


def create_app(db_path: str | None = None) -> FastAPI:
    global APP_DB
    if db_path:
        APP_DB = db_path
    init_db(APP_DB)
    api = FastAPI(title="TaskFlow API", version="1.0.0")

    @api.get("/health")
    def health():
        return {"status": "ok", "time": utcnow()}

    @api.post("/auth/token")
    def issue_token(body: TokenIn):
        conn = get_conn(APP_DB)
        user = conn.execute("SELECT * FROM users WHERE lower(email) = lower(?) AND api_key = ?",
                            (body.email, body.api_key)).fetchone()
        conn.close()
        if not user:
            raise HTTPException(401, "Unknown email or bad API key")
        token = secrets.token_hex(16)
        TOKENS[token] = user["id"]
        return {"access_token": token, "token_type": "bearer",
                "user": {"id": user["id"], "name": user["name"]}}

    @api.post("/projects", status_code=201)
    def create_project(body: ProjectIn, user: dict = Depends(current_user)):
        conn = get_conn(APP_DB)
        if conn.execute("SELECT id FROM projects WHERE lower(name) = lower(?)",
                        (body.name,)).fetchone():
            conn.close()
            raise HTTPException(409, "A project with that name already exists")
        cur = conn.execute(
            "INSERT INTO projects (name, description, owner_id) VALUES (?, ?, ?)",
            (body.name, body.description, user["id"]))
        pid = cur.lastrowid
        write_audit(conn, "project", pid, "created", user["email"])
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()
        conn.commit()
        conn.close()
        return dict(row)

    @api.get("/projects")
    def list_projects(user: dict = Depends(current_user)):
        conn = get_conn(APP_DB)
        rows = [dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id")]
        conn.close()
        return rows

    @api.get("/projects/{pid}")
    def get_project(pid: int, user: dict = Depends(current_user)):
        conn = get_conn(APP_DB)
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()
        conn.close()
        if not row:
            raise HTTPException(404, "Project not found")
        return dict(row)

    @api.delete("/projects/{pid}", status_code=204)
    def delete_project(pid: int, user: dict = Depends(current_user)):
        conn = get_conn(APP_DB)
        if not conn.execute("SELECT id FROM projects WHERE id = ?", (pid,)).fetchone():
            conn.close()
            raise HTTPException(404, "Project not found")
        conn.execute("DELETE FROM projects WHERE id = ?", (pid,))  # tasks cascade
        conn.commit()
        conn.close()
        return Response(status_code=204)

    @api.post("/projects/{pid}/tasks", status_code=201)
    def create_task(pid: int, body: TaskIn, user: dict = Depends(current_user)):
        conn = get_conn(APP_DB)
        if not conn.execute("SELECT id FROM projects WHERE id = ?", (pid,)).fetchone():
            conn.close()
            raise HTTPException(404, "Project not found")
        if body.assignee_id is not None and not conn.execute(
                "SELECT id FROM users WHERE id = ?", (body.assignee_id,)).fetchone():
            conn.close()
            raise HTTPException(422, "assignee_id does not match any user")
        today = dt.date.today()
        if body.due_date < today:
            conn.close()
            raise HTTPException(422, "due_date must be today or later")
        cur = conn.execute(
            "INSERT INTO tasks (project_id, title, status, priority, assignee_id, due_date, created_at) "
            "VALUES (?, ?, 'open', ?, ?, ?, ?)",
            (pid, body.title, body.priority, body.assignee_id,
             body.due_date.isoformat(), utcnow()))
        tid = cur.lastrowid
        write_audit(conn, "task", tid, "created", user["email"])
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (tid,)).fetchone()
        conn.commit()
        conn.close()
        return task_out(row)

    @api.get("/tasks")
    def list_tasks(project_id: Optional[int] = None,
                   status: Optional[Literal["open", "in_progress", "done", "blocked"]] = None,
                   user: dict = Depends(current_user)):
        sql, params = "SELECT * FROM tasks WHERE 1=1", []
        if project_id is not None:
            sql += " AND project_id = ?"
            params.append(project_id)
        if status is not None:
            sql += " AND status = ?"
            params.append(status)
        conn = get_conn(APP_DB)
        rows = [task_out(r) for r in conn.execute(sql + " ORDER BY id", params)]
        conn.close()
        return rows

    @api.get("/tasks/{tid}")
    def get_task(tid: int, user: dict = Depends(current_user)):
        conn = get_conn(APP_DB)
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (tid,)).fetchone()
        conn.close()
        if not row:
            raise HTTPException(404, "Task not found")
        return task_out(row)

    @api.patch("/tasks/{tid}")
    def patch_task(tid: int, body: TaskPatch, user: dict = Depends(current_user)):
        conn = get_conn(APP_DB)
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (tid,)).fetchone()
        if not row:
            conn.close()
            raise HTTPException(404, "Task not found")
        fields, params = [], []
        for column in ("title", "status", "priority", "assignee_id", "due_date"):
            value = getattr(body, column)
            if value is not None:
                fields.append(f"{column} = ?")
                params.append(value.isoformat() if isinstance(value, dt.date) else value)
        if fields:
            conn.execute(f"UPDATE tasks SET {', '.join(fields)} WHERE id = ?",
                         (*params, tid))
            # BUG-API-01 (FIXED): the UPDATE used to be left UNCOMMITTED —
            # this function returned 200 with the updated values (the same
            # connection sees its own uncommitted write — "read your own
            # writes"), while every OTHER connection still saw the old row.
            # The fix is the commit below plus the audit write.
            write_audit(conn, "task", tid, "updated", user["email"])
            conn.commit()
        result = task_out(conn.execute("SELECT * FROM tasks WHERE id = ?", (tid,)).fetchone())
        conn.close()
        return result

    @api.post("/tasks/{tid}/complete")
    def complete_task(tid: int, user: dict = Depends(current_user)):
        conn = get_conn(APP_DB)
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (tid,)).fetchone()
        if not row:
            conn.close()
            raise HTTPException(404, "Task not found")
        if row["status"] == "blocked":
            conn.close()
            raise HTTPException(409, "Blocked tasks cannot be completed — unblock first")
        if row["status"] == "done":
            conn.close()
            raise HTTPException(409, "Task is already completed")
        conn.execute("UPDATE tasks SET status = 'done', completed_at = ? WHERE id = ?",
                     (utcnow(), tid))
        write_audit(conn, "task", tid, "completed", user["email"])
        result = task_out(conn.execute("SELECT * FROM tasks WHERE id = ?", (tid,)).fetchone())
        conn.commit()
        conn.close()
        return result

    @api.get("/audit")
    def audit(entity: Optional[str] = None, entity_id: Optional[int] = None,
              user: dict = Depends(current_user)):
        sql, params = "SELECT * FROM audit_log WHERE 1=1", []
        if entity:
            sql += " AND entity = ?"
            params.append(entity)
        if entity_id is not None:
            sql += " AND entity_id = ?"
            params.append(entity_id)
        conn = get_conn(APP_DB)
        rows = [dict(r) for r in conn.execute(sql + " ORDER BY id", params)]
        conn.close()
        return rows

    return api


# Module-level app for `uvicorn app.main:app` (preview server).
app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8003, log_level="warning")
