"""Happy-path + boundary E2E journeys that MUST pass against the spec.

These are the "requirement verification" layer: each test asserts the
business-expected behavior, never the implementation's current behavior.
"""
import pytest
from playwright.sync_api import expect

from bh_steps import add_to_cart

pytestmark = pytest.mark.e2e


def test_register_login_logout_cycle(page, base_url, signup):
    email = signup("cycle")
    expect(page.get_by_test_id("nav-user")).to_contain_text("Cycle Tester")
    page.get_by_test_id("nav-logout").click()
    expect(page.get_by_test_id("nav-login")).to_be_visible()
    # Log back in with the same credentials
    page.get_by_test_id("nav-login").click()
    page.get_by_test_id("login-email").fill(email)
    page.get_by_test_id("login-password").fill("Sup3rSecret!")
    page.get_by_test_id("login-submit").click()
    expect(page.get_by_test_id("nav-user")).to_contain_text("Cycle Tester")


def test_register_short_password_rejected(page, base_url):
    page.goto(f"{base_url}/register")
    page.get_by_test_id("register-name").fill("Short Pass")
    page.get_by_test_id("register-email").fill("shortpass@example.com")
    page.get_by_test_id("register-password").fill("short")
    page.get_by_test_id("register-submit").click()
    expect(page.get_by_test_id("flash")).to_contain_text("at least 8 characters")


def test_duplicate_email_rejected(page, base_url):
    email = "dupcheck@example.com"
    for _ in range(2):
        page.goto(f"{base_url}/register")
        page.get_by_test_id("register-name").fill("Dup Check")
        page.get_by_test_id("register-email").fill(email)
        page.get_by_test_id("register-password").fill("Sup3rSecret!")
        page.get_by_test_id("register-submit").click()
    expect(page.get_by_test_id("flash")).to_contain_text("already registered")


def test_add_item_and_cart_math(page, base_url, signup):
    signup("math")
    add_to_cart(page, base_url, book_id=1, qty=2)  # 2 × $29.99
    expect(page.get_by_test_id("cart-line-1")).to_have_text("$59.98")
    expect(page.get_by_test_id("cart-subtotal")).to_have_text("$59.98")
    expect(page.get_by_test_id("cart-total")).to_have_text("$59.98")


def test_update_quantity_recalculates(page, base_url, signup):
    signup("recalc")
    add_to_cart(page, base_url, book_id=1, qty=1)
    page.get_by_test_id("cart-qty-1").fill("3")
    page.get_by_test_id("cart-update-1").click()
    expect(page.get_by_test_id("cart-line-1")).to_have_text("$89.97")
    expect(page.get_by_test_id("cart-total")).to_have_text("$89.97")


def test_boundary_qty_equals_stock_is_accepted(page, base_url, signup):
    """Boundary: qty == stock (8 for book 2) must be accepted."""
    signup("boundary")
    add_to_cart(page, base_url, book_id=2, qty=1)
    page.get_by_test_id("cart-qty-2").fill("8")
    page.get_by_test_id("cart-update-2").click()
    expect(page.get_by_test_id("cart-line-2")).to_have_text("$359.60")
    expect(page.get_by_test_id("cart-total")).to_have_text("$359.60")


def test_checkout_creates_order(page, base_url, signup):
    signup("checkout")
    add_to_cart(page, base_url, book_id=1, qty=2)
    add_to_cart(page, base_url, book_id=3, qty=1)
    expect(page.get_by_test_id("cart-total")).to_have_text("$78.97")  # 59.98 + 18.99
    page.get_by_test_id("checkout-btn").click()
    expect(page.get_by_test_id("order-confirmed")).to_be_visible()
    expect(page.get_by_test_id("order-item-1")).to_contain_text("The Pragmatic Coder")
    expect(page.get_by_test_id("order-total")).to_have_text("$78.97")
    # The order must be listed on the orders page. Order IDs are NOT assumed
    # to be #1: the defect-reproduction suite legitimately creates orders
    # before this test runs (alphabetical file order), so we resolve the ID
    # from the confirmation URL instead of hard-coding it.
    import re as _re
    order_id = _re.search(r"/orders/(\d+)", page.url).group(1)
    page.goto(f"{base_url}/orders")
    expect(page.get_by_test_id(f"order-link-{order_id}")).to_contain_text(
        f"Order #{order_id}")


def test_search_filters_results(page, base_url):
    page.goto(f"{base_url}/?q=Testing")
    rows = page.locator("[data-testid^='catalog-book-']")
    expect(rows).to_have_count(1)
    expect(page.get_by_test_id("catalog-book-4")).to_contain_text("Testing Like a Pro")


def test_search_no_results_is_graceful(page, base_url):
    page.goto(f"{base_url}/?q=zzzznope")
    expect(page.get_by_test_id("search-no-results")).to_be_visible()
