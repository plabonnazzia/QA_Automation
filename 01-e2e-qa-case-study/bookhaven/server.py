"""
BookHaven — a deliberately imperfect online bookstore.

This Flask app is the *target application* for the E2E QA case study
(project 01). It implements a spec (docs/test-plan.md) with FIVE defects
intentionally seeded, so the automated suite and exploratory work have
real bugs to find, reproduce, and document:

  BUG-01  POST /cart/update  accepts qty <= 0  -> negative totals (missing boundary validation)
  BUG-02  Promo BOOKLOVER (10%) truncates instead of round-half-up -> 1-cent overcharge
  BUG-03  POST /checkout with an EMPTY cart still creates a $0.00 order (missing guard)
  BUG-04  Catalog search builds SQL with %-formatting instead of bound parameters
          -> quote chars cause HTTP 500; classic `' OR '1'='1`-style injection returns all rows
  BUG-05  Logout pops the user but keeps the session cart -> cart leaks to the next user

Everything else follows the spec. Every defect is documented in
docs/bug-reports/BUG-0x.md and reproduced by tests/test_bh_defects.py.

Run standalone:  python3 -m bookhaven.server --host 0.0.0.0 --port 8001
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sqlite3
import tempfile

from flask import (Flask, flash, redirect, render_template, request,
                   session, url_for)
from functools import wraps
from werkzeug.serving import make_server

# A per-process SQLite file so every boot (tests, preview) starts from a
# clean seed. In-memory would break with Flask's threaded dev server.
DB_PATH = os.path.join(tempfile.gettempdir(), f"bookhaven_{os.getpid()}.db")

EMAIL_RE = re.compile(r"^[\w.+-]+@[\w-]+\.[\w.-]+$")

BOOKS = [
    # id, title, author, price_cents, stock
    (1, "The Pragmatic Coder", "R. Vance", 2999, 12),
    (2, "Data Pipelines at Scale", "M. Okafor", 4495, 8),
    (3, "APIs for Humans", "L. Tran", 1899, 25),
    (4, "Testing Like a Pro", "S. Ali", 3399, 10),
    (5, "Security Mindset", "J. Novak", 2795, 6),
    (6, "Database Internals", "P. Ferreira", 4999, 5),
    (7, "Python Cookbook 4e", "A. Rees", 3850, 14),
    (8, "Cloud Patterns", "K. Ivanov", 3595, 9),
]

PROMO_CODES = {"BOOKLOVER": 10}  # percent off
EXPIRED_PROMO_CODES = {"STALE5"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    price_cents INTEGER NOT NULL,
    stock INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    password TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL,
    subtotal_cents INTEGER NOT NULL,
    discount_cents INTEGER NOT NULL,
    total_cents INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    book_id INTEGER NOT NULL REFERENCES books(id),
    title TEXT NOT NULL,
    qty INTEGER NOT NULL,
    unit_price_cents INTEGER NOT NULL,
    line_total_cents INTEGER NOT NULL
);
"""


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.executescript(SCHEMA)
    for row in BOOKS:
        conn.execute(
            "INSERT OR IGNORE INTO books (id, title, author, price_cents, stock) "
            "VALUES (?, ?, ?, ?, ?)", row)
    conn.commit()
    conn.close()


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("user"):
            flash("Please log in first.", "error")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapper


def cart_rows(conn):
    """Resolve the session cart into display rows. The cart lives in the
    Flask session as {book_id_str: qty}."""
    rows = []
    for book_id, qty in (session.get("cart") or {}).items():
        book = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        if book:
            rows.append({"book": book, "qty": qty,
                         "line_total": book["price_cents"] * qty})
    return rows


def cart_totals(rows):
    subtotal = sum(r["line_total"] for r in rows)
    promo = session.get("promo")
    discount = 0
    if promo == "BOOKLOVER" and subtotal:
        # BUG-02: int() truncates toward zero instead of rounding half-up.
        # For a 4495-cent subtotal the correct 10% discount is 450 (449.5
        # rounds up); int(4495 * 0.10) -> 449, overcharging the customer 1 cent.
        discount = int(subtotal * 0.10)
    return {"subtotal": subtotal, "discount": discount,
            "total": subtotal - discount, "promo": promo}


