"""
NimbusBank — a small internet-banking demo portal (target app for project 02).

No bugs are seeded here: this project's purpose is to demonstrate a *stable*
Page Object Model automation suite. The app implements:

  - Login with lockout after 3 consecutive failures (60s, in-memory)
  - Auth guard on all banking pages
  - Accounts overview with balances
  - Fund transfer with layered server-side validation:
      parse -> decimals -> sign -> same-account -> funds -> memo length
  - Transaction history with server-side pagination (10 rows/page)

Run standalone:  python3 -m nimbusbank.server --host 0.0.0.0 --port 8002
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import random
import sqlite3
import tempfile
import time
from decimal import Decimal, InvalidOperation
from functools import wraps

from flask import (Flask, flash, redirect, render_template, request,
                   session, url_for)
from werkzeug.serving import make_server

DB_PATH = os.path.join(tempfile.gettempdir(), f"nimbusbank_{os.getpid()}.db")

USERS = {
    # username: (password, [account numbers], display name)
    "alice": ("alice-pass-123", ["ACC-1001", "ACC-1002"], "Alice Anderson"),
    "bob":   ("bob-pass-456",   ["ACC-2001", "ACC-2002"], "Bob Baker"),
    "carol": ("carol-pass-789", ["ACC-3001"], "Carol Chen"),
}
ACCOUNT_NAMES = {
    "ACC-1001": "Everyday Checking", "ACC-1002": "High-Yield Savings",
    "ACC-2001": "Everyday Checking", "ACC-2002": "High-Yield Savings",
    "ACC-3001": "Everyday Checking",
}
ACCOUNT_BALANCES = {  # cents
    "ACC-1001": 500_000, "ACC-1002": 120_000,
    "ACC-2001": 800_000, "ACC-2002": 250_000,
    "ACC-3001": 99_000,
}
PAGE_SIZE = 10
LOCK_SECONDS = 60

# In-memory lockout state (per server process — ideal for test isolation:
# a fresh server boot resets it, and tests use the dedicated `carol` user).
_FAILS: dict[str, int] = {}
_LOCKED_UNTIL: dict[str, float] = {}

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    number TEXT PRIMARY KEY,
    owner TEXT NOT NULL,
    label TEXT NOT NULL,
    balance_cents INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account TEXT NOT NULL REFERENCES accounts(number),
    ts TEXT NOT NULL,
    description TEXT NOT NULL,
    direction TEXT NOT NULL CHECK(direction IN ('debit','credit')),
    amount_cents INTEGER NOT NULL,
    balance_after_cents INTEGER NOT NULL
);
"""


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def seed_db():
    conn = get_db()
    conn.executescript(SCHEMA)
    random.seed(42)  # deterministic seed data
    for num, owner in [("ACC-1001", "alice"), ("ACC-1002", "alice"),
                       ("ACC-2001", "bob"), ("ACC-2002", "bob"),
                       ("ACC-3001", "carol")]:
        conn.execute("INSERT OR IGNORE INTO accounts VALUES (?, ?, ?, ?)",
                     (num, owner, ACCOUNT_NAMES[num], ACCOUNT_BALANCES[num]))
    # ACC-1001 gets 35 transactions -> 4 pages at PAGE_SIZE=10
    plans = {"ACC-1001": 35, "ACC-1002": 6, "ACC-2001": 3, "ACC-2002": 3, "ACC-3001": 2}
    descriptions = ["Card purchase — Grocery Mart", "Salary deposit",
                    "ATM withdrawal", "Utility bill", "Streaming subscription",
                    "Card purchase — Coffee Lab", "Refund — Online Store"]
    base_ts = dt.datetime(2026, 10, 20, 9, 0, 0)
    for num, n in plans.items():
        balance = ACCOUNT_BALANCES[num]
        rows = []
        for i in range(n):
            direction = "credit" if random.random() < 0.3 else "debit"
            amount = random.randrange(500, 120_000)
            if direction == "debit":
                amount = min(amount, balance)
                balance -= amount
            else:
                balance += amount
            ts = base_ts + dt.timedelta(days=i, hours=random.randrange(0, 10))
            rows.append((num, ts.isoformat(timespec="seconds"),
                         random.choice(descriptions), direction, amount, balance))
        for r in reversed(rows):  # oldest first insert
            conn.execute("INSERT INTO transactions (account, ts, description, direction, "
                         "amount_cents, balance_after_cents) VALUES (?, ?, ?, ?, ?, ?)", r)
    conn.commit()
    conn.close()


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("user"):
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapper


def money(cents):
    return f"${cents / 100:,.2f}"


