# QuickSight Dashboard — Setup Walkthrough

> Use this after running `final_query_v3.md` in Redshift to rebuild `temp_table1`.

---

## The Output Table Structure

`gromo_warehouse.temp_table1` produces one row per combination of:

| Column | Values | Description |
|---|---|---|
| `reporting_month` | 2025-01-01, 2025-02-01, … | First day of each month |
| `elite_tier` | Silver, Gold, Platinum, Elite | GP's lifetime earning tier |
| `previous_level` | New GP, M1 Active, M2 Active, M3 Active, Re-activation | History-based bucket |
| `current_level` | Sales Active, Leads Active, Inactive | What GP did this month |
| `gp_count` | number | Distinct GPs in this cell |
| `total_payout` | number | Total payout earned this month by these GPs |

---

## Step 1 — Run V3 Query in Redshift

1. Open Redshift query editor
2. Copy the entire contents of `final_query_v3.md`
3. Run it — takes 3–5 minutes
4. Verify with:
```sql
SELECT reporting_month, elite_tier, previous_level, current_level, gp_count
FROM gromo_warehouse.temp_table1
WHERE reporting_month = '2026-01-01'
  AND elite_tier IN ('Platinum','Elite')
ORDER BY current_level, previous_level;
-- Check: M0 Active should NOT appear
-- Check: total gp_count for Platinum+Elite ≈ 2,141
```

---

## Step 2 — Connect QuickSight to the Table

1. **QuickSight → Datasets → New dataset → Redshift**
2. Connection: use stored Redshift credentials
3. Schema: `gromo_warehouse` → Table: `temp_table1`
4. Click **Edit/Preview data** before saving
5. Confirm all 6 columns are visible
6. Set `reporting_month` data type → **Date**
7. Click **Save & Publish**

---

## Step 3 — Calculated Fields to Add

Go to **Dataset → Edit → Add calculated field** for each:

### Field 1: `retention_pct`
```
gp_count / sumOver(gp_count, [{reporting_month}, {elite_tier}], PRE_FILTER)
```
*Meaning: % of total GPs in that tier+month this row represents.*

### Field 2: `tier_label`
```
ifelse(
  elite_tier = "Elite",    "Elite (>₹1L)",
  elite_tier = "Platinum", "Platinum (₹25K–₹1L)",
  elite_tier = "Gold",     "Gold (₹5K–₹25K)",
                           "Silver (<₹5K)"
)
```

### Field 3: `is_sales_active` (for quick filter)
```
ifelse(current_level = "Sales Active", 1, 0)
```

---

## Step 4 — Dashboard Filters (at the top)

Add these as **controls** visible on the dashboard:

| Filter | Field | Type |
|---|---|---|
| Month | `reporting_month` | Date range or relative |
| Tier | `elite_tier` | Multi-select (Silver, Gold, Platinum, Elite) |
| Current Activity | `current_level` | Multi-select |

**Default filter to set:** `elite_tier IN (Platinum, Elite)` — this matches your CSV/RM calling list.

---

## Step 5 — Visuals to Build

### Visual 1 — Retention Trend Line (main visual)
- Type: **Line chart**
- X-axis: `reporting_month`
- Value: `gp_count` (sum)
- Color: `previous_level`
- Filter: `current_level = Sales Active`, select your tier
- What it shows: How many GPs in each bucket sold each month

### Visual 2 — Monthly Retention % Bar
- Type: **Stacked 100% bar chart**
- X-axis: `reporting_month`
- Value: `gp_count` (sum)
- Group/Color: `previous_level`
- Filter: `current_level = Sales Active`, select tier
- What it shows: % of Sales Active GPs that were M1/M2/M3/Reactivation/New each month

### Visual 3 — Tier × Retention Table (the main grid)
- Type: **Pivot table**
- Rows: `previous_level`
- Columns: `current_level`
- Value: `gp_count` (sum), `total_payout` (sum), `retention_pct`
- Filter: `reporting_month = latest month`, `elite_tier = Platinum`
- What it shows: The 2-D grid (rows = history, columns = this month's activity)

### Visual 4 — Average Payout by Retention Bucket
- Type: **Horizontal bar chart**
- Y-axis: `previous_level`
- Value: `total_payout / gp_count` (calculated field or using average)
- Color: `current_level`
- Filter: Select tier and month
- What it shows: M1 GPs earn more than M2 → confirms value of retention

### Visual 5 — KPI Cards (top of dashboard)
Create 4 KPI cards, each filtered to `current_level = Sales Active` + selected tier + latest month:

| Card | Value |
|---|---|
| Total Sales Active GPs | `SUM(gp_count)` |
| M1 Retention % | `SUM(gp_count) WHERE previous_level=M1` / Total |
| New GPs this month | `SUM(gp_count) WHERE previous_level=New GP` |
| Re-activation count | `SUM(gp_count) WHERE previous_level=Re-activation` |

---

## Step 6 — Ordering `previous_level` Correctly

QuickSight will sort alphabetically by default. Fix this with a sort field:

Add calculated field `previous_level_order`:
```
ifelse(
  previous_level = "New GP",       1,
  previous_level = "M1 Active",    2,
  previous_level = "M2 Active",    3,
  previous_level = "M3 Active",    4,
  previous_level = "Re-activation",5,
  6
)
```
Sort all visuals by this field ascending.

---

## Step 7 — Verification Before Publishing

Before sharing the dashboard, check:

| Check | How | Expected |
|---|---|---|
| No M0 Active in any visual | Look at `previous_level` filter values | Must not appear |
| Sales Active total (Platinum+, Jan-26) | Filter to Platinum+Elite, Jan-26, Sales Active | ~533–600 |
| Lead Active total (Platinum+, Jan-26) | Filter to Platinum+Elite, Jan-26, Lead Active | ~470–1008 |
| M2 Active Sales count | Same filter, M2 row | ~50–51 ✅ |
| M3 Active Sales count | Same filter, M3 row | ~19–21 ✅ |
| Totals add up (no double-count) | Sum all `previous_level` for one tier+month | = Total unique GPs |
