"""TransactionsPage — paginated history.

The app renders prev/next links with aria-disabled="true" at the edges,
so the pager state is assertable without fragile CSS class matching.
"""
from playwright.sync_api import Page, expect

from pages.base import BasePage


class TransactionsPage(BasePage):
    def __init__(self, page: Page, base_url: str, account: str):
        super().__init__(page, base_url)
        self.account = account

    @property
    def path(self) -> str:  # type: ignore[override]
        return f"/transactions/{self.account}"

    def open_page(self, n: int) -> "TransactionsPage":
        self.page.goto(f"{self.base_url}/transactions/{self.account}?page={n}")
        return self

    def visible_rows(self) -> int:
        return self.page.get_by_test_id("txn-row").count()

    def indicator(self) -> str:
        return self.page.get_by_test_id("txn-page-indicator").inner_text()

    def click_next(self) -> "TransactionsPage":
        self.page.get_by_test_id("txn-next").click()
        return self

    def click_prev(self) -> "TransactionsPage":
        self.page.get_by_test_id("txn-prev").click()
        return self

    def expect_next_disabled(self, disabled: bool) -> None:
        expect(self.page.get_by_test_id("txn-next")).to_have_attribute(
            "aria-disabled", "true" if disabled else "false")

    def expect_prev_disabled(self, disabled: bool) -> None:
        expect(self.page.get_by_test_id("txn-prev")).to_have_attribute(
            "aria-disabled", "true" if disabled else "false")
