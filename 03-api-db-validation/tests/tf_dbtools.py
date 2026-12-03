"""DB read helpers (project 03).

NOTE: lives in its own module (not conftest.py) because pytest resolves
every project's conftest.py under the same module name — importing from
conftest cross-project grabs the wrong module (see technical-learning-guide.md).
"""
import sqlite3


def db_query(db_path: str, sql: str, params: tuple = ()):
    """Open an independent connection — what any OTHER reader of the
    database sees, i.e. the ground truth the API must match."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()
