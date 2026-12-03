from __future__ import annotations

"""TransferPage — form interaction + server-side error surfacing.

The error element only exists in the DOM when the server rejects the
request, so tests use expect(...) on it: Playwright retries until the
element appears (or times out) — no sleeps needed.
"""
from playwright.sync_api import Page, expect

from pages.accounts import AccountsPage
from pages.base import BasePage


class TransferPage(BasePage):
    path = "/transfer"

    def fill(self, src: str, dst: str, amount: str, memo: str = "") -> "TransferPage":
        self.page.get_by_test_id("transfer-from").select_option(src)
        self.page.get_by_test_id("transfer-to").select_option(dst)
        self.page.get_by_test_id("transfer-amount").fill(amount)
        self.page.get_by_test_id("transfer-memo").fill(memo)
        return self

    def submit(self) -> AccountsPage | "TransferPage":
        self.page.get_by_test_id("transfer-submit").click()
        if "/accounts" in self.page.url:
            return AccountsPage(self.page, self.base_url)
        return self  # validation error: still on the form

    def submit_expect_error(self, src: str, dst: str, amount: str,
                            memo: str = "") -> str:
        self.fill(src, dst, amount, memo)
        self.submit()
        expect(self.page.get_by_test_id("transfer-error")).to_be_visible()
        return self.page.get_by_test_id("transfer-error").inner_text()
