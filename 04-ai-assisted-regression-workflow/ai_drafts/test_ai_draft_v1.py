"""AI-GENERATED TEST DRAFT (v1) — UNREVIEWED, DO NOT MERGE.

This file is exactly the kind of suite an LLM produces when asked
"write pytest tests for quote_engine.py" with the spec NOT attached.
It is committed deliberately: run it, read the real failures, and follow
docs/ai-review-notes.md where every failure is classified and repaired.

Observe the flaw classes in the wild:
  F1 units confusion (dollars vs cents, float vs int)
  F2 rounding assumption drift (truncation instead of half-up)
  F3 boundary semantics (exclusive vs inclusive thresholds)
  F4 invented behavior (a 15% bulk tier that the spec never defined)
  F5 time coupling (date.today() instead of injected clock)
  F6 error-type coupling (expects KeyError/ValueError, not CouponError)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # path hack: smell

from datetime import date

import pytest

from quote_engine import apply_discount, bulk_line_discount_pct, compute_total, validate_coupon


# ---- F1: units confusion ---------------------------------------------------

def test_bronze_discount_rate():
    # AI computed 5% of $19.99 in dollars and asserted a float.
    assert apply_discount(1999, "bronze") == 99.95


# ---- F2: rounding assumption drift ------------------------------------------

def test_gold_discount_truncates():
    # AI assumed C-style truncation: 4450 * 0.15 = 667.5 -> "667".
    assert apply_discount(4450, "gold") == 667


# ---- F3: boundary semantics ---------------------------------------------------

def test_bulk_discount_starts_after_10_units():
    # AI assumed the threshold is exclusive ("from the 11th unit").
    assert bulk_line_discount_pct(10) == 0


# ---- F4: invented behavior ----------------------------------------------------

def test_bulk_50_units_gets_15_percent():
    # No such rule exists in the spec — the AI hallucinated a tier table.
    assert bulk_line_discount_pct(50) == 15


# ---- F2 again, now inside the total ------------------------------------------

def test_compute_total_rounds_tax_down():
    lines = [{"price_cents": 1999, "qty": 2}]  # 3998c, no bulk, no tier
    assert compute_total(lines, tax_bp=700)["total"] == 4277  # truncates 279.86


# ---- F5: time coupling --------------------------------------------------------

def test_expired_coupon_still_accepted():
    # AI ignored expiry entirely and used the real clock (nondeterministic
    # tomorrow). OLD10 expired 2025-01-31, so this raises CouponExpired.
    assert validate_coupon("OLD10", date.today()).pct == 10


def test_coupon_format_is_case_insensitive():
    # The spec says uppercase-only; the AI guessed otherwise.
    assert validate_coupon("save25", date(2026, 12, 3)).code == "SAVE25"


# ---- F6: error-type coupling ---------------------------------------------------

def test_unknown_coupon_is_key_error():
    with pytest.raises(KeyError):  # implementation raises CouponNotFound
        validate_coupon("NOPE99", date(2026, 12, 3))


def test_bad_format_coupon_is_value_error():
    with pytest.raises(ValueError):  # InvalidCouponFormat is not a ValueError
        validate_coupon("save25", date(2026, 12, 3))


# ---- The two the AI happened to get right -------------------------------------

def test_none_tier_no_discount():
    assert apply_discount(5000, "none") == 0


def test_bulk_below_threshold_no_discount():
    assert bulk_line_discount_pct(9) == 0
