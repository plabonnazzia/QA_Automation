"""
QuotePilot pricing engine — the production code under test (project 04).

The authoritative contract is docs/spec.md. Every rule below cites its
spec section. Money is handled as integer CENTS everywhere; the only
rounding rule is ROUND_HALF_UP at the exact points the spec names.
"""
from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal, ROUND_HALF_UP

# --- spec §2.1: tier discounts (percent of subtotal) -----------------------
TIER_DISCOUNT_PCT = {"none": 0, "bronze": 5, "silver": 10, "gold": 15}

# --- spec §2.2: bulk line discounts; first matching threshold wins ---------
# Inclusive: qty >= threshold. 50+ units -> 10%, 10-49 units -> 5%.
BULK_DISCOUNT_TABLE = ((50, 10), (10, 5))

# --- spec §3: coupons, with hard expiry dates ------------------------------
COUPONS = {
    "SAVE25":    {"expires": dt.date(2026, 12, 31), "pct": 25},
    "WELCOME10": {"expires": dt.date(2027, 6, 30),  "pct": 10},
    "OLD10":     {"expires": dt.date(2025, 1, 31),  "pct": 10},
}
_COUPON_RE = re.compile(r"^[A-Z]{2,8}\d{2}$")


class CouponError(Exception):
    """Base class for all coupon failures (spec §3.4)."""


class CouponNotFound(CouponError):
    pass


class CouponExpired(CouponError):
    pass


class InvalidCouponFormat(CouponError):
    pass


def round_half_up(value: float) -> int:
    """spec §1.2 — the ONLY rounding rule: ROUND_HALF_UP to integer cents.
    Decimal(str(value)) avoids the binary-float surprise of 667.5 living
    as 667.49999999999994."""
    return int(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def bulk_line_discount_pct(qty: int) -> int:
    """spec §2.2 — thresholds are INCLUSIVE (qty=10 already gets 5%)."""
    if qty <= 0:
        raise ValueError("qty must be >= 1")
    for threshold, pct in BULK_DISCOUNT_TABLE:
        if qty >= threshold:
            return pct
    return 0


def apply_discount(subtotal_cents: int, tier: str) -> int:
    """spec §2.1 — discount in whole cents, rounded half-up.
    Example from spec: silver on 4495c -> 449.5c -> 450c."""
    if tier not in TIER_DISCOUNT_PCT:
        raise ValueError(f"unknown tier: {tier!r}")
    pct = TIER_DISCOUNT_PCT[tier]
    return round_half_up(subtotal_cents * pct / 100)


def compute_total(lines: list[dict], tax_bp: int, tier: str = "none") -> dict:
    """spec §2.3 — the full quote calculation.

    lines: [{"price_cents": int, "qty": int}]
    tax_bp: tax in basis points (825 == 8.25%), applied to the taxable
    amount AFTER discounts, rounded half-up once.

    Rounding points per spec: (a) each bulk-discounted line, (b) tier
    discount on the subtotal, (c) tax. Nothing is rounded elsewhere.
    """
    if tax_bp < 0:
        raise ValueError("tax_bp must be >= 0")
    subtotal = 0
    for line in lines:
        price, qty = line["price_cents"], line["qty"]
        pct = bulk_line_discount_pct(qty)
        net = round_half_up(price * qty * (100 - pct) / 100)
        subtotal += net
    discount = apply_discount(subtotal, tier)
    taxable = subtotal - discount
    tax = round_half_up(taxable * tax_bp / 10_000)
    return {"subtotal": subtotal, "discount": discount,
            "taxable": taxable, "tax": tax, "total": taxable + tax}


def validate_coupon(code: str, today: dt.date) -> dict:
    """spec §3 — validate a coupon as of a caller-supplied 'today'.
    (Injecting the clock keeps tests deterministic; see guide §AI-3.)
    Raises: InvalidCouponFormat / CouponNotFound / CouponExpired.
    A coupon is valid ON its expiry date (inclusive)."""
    if not _COUPON_RE.match(code):
        raise InvalidCouponFormat(
            "coupons are 2-8 uppercase letters + 2 digits, e.g. SAVE25")
    entry = COUPONS.get(code)
    if entry is None:
        raise CouponNotFound(f"unknown coupon {code!r}")
    if today > entry["expires"]:
        raise CouponExpired(f"coupon {code} expired on {entry['expires'].isoformat()}")
    return {"code": code, "expires": entry["expires"], "pct": entry["pct"]}
