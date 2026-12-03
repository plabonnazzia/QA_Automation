"""Shared step helpers for the BookHaven suites.

NOTE (monorepo lesson): helpers must NOT live in conftest.py and be imported
via `from conftest import ...` — every project has a conftest.py and pytest
resolves them under the same module name, so cross-project imports grab the
WRONG conftest. A uniquely-named module (bh_steps) avoids the collision.
"""
from playwright.sync_api import Page


def add_to_cart(page: Page, base_url: str, book_id: int, qty: int = 1):
    page.goto(f"{base_url}/")
    page.get_by_test_id(f"add-qty-{book_id}").select_option(str(qty))
    page.get_by_test_id(f"add-{book_id}").click()
    page.get_by_test_id("cart-table").wait_for()
