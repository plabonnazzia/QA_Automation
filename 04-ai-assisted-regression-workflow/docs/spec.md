# QuotePilot Pricing Engine — Authoritative Spec (v1.0)

This document is the single source of truth. Test expectations must be
derivable from this file; when an AI draft (or a human) asserts something
not stated here, that expectation is a *test bug*, not a product bug.

## §1 Money & rounding

- §1.1 All monetary values are **integer cents** (`int`). Dollars never
  enter the engine.
- §1.2 The only rounding rule is **ROUND_HALF_UP to the nearest whole
  cent** (449.5 → 450; 667.5 → 668; 99.95 → 100).

## §2 Discounts & totals

### §2.1 Tier discount
| Tier   | Percent off subtotal |
|--------|----------------------|
| none   | 0%                   |
| bronze | 5%                   |
| silver | 10%                  |
| gold   | 15%                  |

`apply_discount(subtotal_cents, tier)` returns whole cents, half-up.
Unknown tiers raise `ValueError`.
Worked examples: silver on 4495c → 449.5c → **450c**; gold on 4450c →
667.5c → **668c**; bronze on 1999c → 99.95c → **100c**.

### §2.2 Bulk line discount (per line, before tier discount)
| Qty                | Discount |
|--------------------|----------|
| 1–9                | 0%       |
| 10–49 (inclusive)  | 5%       |
| 50+   (inclusive)  | 10%      |

Each discounted line is rounded half-up **per line**, then summed into the
subtotal. `qty < 1` raises `ValueError`.

### §2.3 Total
1. subtotal = Σ per-line net amounts (each bulk-discounted & rounded)
2. tier discount = apply_discount(subtotal, tier) — half-up
3. taxable = subtotal − discount
4. tax = half-up(taxable × tax_bp / 10 000)  (tax_bp 825 ≡ 8.25%)
5. total = taxable + tax

## §3 Coupons

- §3.1 Format: **2–8 uppercase letters followed by exactly 2 digits**
  (e.g. `SAVE25`). Anything else → `InvalidCouponFormat`.
- §3.2 Unknown code → `CouponNotFound`.
- §3.3 Expired: today **strictly after** the expiry date → `CouponExpired`.
  Valid ON the expiry date (inclusive).
- §3.4 All coupon errors subclass `CouponError` (which subclasses plain
  `Exception` — NOT KeyError/ValueError).
- §3.5 `validate_coupon(code, today)` takes the current date as a
  parameter; callers inject the clock.

Seeded catalog (for tests): `SAVE25` expires 2026-12-31 (25%),
`WELCOME10` expires 2027-06-30 (10%), `OLD10` expired 2025-01-31 (10%).

## §4 Invariants

- §4.1 `0 <= discount <= subtotal`
- §4.2 `total = taxable + tax`, `taxable = subtotal - discount`
- §4.3 Empty order → every field 0