def create_app() -> Flask:
    app = Flask(__name__)
    app.secret_key = "bookhaven-demo-secret-key"  # demo only
    init_db()

    @app.template_filter("money")
    def money(cents):
        return f"${cents / 100:,.2f}"

    @app.route("/")
    def catalog():
        q = request.args.get("q", "").strip()
        conn = get_db()
        if q:
            # BUG-04: SQL assembled with %-formatting instead of bound
            # parameters. q = "can't"      -> malformed SQL -> sqlite3 error -> HTTP 500
            #      q = "' OR '1' LIKE '1 -> WHERE ... LIKE '%' OR '1' LIKE '1%' -> all rows
            sql = ("SELECT * FROM books WHERE title LIKE '%%%s%%' "
                   "OR author LIKE '%%%s%%' ORDER BY title" % (q, q))
            books = conn.execute(sql).fetchall()
        else:
            books = conn.execute("SELECT * FROM books ORDER BY title").fetchall()
        return render_template("catalog.html", books=books, q=q)

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            email = request.form.get("email", "").strip()
            name = request.form.get("name", "").strip()
            password = request.form.get("password", "")
            if not EMAIL_RE.match(email):
                flash("Please enter a valid email address.", "error")
            elif len(password) < 8:
                flash("Password must be at least 8 characters.", "error")
            elif not name:
                flash("Name is required.", "error")
            else:
                conn = get_db()
                dup = conn.execute(
                    "SELECT id FROM users WHERE lower(email) = lower(?)",
                    (email,)).fetchone()
                if dup:
                    flash("Email already registered.", "error")
                else:
                    conn.execute(
                        "INSERT INTO users (email, name, password) VALUES (?, ?, ?)",
                        (email, name, password))
                    conn.commit()
                    flash("Registration successful — please log in.", "success")
                    return redirect(url_for("login"))
        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            conn = get_db()
            user = conn.execute(
                "SELECT * FROM users WHERE lower(email) = ?", (email,)).fetchone()
            if user and user["password"] == password:
                session["user"] = user["id"]
                session["name"] = user["name"]
                flash(f"Welcome back, {user['name']}!", "success")
                dest = request.args.get("next") or url_for("catalog")
                return redirect(dest)
            flash("Invalid email or password.", "error")
        return render_template("login.html")

    @app.route("/logout")
    def logout():
        # BUG-05: only the user identity is cleared. The cart stays in the
        # session, so the NEXT person who logs in on this browser inherits it.
        session.pop("user", None)
        session.pop("name", None)
        flash("You have been logged out.", "success")
        return redirect(url_for("catalog"))

    @app.route("/cart")
    @login_required
    def cart():
        conn = get_db()
        rows = cart_rows(conn)
        return render_template("cart.html", rows=rows, totals=cart_totals(rows))

    @app.route("/cart/add", methods=["POST"])
    @login_required
    def cart_add():
        book_id = str(request.form.get("book_id"))
        qty = int(request.form.get("qty", "1"))
        cart = session.setdefault("cart", {})
        cart[book_id] = cart.get(book_id, 0) + qty
        # Flask only re-serializes the session cookie when it detects a
        # mutation. setdefault() marks it the FIRST time ("cart" key inserted),
        # but later in-place edits of the same dict object do not — without
        # this flag, updates are silently dropped (a real bug the suite
        # caught during bring-up; see learning-guide §1.5).
        session.modified = True
        flash("Added to cart.", "success")
        return redirect(url_for("cart"))

    @app.route("/cart/update", methods=["POST"])
    @login_required
    def cart_update():
        book_id = str(request.form.get("book_id"))
        # BUG-01: no lower/upper bound validation at all. qty can be 0,
        # negative, or above stock. Spec requires 1 <= qty <= stock.
        qty = int(request.form.get("qty", "1"))
        cart = session.setdefault("cart", {})
        if book_id in cart:
            cart[book_id] = qty
            session.modified = True  # in-place edit must be flagged (see cart_add)
        return redirect(url_for("cart"))

    @app.route("/cart/promo", methods=["POST"])
    @login_required
    def cart_promo():
        code = request.form.get("code", "").strip().upper()
        if code in PROMO_CODES:
            session["promo"] = code
            flash(f"Promo {code} applied.", "success")
        elif code in EXPIRED_PROMO_CODES:
            flash("This promo code has expired.", "error")
        elif code:
            flash("Unknown promo code.", "error")
        return redirect(url_for("cart"))

    @app.route("/checkout", methods=["POST"])
    @login_required
    def checkout():
        conn = get_db()
        rows = cart_rows(conn)
        totals = cart_totals(rows)
        # BUG-03: missing guard — an empty cart still creates an order with
        # a $0.00 total. Spec: reject with "Your cart is empty." and stay on /cart.
        now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        cur = conn.execute(
            "INSERT INTO orders (user_id, created_at, subtotal_cents, discount_cents, total_cents) "
            "VALUES (?, ?, ?, ?, ?)",
            (session["user"], now, totals["subtotal"], totals["discount"], totals["total"]))
        order_id = cur.lastrowid
        for r in rows:
            conn.execute(
                "INSERT INTO order_items (order_id, book_id, title, qty, unit_price_cents, line_total_cents) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (order_id, r["book"]["id"], r["book"]["title"], r["qty"],
                 r["book"]["price_cents"], r["line_total"]))
            if r["qty"] > 0:
                conn.execute("UPDATE books SET stock = stock - ? WHERE id = ?",
                             (r["qty"], r["book"]["id"]))
        conn.commit()
        session.pop("cart", None)
        session.pop("promo", None)
        flash(f"Order #{order_id} confirmed — thank you!", "success")
        return redirect(url_for("order_detail", order_id=order_id))

    @app.route("/orders")
    @login_required
    def orders():
        conn = get_db()
        rows = conn.execute(
            "SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC",
            (session["user"],)).fetchall()
        return render_template("orders.html", orders=rows)

    @app.route("/orders/<int:order_id>")
    @login_required
    def order_detail(order_id):
        conn = get_db()
        order = conn.execute(
            "SELECT * FROM orders WHERE id = ? AND user_id = ?",
            (order_id, session["user"])).fetchone()
        if not order:
            flash("Order not found.", "error")
            return redirect(url_for("orders"))
        items = conn.execute(
            "SELECT * FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
        return render_template("order.html", order=order, items=items)

    return app


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="BookHaven demo store")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8001)
    args = ap.parse_args()
    srv = make_server(args.host, args.port, create_app(), threaded=True)
    print(f"BookHaven running at http://{args.host}:{args.port}")
    srv.serve_forever()
