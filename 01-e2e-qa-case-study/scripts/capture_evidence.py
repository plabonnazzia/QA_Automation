#!/usr/bin/env python3
"""Captures real, reproducible UI evidence for each seeded bug into
reports/evidence/*.png — the same journeys the xfail tests run.

Usage:  python3 scripts/capture_evidence.py
"""
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from playwright.sync_api import sync_playwright

from bookhaven.boot import boot_app

OUT = Path(__file__).resolve().parents[1] / "reports" / "evidence"


def register(pw_page, base, prefix):
    import uuid
    email = f"{prefix}_{uuid.uuid4().hex[:6]}@example.com"
    pw_page.goto(f"{base}/register")
    pw_page.get_by_test_id("register-name").fill(prefix.title())
    pw_page.get_by_test_id("register-email").fill(email)
    pw_page.get_by_test_id("register-password").fill("Sup3rSecret!")
    pw_page.get_by_test_id("register-submit").click()
    pw_page.get_by_test_id("login-email").fill(email)
    pw_page.get_by_test_id("login-password").fill("Sup3rSecret!")
    pw_page.get_by_test_id("login-submit").click()
    pw_page.get_by_test_id("nav-user").wait_for()


def main():
    app = boot_app()
    base = app.url
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])

        # Each journey gets a FRESH browser context (fresh cookie jar /
        # session). Sharing one context across journeys contaminated the
        # BUG-02/03 evidence with BUG-05's leaked cart — isolation matters
        # in scripts just as much as in suites.
        def fresh_page():
            ctx = browser.new_context()
            page = ctx.new_page()
            page.set_default_timeout(8000)
            return ctx, page

        # BUG-01: negative quantity -> negative totals
        ctx, page = fresh_page()
        register(page, base, "bug01")
        page.goto(f"{base}/")
        page.get_by_test_id("add-qty-1").select_option("1")
        page.get_by_test_id("add-1").click()
        page.get_by_test_id("cart-qty-1").fill("-2")
        page.get_by_test_id("cart-update-1").click()
        page.get_by_test_id("cart-total").wait_for()
        page.screenshot(path=str(OUT / "bug-01-negative-quantity.png"), full_page=True)
        print("bug-01 total shows:", page.get_by_test_id("cart-total").inner_text())
        ctx.close()

        # BUG-02: promo rounding -> 1-cent overcharge
        ctx, page = fresh_page()
        register(page, base, "bug02")
        page.goto(f"{base}/")
        page.get_by_test_id("add-qty-2").select_option("1")
        page.get_by_test_id("add-2").click()
        page.get_by_test_id("promo-input").fill("BOOKLOVER")
        page.get_by_test_id("promo-apply").click()
        page.get_by_test_id("cart-total").wait_for()
        page.screenshot(path=str(OUT / "bug-02-promo-rounding.png"), full_page=True)
        print("bug-02 total shows:", page.get_by_test_id("cart-total").inner_text(), "(spec expects $40.45)")
        ctx.close()

        # BUG-03: empty-cart checkout -> $0.00 order
        ctx, page = fresh_page()
        register(page, base, "bug03")
        page.goto(f"{base}/cart")
        page.get_by_test_id("checkout-btn").click()
        page.get_by_test_id("order-confirmed").wait_for()
        page.screenshot(path=str(OUT / "bug-03-empty-checkout.png"), full_page=True)
        print("bug-03 empty cart produced:", page.get_by_test_id("order-total").inner_text(), "order")
        ctx.close()

        # BUG-04: quote character in search -> HTTP 500
        ctx, page = fresh_page()
        register(page, base, "bug04")
        query = quote("can't")
        resp = page.goto(f"{base}/?q={query}")
        page.wait_for_timeout(300)
        page.screenshot(path=str(OUT / "bug-04-search-500.png"), full_page=True)
        print("bug-04 search 'can't' returned HTTP", resp.status)
        ctx.close()

        # BUG-05: cart leaks across logout/login (this journey DELIBERATELY
        # stays inside ONE context — that is exactly what the bug requires)
        ctx, page = fresh_page()
        register(page, base, "bug05a")
        page.goto(f"{base}/")
        page.get_by_test_id("add-qty-3").select_option("1")
        page.get_by_test_id("add-3").click()
        page.get_by_test_id("nav-logout").click()
        register(page, base, "bug05b")
        page.goto(f"{base}/cart")
        page.wait_for_timeout(300)
        page.screenshot(path=str(OUT / "bug-05-cart-leak.png"), full_page=True)
        leaked = page.locator("[data-testid^='cart-row-']").count()
        print("bug-05 fresh user cart rows:", leaked, "(spec expects 0)")
        ctx.close()

        browser.close()
    app.stop()
    print(f"\nEvidence saved to {OUT}")


if __name__ == "__main__":
    main()
