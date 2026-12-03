# Setup & Run — QA Portfolio Monorepo

## Prerequisites

- Python 3.11+ (developed and executed on 3.13.18)
- ~300 MB disk for Playwright's Chromium

## Install

```bash
pip install -r requirements.txt
python3 -m playwright install chromium
python3 -m playwright install-deps chromium   # OS libs (libnspr4 etc.); Linux only
```

## Run each project (from the repo root)

```bash
# 01 — E2E QA case study (auto-boots its own BookHaven server; no manual server needed)
python3 -m pytest 01-e2e-qa-case-study/tests -v \
  --html=01-e2e-qa-case-study/reports/report.html --self-contained-html \
  --json-report --json-report-file=01-e2e-qa-case-study/reports/report.json

# Standalone app for manual exploration:
python3 -m bookhaven.server --port 8001          # from 01-e2e-qa-case-study/

# 02 — POM suite (auto-boots NimbusBank)
python3 -m pytest 02-web-portal-automation-pom/tests -v \
  --html=02-web-portal-automation-pom/reports/report.html --self-contained-html

python3 -m nimbusbank.server --port 8002         # from 02-web-portal-automation-pom/

# 03 — API + DB suite (auto-boots TaskFlow on a free port)
python3 -m pytest 03-api-db-validation/tests -v \
  --html=03-api-db-validation/reports/report.html --self-contained-html

python3 -m uvicorn taskflow.main:app --port 8003  # from 03-api-db-validation/

# 04 — hardened suite + AI draft + regression selector
python3 -m pytest 04-ai-assisted-regression-workflow/tests -v
python3 -m pytest 04-ai-assisted-regression-workflow/ai_drafts/test_ai_draft_v1.py -v
cd 04-ai-assisted-regression-workflow && python3 regression_selector.py \
  --changed samples/sample_changed_files.txt

# Everything at once (root pytest.ini covers all four projects)
python3 -m pytest
```

## Interactive demo of the seeded defects (project 01)

```bash
cd 01-e2e-qa-case-study
python3 scripts/capture_evidence.py    # regenerates reports/evidence/*.png
```

## Demo credentials

- BookHaven: register any user (unique email) — no seeded login needed.
- NimbusBank: `alice/alice-pass-123`, `bob/bob-pass-456`, `carol/carol-pass-789`
  (carol is the lockout-test user).
- TaskFlow: `POST /auth/token {"email":"pm@taskflow.dev","api_key":"tf-key-pm-001"}`;
  interactive docs at `/docs` when the server is running.

## Notes

- Each app writes its SQLite DB to a fresh temp file per process, so every run starts from
  the same seed — no cleanup needed.
- The suites boot their own servers on ephemeral ports; never run a suite against a manually
  started server (port/state collisions).
- Reports are self-contained HTML (`--self-contained-html`) so they can be shared as single
  files.
