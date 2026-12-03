from __future__ import annotations

"""LoginPage — the only page object that knows how to authenticate.

Modeling choice: login() returns the page object for wherever the app
navigates next (AccountsPage on success). Page objects return page
objects so tests read like the user journey, not like DOM plumbing.
"""
from playwright.sync_api import Page

from pages.accounts import AccountsPage
from pages.base import BasePage


class LoginPage(BasePage):
    path = "/login"

    def login(self, username: str, password: str) -> AccountsPage | "LoginPage":
        self.page.get_by_test_id("login-username").fill(username)
        self.page.get_by_test_id("login-password").fill(password)
        self.page.get_by_test_id("login-submit").click()
        if "/accounts" in self.page.url:
            return AccountsPage(self.page, self.base_url)
        return self

    def login_expect_error(self, username: str, password: str) -> str:
        """Submit credentials that must fail; returns the visible error."""
        self.login(username, password)
        return self.flash_text() or ""
