# Fix Plan — Dashboard Numbers Don't Match CSV

## Status: Query Fixed ✅ — Needs to be Run in Redshift

The file `requirements/final_query_v3.md` has been updated with all fixes.
You just need to run it in Redshift, then regenerate the dashboard.

---

## What Was Wrong

### Bug 1 (Critical) — V3 query wrote to the wrong table

The fixed V3 query created `gromo_warehouse.temp_table1`.
The dashboard reads from `public.retention_dashboard_v3`.
**These are two different tables.** The dashboard was still reading stale V2 data.

V2 had a `UNION ALL` bug that duplicated every Sales Active GP into a fake "M0 Active" row. This caused:
- 599 phantom "M0 Active" GPs appearing in the dashboard
- Grand total 2,889 instead of ~2,141 (roughly 2x inflated)

**Fix applied:** Query now creates `public.retention_dashboard_v3` directly.

### Bug 2 (Secondary) — Payout double-counting inflating tiers

Even without the M0 bug, Redshift showed 2,290 vs CSV's 2,141 (149 extra GPs).

Cause: `lead_info` can have duplicate `_id` rows from NoSQL → Redshift export artifacts. When the same lead row appears twice, its payout is added twice to a GP's lifetime total. This pushes ~149 extra GPs past the ₹25,000 Platinum threshold, incorrectly landing them in Platinum+ instead of Gold.

**Fix applied:** Sales subquery now runs `SELECT DISTINCT _id, gpuid, dateofsale` before joining to payouts.

### Note on New GP

New GP IS a desired bucket. It was already in the V3 query logic. The issue was only that the query was writing to the wrong table, so New GP never appeared in the dashboard. After re-running, New GP rows will appear.

The manual CSV does NOT have a separate New GP row — Ankush's sheet folds New GPs into Re-activation. So after the fix, the dashboard's Re-activation count will be slightly **lower** than the CSV's Re-activation (by the count of New GPs). That is correct and expected — do not try to match Re-activation exactly.

### Note on Sales Active counts

Redshift may show slightly **more** Sales Active GPs than the CSV for a given month. This is expected: some sales get backend-confirmed a few days after month-end and show up in Redshift before the manual CSV is finalized. A gap of < 10% is normal. Only a 2x gap indicates a bug.

---

## What Was Fixed in the Query

File: `requirements/final_query_v3.md`

| Change | Before | After |
|---|---|---|
| Output table | `gromo_warehouse.temp_table1` | `public.retention_dashboard_v3` |
| Lead deduplication | None (raw join to `lead_info`) | `SELECT DISTINCT _id, gpuid, dateofsale` before join |
| GRANT target | `gromo_warehouse.temp_table1` | `public.retention_dashboard_v3` |
| New GP bucket | Already present ✅ | Already present ✅ |
| UNION ALL double-count | Already removed in V3 ✅ | Already removed in V3 ✅ |

**Schema permissions note:** We only have WRITE access to `public` schema in Redshift, not `gromo_warehouse`. The source tables (`gromo_warehouse.lead_info`, `gromo_warehouse.lead_payout_info`) are read-only and are fine as-is.

---

## Steps to Execute

### Step 1 — Run the fixed query in Redshift

Copy the full contents of `requirements/final_query_v3.md` and run it in Redshift (Metabase SQL editor, DBeaver, or any Redshift client).

This will:
- Drop the old `public.retention_dashboard_v3` table
- Rebuild it with correct logic (no M0 bug, no payout inflation, New GP included)
- Grant access to metabase

**Expected runtime:** 3–10 minutes depending on data volume.

### Step 2 — Verify the numbers before rebuilding the dashboard

Run this check query in Redshift:

```sql
SELECT
    current_level,
    previous_level,
    SUM(gp_count) AS gp_count
FROM public.retention_dashboard_v3
WHERE reporting_month = '2026-01-01'
  AND elite_tier IN ('Platinum', 'Elite')
GROUP BY 1, 2
ORDER BY 1, 2;
```

**Expected output (Jan 2026, Platinum+):**

| current_level | previous_level | gp_count |
|---|---|---|
| Inactive | M1 Active | ~59 |
| Inactive | M2 Active | ~37 |
| Inactive | M3 Active | ~51 |
| Inactive | New GP | some |
| Inactive | Re-activation | ~1,073 |
| Leads Active | M1 Active | ~468 |
| Leads Active | M2 Active | ~123 |
| Leads Active | M3 Active | ~76 |
| Leads Active | New GP | some |
| Leads Active | Re-activation | ~341 |
| Sales Active | M1 Active | ~379 (may be up to ~420, that's ok) |
| Sales Active | M2 Active | ~50 |
| Sales Active | M3 Active | ~19 |
| Sales Active | New GP | some |
| Sales Active | Re-activation | ~85 |
| **TOTAL** | | **~2,141** |

**Pass criteria:**
- ✅ No "M0 Active" row anywhere
- ✅ Grand total ~2,141 (within 5%)
- ✅ "New GP" rows present
- ✅ Sales Active M1 ~379 (small overage ok, 2x overage = still broken)

### Step 3 — Regenerate the dashboard HTML

```bash
cd /Users/khushal/Documents/Python/anshul_marketing_retention
python scripts/generate_dashboard.py
```

This pulls the corrected data from Redshift and writes `docs/index.html`.

### Step 4 — Spot-check in browser

Open `docs/index.html`. Set filters to:
- **Tier:** Platinum+Elite
- **Month:** 2026-01
- **Activity:** All Activity

KPI cards should read approximately:
- M1 Active: **526**
- M2 Active: **162**
- M3 Active: **129**
- Re-activation: **< 1,324** (lower by the New GP count, that's correct)
- Total GPs: **~2,141**

Switch to **Sales Active** → M1 should read approximately **379–420**, Total ~533–570.

---

## If Numbers Still Don't Match After Fix

If grand total is still significantly above 2,141 after running the fixed query:

**Check 1 — Reversal / negative payouts not being deducted:**
```sql
SELECT COUNT(*), SUM(amount)
FROM gromo_warehouse.lead_payout_info
WHERE amount < 0;
```
If there are significant negative amounts, the lifetime_payout is overstated. The fix would be to include negative payouts in `pre_summed_payouts` (they already are, since it's a SUM — verify the `lead_payout_info` table has these rows linked to the correct `leadid`).

**Check 2 — memberid filter mismatch:**
The query filters `(memberid IS NULL OR memberid = '')` to exclude agency sub-agents. Confirm with Ankush whether the CSV includes any agency GPs — if it does, remove that filter.

**Check 3 — Tier snapshot vs rolling:**
The query uses a *rolling* cumulative tier (tier grows over time, never goes down). The CSV might use a *point-in-time* snapshot tier. If so, some GPs who are now Elite in Jan might have been Gold in their active months, causing a count difference.

---

## File Reference

| File | Purpose | Status |
|---|---|---|
| `requirements/final_query_v3.md` | The SQL to run in Redshift | ✅ Fixed, ready to run |
| `scripts/generate_dashboard.py` | Reads `public.retention_dashboard_v3`, builds HTML | ✅ Already correct |
| `docs/index.html` | Dashboard output | Needs regeneration after query runs |
| `requirements/visual_summary.md` | Previous bug analysis with Redshift vs CSV numbers | Reference only |
| `requirements/final_file/RM's Gold+_JAN26 - Summary.csv` | Ground truth numbers | Reference only |
