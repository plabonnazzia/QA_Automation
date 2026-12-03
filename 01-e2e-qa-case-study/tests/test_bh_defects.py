"""Defect-reproduction tests — one per seeded bug.

Each test asserts the SPEC-EXPECTED behavior (not what the code currently
does) and is marked xfail(strict=True). That gives three guarantees:

1. Today the test genuinely fails -> the bug is real and reproduced.
2. strict=True -> if somebody "fixes" the app, the test XPASSes and the
   suite FAILS, forcing the marker to be removed. A stale bug marker can
   never hide a regression.
3. The xfail reason links the test to the bug report ID.

Every test also captures a screenshot of the buggy UI state first, so the
bug report in docs/bug-reports/ ships with real visual evidence.
"""
import pytest
from playwright.sync_api import expect
from urllib.parse import quote

from bh_steps import add_to_cart

pytestmark = [pytest.mark.e2e, pytest.mark.defect]


@pytest.mark.xfail(strict=True, reason="BUG-01: /cart/update accepts qty<=0 -> negative totals (docs/bug-reports/BUG-01.md)")
def test_zero_and_negative_quantity_rejected(page, base_url, signup, evidence):
    signup("bug01")
    add_to_cart(page, base_url, book_id=1, qty=1)
    page.get_by_test_id("cart-qty-1").fill("-2")
    page.get_by_test_id("cart-update-1").click()
    evidence("bug-01-negative-quantity")
    # Spec: server rejects with an explanatory error and leaves qty unchanged.
    expect(page.get_by_test_id("flash")).to_contain_text(
        "Quantity must be between 1 and available stock")
    expect(page.get_by_test_id("cart-total")).not_to_contain_text("-")


@pytest.mark.xfail(strict=True, reason="BUG-02: BOOKLOVER promo truncates cents instead of half-up rounding (docs/bug-reports/BUG-02.md)")
def test_promo_discount_uses_half_up_rounding(page, base_url, signup, evidence):
    signup("bug02")
    add_to_cart(page, base_url, book_id=2, qty=1)  # subtotal $44.95
    page.get_by_test_id("promo-input").fill("BOOKLOVER")
    page.get_by_test_id("promo-apply").click()
    evidence("bug-02-promo-rounding")
    # Spec: 10% of 4495c = 449.5c -> round half-up = 450c -> total $40.45.
    # Actual (truncated): 449c -> total $40.46, a 1-cent overcharge.
    expect(page.get_by_test_id("cart-total")).to_have_text("$40.45")


@pytest.mark.xfail(strict=True, reason="BUG-03: checkout with empty cart creates a $0.00 order (docs/bug-reports/BUG-03.md)")
def test_empty_cart_checkout_is_blocked(page, base_url, signup, evidence):
    signup("bug03")
    page.goto(f"{base_url}/cart")
    expect(page.get_by_test_id("cart-empty")).to_be_visible()
    page.get_by_test_id("checkout-btn").click()
    evidence("bug-03-empty-checkout")
    # Spec: "Your cart is empty." error; user stays on the cart page.
    expect(page.get_by_test_id("flash")).to_contain_text("Your cart is empty")
    expect(page.get_by_test_id("cart-empty")).to_be_visible()


@pytest.mark.xfail(strict=True, reason="BUG-04: search SQL built by %-formatting -> 500 on quote char (docs/bug-reports/BUG-04.md)")
def test_search_handles_quote_characters_safely(page, base_url, evidence):
    query = quote("can't")
    response = page.goto(f"{base_url}/?q={query}")
    evidence("bug-04-search-500")
    # Spec: any input returns HTTP 200; unmatched queries show a friendly message.
    assert response.status == 200, f"search crashed with HTTP {response.status}"
    expect(page.get_by_test_id("search-no-results")).to_be_visible()


@pytest.mark.xfail(strict=True, reason="BUG-05: logout keeps session cart -> next user inherits it (docs/bug-reports/BUG-05.md)")
def test_logout_clears_cart_for_next_user(page, base_url, signup, evidence):
    signup("bug05a")  # user A
    add_to_cart(page, base_url, book_id=3, qty=1)
    page.get_by_test_id("nav-logout").click()
    signup("bug05b")  # user B logs in on the SAME browser session
    page.goto(f"{base_url}/cart")
    evidence("bug-05-cart-leak")
    # Spec: a fresh user starts with an empty cart.
    expect(page.get_by_test_id("cart-empty")).to_be_visible()
