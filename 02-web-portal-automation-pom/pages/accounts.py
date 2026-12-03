from __future__ import annotations

"""AccountsPage — balances + recent activity + navigation."""
from playwright.sync_api import Page, expect

from pages.base import BasePage


class AccountsPage(BasePage):
    path = "/accounts"

    def balance(self, account: str) -> str:
        return self.page.get_by_test_id(f"balance-{account}").inner_text()

    def expect_balance(self, account: str, expected: str) -> None:
        expect(self.page.get_by_test_id(f"balance-{account}")).to_have_text(expected)

    def open_transfer(self) -> "TransferPage":
        from pages.transfer import TransferPage
        self.page.get_by_test_id("go-transfer").click()
        return TransferPage(self.page, self.base_url)

    def open_history(self, account: str) -> "TransactionsPage":
        from pages.transactions import TransactionsPage
        self.page.get_by_test_id(f"history-{account}").click()
        return TransactionsPage(self.page, self.base_url, account)
