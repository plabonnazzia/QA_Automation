# 🧪 QA Automation Portfolio — Monorepo

![Python](https://img.shields.io/badge/Python-3.13-blue?logo=python&logoColor=white)
![Pytest](https://img.shields.io/badge/pytest-9.0-green?logo=pytest&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-1.65-2EAD33?logo=playwright&logoColor=white)
![Tests](https://img.shields.io/badge/test_items-93-9B9B9A)
![Passed](https://img.shields.io/badge/passed-88-success)
![Xfailed](https://img.shields.io/badge/xfail_(known_bugs)-5-informational)
![Defects found](https://img.shields.io/badge/defects_found-5_UI_+_1_API-red)
![AI draft flaws](https://img.shields.io/badge/AI_draft_flaws_caught-9_of_11_tests-critical)

> [!IMPORTANT]
> **Four self-contained QA portfolio projects, executed live on 2026-12-03.** Every pass/fail
> number in the tables below comes from a real pytest run in this workspace — reports (HTML +
> JSON), screenshots, and curl transcripts are committed. Ran pytest against target apps and
> logged reproduced bugs.

| # | Project | Focus | Result (real run) |
|---|---|---|---|
| 01 | [`01-e2e-qa-case-study`](01-e2e-qa-case-study/) | Exploratory-driven E2E with Playwright; bug reports + evidence | **9 passed, 5 xfailed** (5 defects reproduced) — 26.7 s |
| 02 | [`02-web-portal-automation-pom`](02-web-portal-automation-pom/) | Page Object Model, zero-sleep sync, data isolation | **18 passed** — 6.6 s |
| 03 | [`03-api-db-validation`](03-api-db-validation/) | REST contract + business rules + DB state via independent connections | before fix: **1 failed/26 passed** → after: **27 passed** |
| 04 | [`04-ai-assisted-regression-workflow`](04-ai-assisted-regression-workflow/) | AI-draft review, hardening, risk-based regression selection | AI draft **9 failed/2 passed** → hardened **34 passed** |

## Repository workflow

```mermaid
flowchart LR
    subgraph targets["Deliberately-imperfect target apps"]
        APP1["📚 BookHaven store<br/>(Flask + SQLite)"]
        APP2["🏦 NimbusBank portal<br/>(Flask + SQLite)"]
        APP3["✅ TaskFlow API<br/>(FastAPI + SQLite)"]
        ENG4["💰 QuotePilot engine<br/>(pure Python)"]
    end
    subgraph suites["Test suites (pytest)"]
        T1["E2E journeys +<br/>strict-xfail defect guards"]
        T2["POM page objects +<br/>auth/transfer/pagination"]
        T3["HTTP contract +<br/>business rules + DB state"]
        T4["Hardened spec-cited tests<br/>+ invariant properties"]
    end
    subgraph outputs["Live artifacts"]
        R1["HTML/JSON reports<br/>+ bug screenshots"]
        R2["Report + before/after<br/>bug evidence"]
        RS["Risk-based<br/>regression selector"]
    end
    APP1 --> T1 --> R1
    APP2 --> T2 --> R2
    APP3 --> T3 --> R2
    ENG4 --> T4 --> R2
    T4 -.changed files.-> RS
```

## Key results (all measured, see [`docs/run-log.md`](docs/run-log.md))

| Suite | Test items | Passed | Xfail | Failed | Wall time |
|---|---|---|---|---|---|
| 01 E2E case study | 14 | 9 | 5 (BUG-01…05) | 0 | 26.67 s |
| 02 POM | 18 | 18 | — | 0 | 6.56 s |
| 03 API+DB **before fix** | 27 | 26 | — | 1 (BUG-API-01) | 0.3 s |
| 03 API+DB **after fix** | 27 | 27 | — | 0 | 0.3 s |
| 04 AI draft (unreviewed) | 11 | 2 | — | 9 (the lesson) | 0.06 s |
| 04 hardened | 34 | 34 | — | 0 | 0.05 s |

Sample defect evidence — BUG-01 (negative quantity accepted):

```
Title              Unit price   Qty    Line total
The Pragmatic Coder  $29.99     -2     -$59.98     ← subtotal/total also -$59.98
```

Sample BUG-API-01 failure signature (API layer lied, DB test caught it):

```
E   AssertionError: assert 'Persist me please' == 'Persisted via PATCH'
   (PATCH /tasks/4 returned 200 with the new title; an independent DB
    connection still saw the old one — the transaction was never committed)
```

## Learning path

1. [`docs/technical-learning-guide.md`](docs/technical-learning-guide.md) — first-principles
   guide: requirements verification, POM mechanics, API/DB validation, AI review, failure
   diagnosis + interview walkthroughs.
2. Each project's own `docs/technical-learning-guide.md` — decisions specific to that code.
3. [`docs/run-log.md`](docs/run-log.md) — every real run with timestamps and versions.
4. [`docs/setup-and-run.md`](docs/setup-and-run.md) — install & execute commands.

## Monorepo layout

```
.
├── README.md                    ← you are here
├── conftest.py                  ← single session-scoped Playwright browser (loop-collision fix)
├── pytest.ini                   ← root config; runs all 4 projects; markers registered
├── requirements.txt             ← pinned to executed versions
├── docs/
│   ├── technical-learning-guide.md   ← the deep-dive study guide
│   ├── run-log.md                    ← real execution results & evidence index
│   └── setup-and-run.md
├── 01-e2e-qa-case-study/        ← BookHaven app + defect-reproducing suite
├── 02-web-portal-automation-pom/← NimbusBank app + POM suite
├── 03-api-db-validation/        ← TaskFlow API + 3-layer test suite
├── 04-ai-assisted-regression-workflow/ ← engine + AI draft + hardened suite
└── scripts/smoke_check.py       ← boots every target app before suites run
```

## Quick start

```bash
pip install -r requirements.txt
python3 -m playwright install chromium && python3 -m playwright install-deps chromium
python3 -m pytest                # runs everything; pytest.ini routes each suite
```

> [!NOTE]
> Shields.io badges and Mermaid diagrams render on GitHub; the in-app workspace preview may
> degrade gracefully (its sandbox blocks external images) — diagrams re-render fully on any
> Git host.
