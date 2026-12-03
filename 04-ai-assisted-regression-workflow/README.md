# 04 — AI-Assisted Regression Workflow: QuotePilot

![Python](https://img.shields.io/badge/Python-3.13-blue?logo=python&logoColor=white)
![AI draft](https://img.shields.io/badge/AI_draft-2/11_correct-red)
![Hardened](https://img.shields.io/badge/hardened_suite-34/34_passed-success)
![Flaw classes](https://img.shields.io/badge/flaw_classes_documented-6-informational)
![Regression selector](https://img.shields.io/badge/risk--based_selector-working-blueviolet)

> [!IMPORTANT]
> An LLM was asked to "write a pytest suite" for a pricing engine **without the spec** —
> deliberately. It produced 11 tests: **2 correct, 9 wrong** (truncation vs half-up, wrong
> boundaries, a hallucinated 15% tier, invented case-insensitivity, `KeyError` instead of the
> documented `CouponError` family, a `date.today()` time bomb). Every failure was classified
> into 6 flaw classes, then the suite was rebuilt spec-cited → **34/34 passing**. This repo
> section is the complete review→harden→verify workflow, with real runs for every step.

## Workflow

```mermaid
flowchart LR
    S["docs/spec.md<br/>(authoritative)"] -->|attached| HD["Hardened suite<br/>tests/test_qp_engine.py<br/>34 passed"]
    AI["LLM draft<br/>(no spec attached)"] --> RUN1["run: 9 failed / 2 passed<br/>reports/report-ai-draft.*"]
    RUN1 --> CLS["classify each failure<br/>docs/ai-review-notes.md<br/>6 flaw classes F1..F6"]
    CLS -->|checklist| HD
    ENG["quote_engine.py<br/>(code under test)"] --> HD
    HD --> MUT["mutation check:<br/>suite goes red on a<br/>truncating engine ✅"]
    DIFF["git diff --name-only"] --> SEL["regression_selector.py<br/>risk → suites + JSON report"]
    SEL --> CI["suggested pytest command<br/>for CI"]
```

## Result table (real runs, 2026-12-03)

| Artifact | Tests | Outcome | Report |
|---|---|---|---|
| AI draft, unreviewed (`ai_drafts/test_ai_draft_v1.py`) | 11 | ❌ **9 failed, 2 passed** — every failure a documented flaw class | [`reports/report-ai-draft.html`](reports/report-ai-draft.html) |
| Hardened suite (`tests/test_qp_engine.py`) | 34 | ✅ **34 passed** — spec-cited, boundaries both-sides, invariants, injected clock | [`reports/report.html`](reports/report.html) |
| Regression selector demo | — | `quote_engine.py`+`spec.md` → high risk → full suite; `docs/*` → no tests; unknown → conservative default | [`reports/selection_report.json`](reports/selection_report.json) |

## The six flaw classes the draft exposed (full analysis: `docs/ai-review-notes.md`)

| Class | Draft's claim (real failure output) | Spec's truth | Fix in hardened suite |
|---|---|---|---|
| F1 units | `assert 100 == 99.95` (dollars/float confusion) | integer cents; 99.95→**100** half-up | `isinstance(x, int)` + spec vectors |
| F2 rounding | `assert 668 == 667` (truncation assumed) | ROUND_HALF_UP: 667.5→**668** | spec §2.1 worked examples as test data |
| F3 boundaries | `assert 5 == 0` (qty=10 assumed below threshold) | thresholds **inclusive** | parametrized 1,9,10,49,50,51,1000 |
| F4 invention | `assert 10 == 15` (hallucinated 15% tier) | only 0/5/10% exist | delete; cite spec §2.2 |
| F5 time | `CouponExpired` raised on draft's "still valid" coupon | OLD10 expired 2025-01-31 | inject `today`; pin 2026-12-31 & 2027-01-01 |
| F6 error-type | draft expected `KeyError`/`ValueError` | spec'd `CouponError` family | import & assert real exception classes |

## Sample: invariant tests (properties that scale better than examples)

```python
@pytest.mark.parametrize("lines,tax_bp,tier", [...], ids=["bronze-500bp", ...])
def test_compute_total_invariants(lines, tax_bp, tier):
    r = compute_total(lines, tax_bp=tax_bp, tier=tier)     # spec §4 identities
    assert 0 <= r["discount"] <= r["subtotal"]
    assert r["total"] == r["taxable"] + r["tax"]
    assert r["taxable"] == r["subtotal"] - r["discount"]
    assert all(isinstance(v, int) and v >= 0 for v in r.values())
```

## Sample: risk-based regression selection (actual output)

```
changed file                           risk     matched        why
--------------------------------------------------------------------------------------------------------------
quote_engine.py                        high     quote_engine.py Core pricing logic changed -> run the FULL ...
docs/spec.md                           high     docs/spec.md   The spec IS the contract ...
docs/prompt-library.md                 none     docs/*         Prose-only docs have no runtime impact ...
samples/sample_changed_files.txt       medium   default        Unrecognized file: be conservative ...
--------------------------------------------------------------------------------------------------------------
max risk        : high
selected suites : tests/test_qp_engine.py
suggested cmd   : python3 -m pytest tests/test_qp_engine.py -v
```

## Directory tree

```
04-ai-assisted-regression-workflow/
├── README.md
├── quote_engine.py            ← production code under test (cents, Decimal half-up)
├── docs/
│   ├── spec.md                ← authoritative spec — the referee for every assertion
│   ├── ai-review-notes.md     ← failure-by-failure classification (F1..F6)
│   ├── prompt-library.md      ← 6 prompts + anti-patterns, with design rationale
│   ├── hardening-checklist.md ← PR checklist before AI tests merge
│   └── technical-learning-guide.md
├── ai_drafts/test_ai_draft_v1.py   ← UNREVIEWED LLM draft, kept as evidence
├── tests/test_qp_engine.py    ← hardened spec-cited suite (34 tests)
├── regression_selector.py     ← changed-files → risk → suites (+ JSON report)
├── test_map.json              ← reviewable mapping with explicit "why" per rule
├── samples/sample_changed_files.txt
└── reports/                   ← ai-draft run, hardened run, selection report
```

## Setup & run

```bash
pip install -r ../requirements.txt

python3 -m pytest ai_drafts/test_ai_draft_v1.py -v    # watch 9 fail (the lesson)
python3 -m pytest tests -v                            # hardened: 34 passed
python3 regression_selector.py --changed samples/sample_changed_files.txt
```

**Learning guide:** [`docs/technical-learning-guide.md`](docs/technical-learning-guide.md)
· **AI review:** [`docs/ai-review-notes.md`](docs/ai-review-notes.md)
