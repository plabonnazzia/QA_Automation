# 02 — Web Portal Automation with Page Object Model: NimbusBank

![Python](https://img.shields.io/badge/Python-3.13-blue?logo=python&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-1.65-2EAD33?logo=playwright&logoColor=white)
![Tests](https://img.shields.io/badge/tests-18-9B9B9A)
![Passed](https://img.shields.io/badge/passed-18-success)
![Sleeps](https://img.shields.io/badge/hardcoded_sleeps-0-success)

> [!IMPORTANT]
> A demo internet-banking portal (auth + lockout, accounts, fund transfer, paginated
> history) driven by a Page Object Model suite. **18/18 passed in 6.56 s** on 2026-12-03 —
> zero hardcoded sleeps, order-independent assertions, user-partitioned test data.

## Architecture

```mermaid
flowchart TB
    subgraph tests["Tests — intent & oracles only"]
        A["test_nb_auth.py<br/>login/lockout/session"]
        B["test_nb_transfer.py<br/>7 validation rules"]
        C["test_nb_navigation.py<br/>pagination 35 rows → 4 pages"]
    end
    subgraph pom["Page Objects — the only place that knows the DOM"]
        P1["LoginPage<br/>login() → AccountsPage | LoginPage"]
        P2["AccountsPage<br/>balance(), open_transfer(), open_history()"]
        P3["TransferPage<br/>fill(), submit(), submit_expect_error()"]
        P4["TransactionsPage<br/>pager, indicator, visible_rows()"]
    end
    APP["NimbusBank Flask app<br/>data-testid hooks on every element"]
    tests --> pom --> APP
```

## Result table (real run, 6.56 s wall time)

| Suite file | Tests | Outcome |
|---|---|---|
| `tests/test_nb_auth.py` | 6 | ✅ success, wrong password, empty fields, **lockout after 3 (correct password also rejected)**, auth guard, logout invalidation |
| `tests/test_nb_transfer.py` | 7 | ✅ success + exact-copy errors: zero / negative / 3-decimals / insufficient funds / same account / memo > 50 |
| `tests/test_nb_navigation.py` | 5 | ✅ pages 1→2→1, last page (5 rows), out-of-range clamp (page 99 → 4), protected-page redirect |

## Sample: actions and assertions live on different layers

```python
def test_transfer_success_updates_balances_and_ledger(bob_page):
    src_before = _to_float(bob_page.balance("ACC-2001"))
    dst_before = _to_float(bob_page.balance("ACC-2002"))

    transfer = bob_page.open_transfer()
    accounts = transfer.fill("ACC-2001", "ACC-2002", "150.25", "Rent share").submit()

    expect(accounts.page.get_by_test_id("flash")).to_contain_text(
        "Transfer of $150.25 from ACC-2001 to ACC-2002 completed")
    expect(accounts.page.get_by_test_id("balance-ACC-2001")).to_have_text(
        f"${src_before - 150.25:,.2f}")          # DELTA assertion → order-independent
```

## Design decisions that make it stable (details in the learning guide)

| Decision | Mechanism | Flake class it kills |
|---|---|---|
| `data-testid` locators | semantic contract with the app | markup/style churn |
| `expect(...)` retried assertions only | Playwright auto-waiting | network/DOM races |
| Fresh browser context per test | new cookie jar → new session | auth/cart state bleed |
| User partitioning (alice/bob/carol) | no shared mutable rows | test-order coupling |
| Delta assertions on balances | before/after arithmetic | absolute-value drift |
| Lockout on dedicated user `carol` | mutates only its own state | cross-suite lockouts |

## Directory tree

```
02-web-portal-automation-pom/
├── README.md
├── nimbusbank/                ← target app (Flask + SQLite; lockout, transfers, pagination)
│   ├── server.py              ← layered validation: parse→decimals→sign→same→funds→memo
│   └── templates/             ← login / accounts / transfer / transactions
├── pages/                     ← THE Page Object Model
│   ├── base.py                ← flash helpers, nav, open()
│   ├── login.py, accounts.py, transfer.py, transactions.py
├── tests/
│   ├── conftest.py            ← ephemeral server; fixtures return page objects
│   ├── test_nb_auth.py, test_nb_transfer.py, test_nb_navigation.py
├── docs/technical-learning-guide.md
└── reports/report.html / report.json   ← real run outputs
```

## Setup & run

```bash
pip install -r ../requirements.txt && python3 -m playwright install chromium

python3 -m pytest tests -v \
  --html=reports/report.html --self-contained-html \
  --json-report --json-report-file=reports/report.json

# manual exploration:  python3 -m nimbusbank.server --port 8002
# demo users: alice/alice-pass-123 · bob/bob-pass-456 · carol/carol-pass-789
```

**Learning guide:** [`docs/technical-learning-guide.md`](docs/technical-learning-guide.md)
