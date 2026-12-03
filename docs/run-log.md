# Execution Run Log — real runs on 2026-12-03

Every number below comes from an actual pytest execution in this workspace
(tools: Python 3.13.18, pytest 9.0.3, Playwright 1.65.3 / Chromium headless-shell 159.0.8154.6,
Flask 3.1.3, FastAPI 0.165.0, uvicorn 0.40.0). HTML + JSON reports live in each
project's `reports/` directory.

## Summary

| # | Project | Suite | Result | Wall time | Reports |
|---|---|---|---|---|---|
| 01 | E2E QA case study | 14 tests | **9 passed, 5 xfailed** (5 seeded bugs reproduced) | 26.67 s | `01-…/reports/report.html`, `report.json` |
| 02 | POM automation | 18 tests | **18 passed** | 6.56 s | `02-…/reports/report.html`, `report.json` |
| 03 | API + DB validation (before fix) | 27 tests | **1 failed, 26 passed** (BUG-API-01 caught) | ~0.3 s | `03-…/reports/report-before.html`, `report-before.json` |
| 03 | API + DB validation (after 1-line fix) | 27 tests | **27 passed** | ~0.3 s | `03-…/reports/report.html`, `report.json` |
| 04 | AI draft (unreviewed) | 11 tests | **9 failed, 2 passed** (expected — the lesson) | 0.06 s | `04-…/reports/report-ai-draft.html`, `report-ai-draft.json` |
| 04 | Hardened suite | 34 tests | **34 passed** | 0.05 s | `04-…/reports/report.html`, `report.json` |
| — | Monorepo single `pytest` run | 93 items | **88 passed, 5 xfailed** | 32.96 s |

## Defect evidence (project 01, live captures 2026-12-03)

| Bug | Live observation | Evidence |
|---|---|---|
| BUG-01 | qty −2 → line total/subtotal/total **−$59.98** | `reports/evidence/bug-01-negative-quantity.png` |
| BUG-02 | promo total **$40.46** (spec $40.45) — 1¢ overcharge | `reports/evidence/bug-02-promo-rounding.png` |
| BUG-03 | empty-cart checkout → order confirmed, **$0.00** | `reports/evidence/bug-03-empty-checkout.png` |
| BUG-04 | search `can't` → **HTTP 500** (`sqlite3.OperationalError: near "t": syntax error`); tautology payload returned all 8 rows | `reports/evidence/bug-04-search-500.png` |
| BUG-05 | fresh user after logout/login inherits cart (**1 item**) | `reports/evidence/bug-05-cart-leak.png` |

curl transcript against the live server (port 8001): benign query HTTP 200 · quote payload
HTTP 500 · injection payload → 8 catalog rows.

## BUG-API-01 before/after (project 03)

- Before-fix failure signature (from `report-before.json`):
  `assert 'Persist me please' == 'Persisted via PATCH'` — the API's own response body showed
  the new title while an independent DB connection still saw the old one.
- Fix: one line — `conn.commit()` in `taskflow/main.py::patch_task`.
- After: all 27 tests green; the DB suite (persistence, audit log, cascade,
  `foreign_key_check`, CHECK-constraint probe) is fully green.

## Bugs the bring-up itself caught (meta-findings)

1. **Flask `session.modified`** — in-place cart edits were silently dropped; found by
   `test_update_quantity_recalculates` ($89.97 vs $29.99) before any seeded bug. Fixed in
   `bookhaven/server.py`.
2. **Seed FK violation** — task rows referenced non-existent projects; caught at boot once
   `PRAGMA foreign_keys = ON` was honored. Fixed in `taskflow/db.py`.
3. **pytest module-name collision** — `from conftest import …` crossed projects; fixed with
   uniquely-named helper modules (`bh_steps.py`, `tf_dbtools.py`).
4. **Shared browser context** in the evidence script contaminated later screenshots; fixed
   with per-journey contexts.
5. **Playwright asyncio-loop collision across suites** — running the whole monorepo with one
   `pytest` process made all 18 of project 02's tests error with *"It looks like you are
   using Playwright Sync API inside the asyncio loop"*. Root cause: the sync API drives an
   asyncio loop in the main thread for the lifetime of its context manager; project 01's
   session-scoped `sync_playwright()` stays suspended at `yield` until session end, so the
   second session fixture (project 02's) entered while that loop was still running. Fix: a
   single root-level `conftest.py` owns the one session-scoped `browser` fixture; both UI
   projects inherit it by name. Full run after the fix: **88 passed, 5 xfailed, 32.96 s**.

## Environment note

Playwright's Chromium required OS libraries (`libnspr4` etc.): `python3 -m playwright
install chromium && python3 -m playwright install-deps chromium`. Versions are pinned in
`requirements.txt`; see `docs/setup-and-run.md` for the full command list.
