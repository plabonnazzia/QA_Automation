"""Pagination + session-navigation tests (project 02).

ACC-1001 is seeded with exactly 35 transactions -> 4 pages of 10/10/10/5.
Pagination tests run against alice, transfers run against bob, so the
suites never mutate each other's data (row counts stay stable).
"""
import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.pom


def test_pagination_first_page(alice_page):
    history = alice_page.open_history("ACC-1001")
    expect(history.page.get_by_test_id("txn-page-indicator")).to_have_text(
        "Page 1 of 4 (35 transactions)")
    assert history.visible_rows() == 10
    history.expect_prev_disabled(True)
    history.expect_next_disabled(False)


def test_pagination_next_then_prev(alice_page):
    history = alice_page.open_history("ACC-1001")
    history = history.click_next()
    expect(history.page.get_by_test_id("txn-page-indicator")).to_have_text(
        "Page 2 of 4 (35 transactions)")
    history.expect_prev_disabled(False)
    history = history.click_prev()
    expect(history.page.get_by_test_id("txn-page-indicator")).to_contain_text("Page 1 of 4")


def test_pagination_last_page(alice_page):
    history = alice_page.open_history("ACC-1001").open_page(4)
    expect(history.page.get_by_test_id("txn-page-indicator")).to_have_text(
        "Page 4 of 4 (35 transactions)")
    assert history.visible_rows() == 5
    history.expect_next_disabled(True)
    history.expect_prev_disabled(False)


def test_pagination_out_of_range_page_is_clamped(alice_page):
    history = alice_page.open_history("ACC-1001").open_page(99)
    expect(history.page.get_by_test_id("txn-page-indicator")).to_contain_text("Page 4 of 4")


def test_logout_then_navigating_back_requires_login(bob_page):
    bob_page.logout()
    bob_page.page.goto(f"{bob_page.base_url}/transfer")
    expect(bob_page.page.get_by_test_id("login-username")).to_be_visible()
