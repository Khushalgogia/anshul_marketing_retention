# Dashboard Changes Plan — CSV Downloads + Smart Percentages

## Change 1 — CSV Downloads

### What to build
Every card/table gets a small **"↓ CSV"** button in its header.
One **"↓ Download All"** button in the top controls bar downloads everything at once as a zip-like
multi-sheet experience (one CSV per section, all in one go).

### Download buttons — one per visual

| Visual | What the CSV contains | Filename |
|---|---|---|
| KPI Cards | Bucket, Total GPs, Sales Active, Sales %, MoM change | `kpis_{tier}_{month}.csv` |
| Pivot 1 — Bucket Size | Bucket × Month matrix (all 13 months) | `pivot1_bucket_size_{tier}.csv` |
| Pivot 2 — Sales Active | Bucket × Month sales count + % conversion | `pivot2_sales_active_{tier}.csv` |
| Detailed Breakdown | prev_level, curr_level, GPs, % of total, payout, avg payout | `detail_{tier}_{month}.csv` |
| Tier Breakdown | Tier, total GPs, sales active, sales %, avg payout | `tier_breakdown_{month}.csv` |
| M1 Trend | Month, total GPs, M1 sales active, M1 % | `m1_trend_{tier}.csv` |
| Historical Trend | Month, M1%, M2%, M3%, Reactivation% | `historical_trend_{tier}.csv` |

### Download All button
Placed in the controls bar next to the filters.
Triggers all 7 CSV downloads at once (browser downloads them sequentially).
Label: **"↓ Download All CSVs"**

### Implementation approach
Pure JavaScript — no server needed. Uses `Blob` + `URL.createObjectURL` to generate
CSV files in-browser from the RAW data that is already embedded in the HTML.
Each download button calls a `downloadCSV(id)` function which builds the CSV string
and triggers a browser download.

---

## Change 2 — Smart Percentages

### The PM's perspective — what % numbers actually matter

A PM looking at retention data needs to answer 4 questions instantly:

1. **Are we retaining our best earners?** → M1 conversion % (of M1 bucket, how many sold again)
2. **Are things getting better or worse?** → MoM change in M1 %, Sales Active %
3. **How bad is dormancy?** → Re-activation % of total, and Re-activation conversion %
4. **Which bucket is worth calling?** → conversion % per bucket (M1 73%, M2 34%, M3 17%, Reactivation 6%)

### Where to add % — visual by visual

#### KPI Cards
Add a **MoM change %** badge on each card (green up arrow / red down arrow).
- M1 card: show "↑ +12%" or "↓ -8%" vs last month's M1 bucket size
- Also show **Sales conversion %** clearly: "436 / 598 = 73% converted" as a progress bar under the value

Current state: sub-line only shows raw count ("436 Sales Active")
New state: "436 / 598 → **73%** converted" + MoM badge

#### Pivot 1 — Bucket Size
Add a **MoM change %** column (last column) showing how the bucket changed vs prior month.
Example: M1 Active Jan=598, Dec=551 → "+9% MoM" in green.
Keep absolute numbers as primary, % as secondary smaller text below each cell.

#### Pivot 2 — Sales Active
This is the most important pivot for a PM.
Each cell should show: **count (conversion%)**
Example: "436 (73%)" — the 73% is what % of the bucket converted, right next to the count.
This makes it instantly readable: M1 73%, M2 34%, M3 17%, Reactivation 6%.
Total row shows: overall sales active count + overall conversion % of total pool.

#### Detailed Breakdown Table
Already has "% of Total" column. Add one more column:
**"Conversion %"** — for each previous_level, what % of that bucket sold again.
Example: M1 Active row → 436 Sales Active / 598 M1 total = 73%.
This column only makes sense for Sales Active filter — hide it for other filters.

#### M1 Retention Trend Chart
Already shows %. No change needed — this chart is clean.

#### Historical Trend Chart (bottom right)
Already shows %. No change needed.

#### Tier Breakdown Table
Already has "Sales %" column. Add:
**"MoM Sales % change"** — how did this tier's conversion % change vs last month.
Example: Platinum+ was 26% last month, 27% this month → "+1pp" in green.

#### Avg Payout Chart
Add the actual ₹ value as a label on top of each bar.
Currently values are only readable on hover.

### Summary of % additions

| Visual | % to add | Why a PM needs it |
|---|---|---|
| KPI cards | Conversion % + MoM change % | Instantly see if M1 is converting better or worse |
| Pivot 2 | Conversion % per cell (count + %) | See which bucket is worth calling without mental math |
| Pivot 1 | MoM change % per row (last column) | See if the active base is growing or shrinking |
| Detail table | Conversion % column | Know M1 converts at 73% vs Re-activation at 6% in one glance |
| Tier breakdown | MoM change in sales % | Is Platinum+ converting better or worse this month |
| Avg payout bar | ₹ value label on bars | Don't need to hover to read the number |

---

## Implementation Order

1. Add all % logic to `generate_dashboard.py` JavaScript
2. Add download functions and buttons
3. Add "Download All" button to controls bar
4. Regenerate `docs/index.html`
5. Verify all numbers in downloads match what's on screen

## Files touched
- `scripts/generate_dashboard.py` — all changes here
- `docs/index.html` — auto-regenerated
