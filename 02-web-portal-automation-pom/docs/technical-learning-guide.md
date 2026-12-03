# Project 02 Learning Guide — POM Automation (NimbusBank)

## Page object boundaries: one class per screen, actions return pages

`LoginPage.login()` returns either `AccountsPage` (success) or `LoginPage` (failure) — the
object returned mirrors where the app actually navigates. That single convention buys three
things: tests read as journeys (`alice_page.open_transfer().fill(...).submit()`), wrong-page
usage becomes obvious, and URL assertions live in exactly one place.

`TransactionsPage` takes its account number in the constructor and builds `path` from it —
page state ("which account's history am I on") belongs to the page object, not the test.

## The flash-message API: one helper, retried assertions

`BasePage.expect_flash(substring)` wraps `expect(...).to_contain_text(...)` so every test
asserts *visible, settled* text. `.first` guards against stacked flash messages (login +
welcome) — a subtle flake source when multiple flashes render.

## Error-path tests assert exact copy (and why that is deliberate)

`assert ZERO in msg` where `ZERO = "Amount must be greater than zero."` — the message **is
part of the contract**: support teams read it, users act on it, and regex-free substring
matching tolerates prefix/suffix copy changes without tolerating a *semantic* change. Contrast
with matching on CSS classes, which couples tests to styling.

## Delta assertions instead of absolute values

`test_transfer_success_updates_balances_and_ledger` reads both balances *before* the transfer
and asserts `src_before − 150.25` / `dst_before + 150.25` after. If the suite runs once or
fifty times, expectations stay correct — order-independence by construction. The ledger
(rows) is then verified through `open_history(...)`, closing the loop UI → action → UI.

## Data partitioning as isolation strategy

Three users, three suites, zero overlap: `alice` = pagination (seeded 35 transactions → 4
pages, the *only* reason the "Page 4 of 4" expectation is stable), `bob` = transfers (mutating
balances is safe because assertions are deltas), `carol` = lockout (its failure counter is
global server state; giving it a dedicated user means the lockout test mutates only what it
owns). Compare with the naive approach (reset the DB between tests) — partitioning avoids
teardown complexity and mirrors how staging environments are actually shared.

## Pagination mechanics worth noticing

Server-side pagination is asserted through **three independent observables**: the indicator
text ("Page 4 of 4 (35 transactions)"), the visible row count (10/10/10/5), and the pager
edges (`aria-disabled="true"`). Out-of-range pages are clamped — tested at page=99, an
equivalence-class representative for "any invalid page number".

## Lockout test design

`test_lockout_after_three_failures` drives exactly 3 failures (the rule), then asserts the
4th attempt is rejected *even with the correct password* — that last assertion is the real
security property (an attacker does not stop guessing politely). The 60s lock is never
awaited: time-dependent behavior is asserted as a state ("locked now"), not by sleeping.
