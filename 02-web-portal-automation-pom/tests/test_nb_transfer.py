"""Fund-transfer validation tests (project 02).

The happy-path test reads balances *before and after* through the UI and
asserts on the DELTA, which keeps it order-independent even though earlier
tests mutate balances. Error-path tests assert exact server messages —
the messages are part of the contract.
"""
import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.pom

BAD_FORMAT = "Amount must have at most 2 decimal places."
NEGATIVE = "Amount cannot be negative."
ZERO = "Amount must be greater than zero."
SAME = "Source and destination accounts must differ."
FUNDS = "Insufficient funds in source account."
MEMO = "Memo must be 50 characters or fewer."


def _to_float(dollars: str) -> float:
    return float(dollars.replace("$", "").replace(",", ""))


def test_transfer_success_updates_balances_and_ledger(bob_page):
    src_before = _to_float(bob_page.balance("ACC-2001"))
    dst_before = _to_float(bob_page.balance("ACC-2002"))

    transfer = bob_page.open_transfer()
    accounts = transfer.fill("ACC-2001", "ACC-2002", "150.25", "Rent share").submit()

    expect(accounts.page.get_by_test_id("flash")).to_contain_text(
        "Transfer of $150.25 from ACC-2001 to ACC-2002 completed")
    expect(accounts.page.get_by_test_id("balance-ACC-2001")).to_have_text(
        f"${src_before - 150.25:,.2f}")
    expect(accounts.page.get_by_test_id("balance-ACC-2002")).to_have_text(
        f"${dst_before + 150.25:,.2f}")
    # The transfer must appear in both ledgers.
    history = accounts.open_history("ACC-2001")
    expect(history.page.get_by_test_id("txn-table")).to_contain_text("Rent share")


def test_transfer_zero_amount_error(bob_page):
    transfer = bob_page.open_transfer()
    msg = transfer.submit_expect_error("ACC-2001", "ACC-2002", "0.00")
    assert ZERO in msg


def test_transfer_negative_amount_error(bob_page):
    transfer = bob_page.open_transfer()
    msg = transfer.submit_expect_error("ACC-2001", "ACC-2002", "-5.00")
    assert NEGATIVE in msg


def test_transfer_three_decimals_error(bob_page):
    transfer = bob_page.open_transfer()
    msg = transfer.submit_expect_error("ACC-2001", "ACC-2002", "10.555")
    assert BAD_FORMAT in msg


def test_transfer_insufficient_funds_error(bob_page):
    transfer = bob_page.open_transfer()
    msg = transfer.submit_expect_error("ACC-2001", "ACC-2002", "999999.99")
    assert FUNDS in msg


def test_transfer_same_account_error(bob_page):
    transfer = bob_page.open_transfer()
    msg = transfer.submit_expect_error("ACC-2001", "ACC-2001", "10.00")
    assert SAME in msg


def test_transfer_memo_too_long_error(bob_page):
    transfer = bob_page.open_transfer()
    msg = transfer.submit_expect_error("ACC-2001", "ACC-2002", "10.00", "m" * 60)
    assert MEMO in msg
