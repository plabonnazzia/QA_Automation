"""BasePage: behavior shared by every page object.

Locator philosophy (see docs/technical-learning-guide.md §POM):
- Prefer `data-testid` attributes: stable, semantics live in the app, and
  they decouple tests from styling/copy changes.
- Never sleep(); rely on Playwright's auto-waiting + expect() retries.
"""
from playwright.sync_api import Page, expect


class BasePage:
    path = "/"

    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url

    def open(self) -> "BasePage":
        self.page.goto(f"{self.base_url}{self.path}")
        return self

    def flash_text(self) -> str | None:
        """Text of the current flash message, or None when absent.
        .first guards against stacked flashes in edge cases."""
        loc = self.page.get_by_test_id("flash").first
        if loc.count() == 0 or not loc.is_visible():
            return None
        return loc.inner_text()

    def expect_flash(self, substring: str) -> None:
        expect(self.page.get_by_test_id("flash").first).to_contain_text(substring)

    def nav_user(self) -> str:
        return self.page.get_by_test_id("nav-user").inner_text()

    def logout(self) -> None:
        self.page.get_by_test_id("nav-logout").click()
