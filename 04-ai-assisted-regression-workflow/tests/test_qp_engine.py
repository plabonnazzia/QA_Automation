"""QuotePilot hardened regression suite (post-AI-review).

Every expectation below is derived from docs/spec.md and cites it.
Properties of this suite that the AI draft lacked:

- integer cents only, no float equality anywhere
- boundaries parameterized at BOTH sides of every threshold (9/10, 49/50)
- rounding pinned with the exact half-up examples from spec §2.1
- the clock is injected -> deterministic forever (spec §3.5)
- error CONTRACT asserted via exception types from the spec's class family
- invariants (spec §4) checked across a sweep of inputs
"""
import datetime as dt

import pytest

from quote_engine import (apply_discount, bulk_line_discount_pct,
                          compute_total, validate_coupon)

# ============================ apply_discount (spec §2.1) ====================


@pytest.mark.parametrize(
    "subtotal_cents,tier,expected",
    [
        (5000, "none", 0),
        (1999, "bronze", 100),   # 99.95 -> half-up -> 100 (spec §2.1 example)
        (4495, "silver", 450),   # 449.5 -> half-up -> 450 (spec §2.1 example)
        (4450, "gold", 668),     # 667.5 -> half-up -> 668 (spec §2.1 example)
        (4450, "silver", 445),   # 445 exactly -> no rounding needed
        (9999, "gold", 1500),    # 1499.85 -> 1500
    ],
    ids=["none-0pct", "bronze-halfup", "silver-halfup", "gold-halfup",
         "silver-exact", "gold-roundup"],
)
def test_apply_discount_matches_spec_table(subtotal_cents, tier, expected):
    assert apply_discount(subtotal_cents, tier) == expected


def test_apply_discount_returns_integer_cents():
    assert isinstance(apply_discount(4495, "silver"), int)


def test_apply_discount_unknown_tier_raises_value_error():
    with pytest.raises(ValueError):
        apply_discount(1000, "platinum")


# ============================ bulk thresholds (spec §2.2) ===================


@pytest.mark.parametrize(
    "qty,expected",
    [(1, 0), (9, 0), (10, 5), (49, 5), (50, 10), (51, 10), (1000, 10)],
    ids=["qty1", "qty9-below", "qty10-inclusive", "qty49", "qty50-inclusive",
         "qty51", "qty1000"],
)
def test_bulk_thresholds_are_inclusive(qty, expected):
    assert bulk_line_discount_pct(qty) == expected


def test_bulk_qty_below_one_raises():
    with pytest.raises(ValueError):
        bulk_line_discount_pct(0)


# ============================ compute_total (spec §2.3) =====================


def test_compute_total_full_scenario():
    # 1× 4495c line, silver tier, 8.25% tax (825bp) — worked per spec §2.3:
    # subtotal 4495 (no bulk); discount 450 (silver half-up);
    # taxable 4045; tax half-up(4045*825/10000)=333.7125 -> 334; total 4379.
    lines = [{"price_cents": 4495, "qty": 1}]
    result = compute_total(lines, tax_bp=825, tier="silver")
    assert result == {"subtotal": 4495, "discount": 450,
                      "taxable": 4045, "tax": 334, "total": 4379}


def test_compute_total_bulk_line_rounding_per_line():
    # 10 × 999c = 9990c gross; 5% bulk -> 9490.5 -> half-up 9491 (spec §2.2).
    result = compute_total([{"price_cents": 999, "qty": 10}], tax_bp=0)
    assert result["subtotal"] == 9491
    assert result["total"] == 9491


def test_compute_total_bulk_50_units_ten_percent():
    # 50 × 500c = 25000c gross; 10% bulk -> 22500 exactly.
    result = compute_total([{"price_cents": 500, "qty": 50}], tax_bp=0)
    assert result["subtotal"] == 22500


def test_compute_total_empty_order_is_all_zero():
    assert compute_total([], tax_bp=825) == {
        "subtotal": 0, "discount": 0, "taxable": 0, "tax": 0, "total": 0}


def test_compute_total_negative_tax_rejected():
    with pytest.raises(ValueError):
        compute_total([{"price_cents": 100, "qty": 1}], tax_bp=-1)


@pytest.mark.parametrize(
    "lines,tax_bp,tier",
    [
        ([{"price_cents": 1299, "qty": 3}], 500, "bronze"),
        ([{"price_cents": 4495, "qty": 10}], 825, "gold"),
        ([{"price_cents": 250, "qty": 50}, {"price_cents": 1999, "qty": 1}], 700, "silver"),
    ],
    ids=["bronze-500bp", "gold-bulk-825bp", "mixed-cart-700bp"],
)
def test_compute_total_invariants(lines, tax_bp, tier):
    """spec §4: discount <= subtotal; total == taxable + tax; all ints >= 0."""
    r = compute_total(lines, tax_bp=tax_bp, tier=tier)
    assert 0 <= r["discount"] <= r["subtotal"]
    assert r["total"] == r["taxable"] + r["tax"]
    assert r["taxable"] == r["subtotal"] - r["discount"]
    assert all(isinstance(v, int) and v >= 0 for v in r.values())


# ============================ coupons (spec §3) =============================


def test_valid_coupon_returns_details():
    today = dt.date(2026, 12, 3)
    info = validate_coupon("SAVE25", today)
    assert info == {"code": "SAVE25", "expires": dt.date(2026, 12, 31), "pct": 25}


def test_coupon_valid_on_expiry_day_inclusive():
    info = validate_coupon("SAVE25", dt.date(2026, 12, 31))
    assert info["pct"] == 25


def test_coupon_expired_day_after_raises_coupon_expired():
    with pytest.raises(validate_coupon.__globals__["CouponExpired"]):
        validate_coupon("SAVE25", dt.date(2027, 1, 1))


def test_known_expired_coupon_raises_coupon_expired():
    with pytest.raises(validate_coupon.__globals__["CouponExpired"]):
        validate_coupon("OLD10", dt.date(2026, 12, 3))


def test_unknown_coupon_raises_coupon_not_found():
    from quote_engine import CouponNotFound, CouponError
    with pytest.raises(CouponNotFound):
        validate_coupon("NOPE99", dt.date(2026, 12, 3))
    with pytest.raises(CouponError):  # and it is part of the spec'd family
        validate_coupon("NOPE99", dt.date(2026, 12, 3))


@pytest.mark.parametrize("bad", ["save25", "SAVE25X", "S25", "SAVE-25", ""])
def test_invalid_format_raises_invalid_coupon_format(bad):
    from quote_engine import InvalidCouponFormat
    with pytest.raises(InvalidCouponFormat):
        validate_coupon(bad, dt.date(2026, 12, 3))