def create_app() -> Flask:
    app = Flask(__name__)
    app.secret_key = "nimbusbank-demo-secret"
    seed_db()
    app.jinja_env.filters["money"] = money

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            if username not in USERS:
                flash("Invalid username or password.", "error")
                return render_template("login.html")
            if _LOCKED_UNTIL.get(username, 0) > time.time():
                flash("Account locked — too many failed attempts. Try again later.", "error")
                return render_template("login.html")
            if password == USERS[username][0]:
                _FAILS.pop(username, None)
                session["user"] = username
                session["name"] = USERS[username][2]
                flash(f"Welcome, {USERS[username][2]}!", "success")
                return redirect(request.args.get("next") or url_for("accounts"))
            _FAILS[username] = _FAILS.get(username, 0) + 1
            if _FAILS[username] >= 3:
                _LOCKED_UNTIL[username] = time.time() + LOCK_SECONDS
                flash("Too many failed attempts — account locked for 60 seconds.", "error")
            else:
                flash("Invalid username or password.", "error")
        return render_template("login.html")

    @app.route("/logout")
    def logout():
        session.pop("user", None)
        session.pop("name", None)
        flash("You have been logged out.", "success")
        return redirect(url_for("login"))

    @app.route("/accounts")
    @login_required
    def accounts():
        user, accounts_of = session["user"], USERS[session["user"]][1]
        conn = get_db()
        rows = conn.execute(
            "SELECT * FROM accounts WHERE owner = ? ORDER BY number", (user,)).fetchall()
        recent = conn.execute(
            "SELECT * FROM transactions WHERE account IN (%s) "
            "ORDER BY ts DESC LIMIT 5" % ",".join("?" * len(accounts_of)),
            accounts_of).fetchall()
        return render_template("accounts.html", accounts=rows, recent=recent)

    @app.route("/transfer", methods=["GET", "POST"])
    @login_required
    def transfer():
        user, accounts_of = session["user"], USERS[session["user"]][1]
        conn = get_db()
        owned = conn.execute(
            "SELECT * FROM accounts WHERE owner = ? ORDER BY number", (user,)).fetchall()
        error = None
        form = {"from": accounts_of[0], "to": accounts_of[-1], "amount": "", "memo": ""}
        if request.method == "POST":
            form = {k: request.form.get(k, "").strip()
                    for k in ("from", "to", "amount", "memo")}
            error = validate_transfer(conn, user, form)
            if error is None:
                amount_cents = int(Decimal(form["amount"]) * 100)
                _execute_transfer(conn, form["from"], form["to"], amount_cents,
                                  form["memo"] or "Online transfer")
                flash(f"Transfer of {money(amount_cents)} from {form['from']} to "
                      f"{form['to']} completed.", "success")
                return redirect(url_for("accounts"))
        return render_template("transfer.html", accounts=owned, error=error, form=form)

    @app.route("/transactions/<acc>")
    @login_required
    def transactions(acc):
        if acc not in USERS[session["user"]][1]:
            flash("You do not own that account.", "error")
            return redirect(url_for("accounts"))
        conn = get_db()
        total = conn.execute("SELECT COUNT(*) c FROM transactions WHERE account = ?",
                             (acc,)).fetchone()["c"]
        pages = max(1, -(-total // PAGE_SIZE))
        page = request.args.get("page", "1")
        page = int(page) if page.isdigit() else 1
        page = min(max(1, page), pages)  # clamp out-of-range pages
        rows = conn.execute(
            "SELECT * FROM transactions WHERE account = ? ORDER BY ts DESC LIMIT ? OFFSET ?",
            (acc, PAGE_SIZE, (page - 1) * PAGE_SIZE)).fetchall()
        return render_template("transactions.html", acc=acc, rows=rows,
                               page=page, pages=pages, total=total)

    return app


def validate_transfer(conn, user: str, form: dict) -> str | None:
    """Layered validation. Order matters: cheap/structural checks first,
    business checks (funds) last. Returns an error message or None."""
    if form["from"] not in USERS[user][1] or form["to"] not in USERS[user][1]:
        return "You can only transfer between your own accounts."
    try:
        amount = Decimal(form["amount"])
    except InvalidOperation:
        return "Amount must be a number, e.g. 150.25."
    if amount != amount.quantize(Decimal("0.01")):
        return "Amount must have at most 2 decimal places."
    if amount < 0:
        return "Amount cannot be negative."
    if amount == 0:
        return "Amount must be greater than zero."
    if form["from"] == form["to"]:
        return "Source and destination accounts must differ."
    if len(form["memo"]) > 50:
        return "Memo must be 50 characters or fewer."
    src = conn.execute("SELECT balance_cents FROM accounts WHERE number = ?",
                       (form["from"],)).fetchone()
    if int(amount * 100) > src["balance_cents"]:
        return "Insufficient funds in source account."
    return None


def _execute_transfer(conn, src: str, dst: str, amount_cents: int, memo: str):
    """Atomic balance update + two ledger rows, in one SQLite transaction."""
    try:
        src_row = conn.execute("SELECT balance_cents FROM accounts WHERE number = ?",
                               (src,)).fetchone()
        dst_row = conn.execute("SELECT balance_cents FROM accounts WHERE number = ?",
                               (dst,)).fetchone()
        new_src = src_row["balance_cents"] - amount_cents
        new_dst = dst_row["balance_cents"] + amount_cents
        conn.execute("UPDATE accounts SET balance_cents = ? WHERE number = ?",
                     (new_src, src))
        conn.execute("UPDATE accounts SET balance_cents = ? WHERE number = ?",
                     (new_dst, dst))
        ts = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        conn.execute("INSERT INTO transactions (account, ts, description, direction, "
                     "amount_cents, balance_after_cents) VALUES (?, ?, ?, 'debit', ?, ?)",
                     (src, ts, memo, amount_cents, new_src))
        conn.execute("INSERT INTO transactions (account, ts, description, direction, "
                     "amount_cents, balance_after_cents) VALUES (?, ?, ?, 'credit', ?, ?)",
                     (dst, ts, memo, amount_cents, new_dst))
        conn.commit()
    except Exception:
        conn.rollback()
        raise


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="NimbusBank demo portal")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8002)
    args = ap.parse_args()
    srv = make_server(args.host, args.port, create_app(), threaded=True)
    print(f"NimbusBank running at http://{args.host}:{args.port}")
    srv.serve_forever()
