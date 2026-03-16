# GroMo Retention Dashboard — Project Plan

## What We Are Building

A retention tracking dashboard for GroMo's Platinum+ GPs (Gold Partners with lifetime payout > ₹25,000).

Every month, we want to see: **how many GPs are in each retention bucket, and how are they performing?**

---

## The Retention Buckets (Definitions)

For any given month (e.g. January 2026), every GP is placed into exactly ONE bucket based on when they last earned a payout:

| Bucket | Meaning |
|---|---|
| **New GP** | First sale of their lifetime happened this month |
| **M1 Active** | Earned payout last month (Dec 2025 for Jan view) |
| **M2 Active** | Earned 2 months ago (Nov 2025), skipped last month |
| **M3 Active** | Earned 3 months ago (Oct 2025), skipped last 2 months |
| **Re-activation** | No earning for 4+ months, but earned sometime before |

This is the `previous_level` — what type of GP are they **entering** this month?

Then separately, what did they **do this month** (`current_level`):
- **Sales Active** — made a sale this month
- **Leads Active** — generated leads but no sale
- **Inactive** — did nothing this month

**Note on New GP:** New GP is intentionally tracked separately from Re-activation. A first-time seller entering the platform this month should never be mixed into Re-activation. The V3 query detects them via `reporting_month = first_month AND m0_sales > 0`.

**Note on Sales counts:** Sales Active numbers in Redshift may run slightly higher than the CSV at any given snapshot. This is expected — some sales get backend-confirmed a few days after the month closes and appear in Redshift before they're finalised in the manual CSV. A small gap (< 10%) is normal and acceptable. A 2x gap is a bug.

---

## The Tiers

Based on **cumulative lifetime payout** earned up to that month:

| Tier | Lifetime Payout |
|---|---|
| Silver | < ₹5,000 |
| Gold | ₹5,000 – ₹24,999 |
| Platinum | ₹25,000 – ₹99,999 |
| Elite | > ₹1,00,000 |

**Platinum+** = Platinum + Elite combined. The CSV and RM calls focus on Platinum+.

---

## The Ground Truth — CSV File

**File:** `requirements/final_file/RM's Gold+_JAN26 - Summary.csv`

This is the manual Excel data Ankush maintains for January 2026. It is the reference we are matching against.

**January 2026, Platinum+ (2,141 total GPs):**

| Previous Level | Total GPs | Sales Active | Lead Active |
|---|---:|---:|---:|
| New GP | — | — | — |
| M1 Active | 526 | 379 | 468 |
| M2 Active | 162 | 50 | 123 |
| M3 Active | 129 | 19 | 76 |
| Re-activation | 1,324 | 85 | 341 |
| **Grand Total** | **2,141** | **533** | **1,008** |

New GP is not separately broken out in the CSV — those GPs are folded into Re-activation in the manual sheet. In Redshift they will be shown separately, so the dashboard's Re-activation count will be slightly lower than the CSV's (the difference = New GPs).

---

## The Dashboard

**File:** `docs/index.html`

Built with Chart.js + vanilla JS. Auto-refreshed daily via GitHub Actions.

**How it works:**
1. `scripts/generate_dashboard.py` connects to Redshift
2. Queries `public.retention_dashboard_v3` table
3. Embeds the data as JSON into `docs/index.html`
4. The HTML renders KPI cards, charts, and tables

**KPI cards shown:**
- Total GPs (selected tier)
- M1 Active count
- M2 Active count
- M3 Active count
- Re-activation count

These counts depend on the **Activity filter** selected:
- "All Activity" → matches CSV's "Total GPs" column (526 / 162 / 129)
- "Sales Active" → matches CSV's "Sales Active" column (~379 / 50 / 19, may run slightly higher)
- "Lead Active" → matches CSV's "Lead Active" column (468 / 123 / 76)

---

## The SQL Query

**Final version:** `requirements/final_query_v3.md`

The query runs in Redshift and does 8 steps:
1. Pre-sum payouts per lead (prevent join inflation)
2. Build monthly activity per GP (leads + sales, with deduplication on `_id`)
3. Create a date spine of all months
4. Find each GP's first-ever month (used to detect New GPs)
5. Create GP × month matrix from first appearance onwards
6. Attach rolling M-1, M-2, M-3 earnings via LAG window functions
7. Classify each GP: tier + previous_level + current_level
8. Aggregate: one row per `month × tier × previous_level × current_level`

**Schema permissions:** We only have write access to the `public` schema in Redshift. Source tables are read from `gromo_warehouse.*`. The output table is `public.retention_dashboard_v3`.

---

## Data Flow

```
Redshift source tables (read-only access)
  └── gromo_warehouse.lead_info       (lead creation + sale events)
  └── gromo_warehouse.lead_payout_info (payout amounts per lead)
        |
        v
  Final Query V3  (requirements/final_query_v3.md)
        |
        v
  public.retention_dashboard_v3       (pre-built summary table, public schema)
        |
        v
  scripts/generate_dashboard.py       (queries table, builds HTML)
        |
        v
  docs/index.html                     (dashboard shown to users)
```

---

## Current Status

The query has been fixed (see `requirements/final_query_v3.md`). The query must be re-run in Redshift to populate `public.retention_dashboard_v3` with correct data, then `generate_dashboard.py` must be run to rebuild the HTML. See `fixplan.md` for the exact steps.
