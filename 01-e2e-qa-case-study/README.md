# 01 — E2E QA Case Study: BookHaven

![Python](https://img.shields.io/badge/Python-3.13-blue?logo=python&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-1.65-2EAD33?logo=playwright&logoColor=white)
![Tests](https://img.shields.io/badge/tests-14-9B9B9A)
![Passed](https://img.shields.io/badge/passed-9-success)
![Xfail guards](https://img.shields.io/badge/xfail_(known_defects)-5-informational)
![Critical bugs](https://img.shields.io/badge/critical_bugs-2-red)

> [!IMPORTANT]
> A mock bookstore was built *with the spec in one hand and five deliberate defects in the
> other*. The Playwright suite then found all five **for real** — every bug report below links
> to an actual captured screenshot and a live curl/HTTP transcript. Run numbers are from the
> execution of 2026-12-03 (see `reports/report.html` / `report.json`).

## Result table (real run, 26.67 s wall time)

| Suite file | Tests | Outcome |
|---|---|---|
| `tests/test_bh_happy.py` | 9 | ✅ 9 passed — register/login/logout, cart math, boundary qty=stock, checkout, search |
| `tests/test_bh_defects.py` | 5 | 🐞 5 xfailed — one strict-xfail reproduction per seeded defect |

## Journey map

```mermaid
flowchart LR
    A["Register<br/>AC-1"] --> B["Login<br/>AC-2"] --> C["Catalog &<br/>search AC-7"]
    C --> D["Cart add/update<br/>AC-3, AC-4"] --> E["Promo<br/>AC-5"] --> F["Checkout<br/>AC-6"]
    F --> G["Order history"]
    D -.BUG-01.-> X1["negative totals"]
    E -.BUG-02.-> X2["1¢ overcharge"]
    F -.BUG-03.-> X3["$0.00 order"]
    C -.BUG-04.-> X4["SQLi / HTTP 500"]
    B -.BUG-05.-> X5["cart leaks<br/>across logout"]
```

## Defects found (all reproduced live — see `docs/bug-reports/`)

| ID | Severity | One-line defect | Evidence |
|---|---|---|---|
| BUG-01 | Critical | qty update accepts −2 → **−$59.98** totals, checkout proceeds | `reports/evidence/bug-01-negative-quantity.png` |
| BUG-02 | Medium | promo truncates: **$40.46** instead of $40.45 (1¢ overcharge) | `reports/evidence/bug-02-promo-rounding.png` |
| BUG-03 | High | empty cart checks out → **$0.00 order** persisted | `reports/evidence/bug-03-empty-checkout.png` |
| BUG-04 | Critical | search builds SQL by `%`-formatting: `can't` → **HTTP 500**; tautology → all 8 rows | `reports/evidence/bug-04-search-500.png` |
| BUG-05 | High | logout keeps cart → next user on the browser inherits it | `reports/evidence/bug-05-cart-leak.png` |

Live curl transcript (2026-12-03, server on :8001):

```
GET /?q=Testing                      → HTTP 200
GET /?q=can%27t                      → HTTP 500   (sqlite3.OperationalError: near "t")
GET /?q=%27+OR+%271%27+LIKE+%271     → 200, all 8 catalog rows returned
```

## Sample: the strict-xfail quarantine pattern

```python
@pytest.mark.xfail(strict=True,
    reason="BUG-02: BOOKLOVER promo truncates cents instead of half-up rounding")
def test_promo_discount_uses_half_up_rounding(page, base_url, signup, evidence):
    signup("bug02")
    add_to_cart(page, base_url, book_id=2, qty=1)          # subtotal $44.95
    page.get_by_test_id("promo-input").fill("BOOKLOVER")
    page.get_by_test_id("promo-apply").click()
    evidence("bug-02-promo-rounding")                       # real screenshot
    expect(page.get_by_test_id("cart-total")).to_have_text("$40.45")  # spec §AC-5
```

Fails today (bug open) and **fails CI if the app is fixed without removing the marker** —
a stale bug record can never hide a regression.

## Directory tree

```
01-e2e-qa-case-study/
├── README.md                  ← this file
├── bookhaven/                 ← target app (Flask + SQLite, 5 seeded defects documented)
│   ├── server.py              ← every defect tagged with a BUG-xx comment
│   ├── boot.py                ← ephemeral-port server factory for tests
│   └── templates/             ← catalog / cart / auth / orders (data-testid hooks)
├── tests/
│   ├── conftest.py            ← session server + fresh browser context per test
│   ├── bh_steps.py            ← shared steps (named module: avoids conftest collision)
│   ├── test_bh_happy.py       ← 9 spec tests (equivalence classes & valid boundaries)
│   └── test_bh_defects.py     ← 5 strict-xfail defect reproductions
├── scripts/capture_evidence.py← standalone evidence capture for all 5 bugs
├── docs/
│   ├── test-plan.md           ← ACs, boundary/equivalence analysis, charters
│   ├── technical-learning-guide.md
│   └── bug-reports/BUG-01..05.md  ← severity, repro, root cause, evidence links
└── reports/
    ├── report.html / report.json  ← real run outputs
    └── evidence/*.png             ← 5 captured screenshots
```

## Setup & run

```bash
pip install -r ../requirements.txt && python3 -m playwright install chromium

python3 -m pytest tests -v \
  --html=reports/report.html --self-contained-html \
  --json-report --json-report-file=reports/report.json

# manual exploration:      python3 -m bookhaven.server --port 8001
# regenerate evidence:     python3 scripts/capture_evidence.py
```

**Learning guide:** [`docs/technical-learning-guide.md`](docs/technical-learning-guide.md)
· **Test plan:** [`docs/test-plan.md`](docs/test-plan.md)
