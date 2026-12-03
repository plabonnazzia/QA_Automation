"""Authentication & session-security tests (project 02).

`carol` is dedicated to the lockout test so the test mutates only its own
state — a clean demonstration of test-data isolation.
"""
import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.pom


def test_login_success_shows_accounts(login_page):
    accounts = login_page.login("alice", "alice-pass-123")
    assert "/accounts" in accounts.page.url
    expect(accounts.page.get_by_test_id("accounts-table")).to_be_visible()
    expect(accounts.page.get_by_test_id("balance-ACC-1001")).to_contain_text("$5,000.00")


def test_login_wrong_password_shows_error(login_page):
    msg = login_page.login_expect_error("alice", "wrong-password")
    assert "Invalid username or password" in msg


def test_login_empty_fields_shows_error(login_page):
    msg = login_page.login_expect_error("", "")
    assert "Invalid username or password" in msg


def test_lockout_after_three_failures(login_page):
    for _ in range(3):
        msg = login_page.login_expect_error("carol", "bad-guess")
    assert "locked" in msg.lower()
    # Even the CORRECT password must be rejected while locked.
    msg = login_page.login_expect_error("carol", "carol-pass-789")
    assert "locked" in msg.lower()


def test_unauthenticated_request_redirects_to_login(page, base_url):
    page.goto(f"{base_url}/accounts")
    expect(page.get_by_test_id("login-username")).to_be_visible()
    assert "/login" in page.url


def test_logout_invalidates_session(alice_page):
    alice_page.logout()
    assert "/login" in alice_page.page.url
    # Replaying a protected URL must bounce back to login, not show data.
    alice_page.page.goto(f"{alice_page.base_url}/accounts")
    assert "/login" in alice_page.page.url
