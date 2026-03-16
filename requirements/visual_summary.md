# Retention Dashboard — What the Data Actually Shows

---

## 0. The Tier System (main filter on the dashboard)

Every GP's tier = **total lifetime payout earned up to that month** (never goes backwards).

| Tier | Lifetime Payout | Jan 2026 count (Redshift) |
|---|---|---|
| **Silver** | < ₹5,000 | 1,276,002 GPs |
| **Gold** | ₹5,000 – ₹24,999 | 20,612 GPs |
| **Platinum** | ₹25,000 – ₹99,999 | 2,482 GPs |
| **Elite** | > ₹1,00,000 | 407 GPs |

**Platinum+** = Platinum + Elite combined = **2,889 GPs in Redshift** (your CSV says 2,141 — discrepancy explained below).

The SQL produces one row per: `reporting_month × elite_tier × previous_level × current_level`.
In QuickSight you filter by `elite_tier` to see each segment.

---

## 1. What the Data Means — M1, M2, M3, Reactivation

For any given month (e.g. January 2026), every GP is placed in one bucket based on **when they last earned a payout**:

| `previous_level` | Meaning |
|---|---|
| **M1 Active** | Earned payout in the **previous month** (December 2025) |
| **M2 Active** | Earned in the month **before that** (November 2025), NOT in December |
| **M3 Active** | Earned in **October 2025**, skipped Nov + Dec |
| **Re-activation** | No earning for 4+ months, but earned before |
| **New GP** | First sale ever ← **currently MISSING, counted as Re-activation** |

`current_level` = what they did **this month** (Sales Active / Leads Active / Inactive).

---

## 2. Real Numbers from Redshift vs Your CSV — Side by Side

> Queried live from `gromo_warehouse.temp_table1` on 11 March 2026.

### Jan 2026 · Platinum + Elite · Sales Active

| `previous_level` | **Redshift (current)** | **CSV (ground truth)** | Match? |
|---|---:|---:|---|
| M0 Active | **599** | — | ❌ Shouldn't exist |
| M1 Active | **436** | 379 | ❌ Off by 57 |
| M2 Active | **50** | 50 | ✅ |
| M3 Active | **21** | 19 | ⚠️ Close |
| Re-activation | **92** | 85 | ⚠️ Close |
| **TOTAL** | **1,198** | **533** | ❌ 2x inflated |

### Jan 2026 · Platinum + Elite · Lead Active

| `previous_level` | **Redshift (current)** | **CSV (ground truth)** | Match? |
|---|---:|---:|---|
| M1 Active | **90** | 468 | ❌ Way off |
| M2 Active | **71** | 123 | ❌ Off |
| M3 Active | **55** | 76 | ❌ Off |
| Re-activation | **255** | 341 | ❌ Off |
| **TOTAL** | **471** | **1,008** | ❌ ~half |

### Jan 2026 · Platinum + Elite · Grand Total

| | **Redshift (current)** | **CSV (ground truth)** |
|---|---:|---:|
| Grand Total GPs | **2,889** | **2,141** |

---

## 3. What Is Wrong — The Two Bugs

### Bug 1 — M0 Active row is a duplicate (double count on Sales Active)

The current SQL runs M1/M2/M3/Reactivation logic, then does a `UNION ALL` to add a separate `M0 Active` row for every "Sales Active" GP. So every Sales Active GP appears **twice** in the table:

```
Platinum + Elite, Sales Active:
  M1 Active      436   ← real row
  M2 Active       50   ← real row
  M3 Active       21   ← real row
  Re-activation   92   ← real row
  ──────────────────
  Subtotal        599
  
  M0 Active      599   ← DUPLICATE of all rows above ← BUG ❌
  ──────────────────
  Reported total 1,198  (should be 599 or lower)
```

This explains: Redshift total = **1,198**, CSV = **533** (roughly 2x).

### Bug 2 — Lead Active & Inactive counts are undercounted

Redshift Lead Active = **471** but CSV = **1,008**. This suggests the `previous_level` logic is assigning some Lead Active GPs to wrong buckets, or the tier thresholds are off, causing fewer GPs to fall into Platinum+.

The Redshift Platinum+ total is **2,889 vs 2,141 in CSV** — the tier boundaries or the payout aggregation may be double-counting payout amounts, inflating the lifetime payout and pushing GPs into higher tiers than they should be.

### Bug 3 — New GP is missing

No `New GP` category exists. First-time sellers are falling into `Re-activation`.

---

## 4. Full Breakdown — What Redshift Actually Has (Jan 2026, Platinum+)

| `current_level` | `previous_level` | Redshift GP count |
|---|---|---:|
| Inactive | M1 Active | 59 |
| Inactive | M2 Active | 37 |
| Inactive | M3 Active | 51 |
| Inactive | Re-activation | 1,073 |
| Leads Active | M1 Active | 90 |
| Leads Active | M2 Active | 71 |
| Leads Active | M3 Active | 55 |
| Leads Active | Re-activation | 255 |
| Sales Active | **M0 Active ← BUG** | **599** |
| Sales Active | M1 Active | 436 |
| Sales Active | M2 Active | 50 |
| Sales Active | M3 Active | 21 |
| Sales Active | Re-activation | 92 |
| **GRAND TOTAL** | | **2,889** |

---

## 5. What V3 Must Fix — And What Numbers to Verify

### Fixes needed:
1. ❌ Remove `UNION ALL` → removes M0 Active duplicate → Sales Active total drops from 1,198 → correct
2. ❌ Add `New GP` bucket → first-time sellers move out of Re-activation
3. ❓ Investigate why Lead Active = 471 vs 1,008 in CSV (payout threshold bug possible)
4. ❓ Investigate why Platinum+ = 2,889 vs 2,141 — lifetime payout aggregation may be wrong

### After V3 is deployed, run:
```sql
SELECT current_level, previous_level, SUM(gp_count) AS gp_count
FROM gromo_warehouse.temp_table1
WHERE reporting_month = '2026-01-01'
  AND elite_tier IN ('Platinum', 'Elite')
GROUP BY 1, 2 ORDER BY 1, 2;
-- Grand total MUST be ~2,141
-- M0 Active MUST NOT appear
-- Sales Active MUST sum to ~533
-- Lead Active MUST sum to ~1,008
```
