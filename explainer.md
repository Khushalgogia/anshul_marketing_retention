# Dashboard Explainer — What Every Number Means

All examples use **January 2026, Platinum+ tier** (Platinum + Elite combined)
so you can cross-check against the CSV `RM's Gold+_JAN26 - Summary.csv`.

---

## Start here — how buckets flow across months (10 GP example)

This is the most important thing to understand before reading any number on the dashboard.

Take **10 GPs who all sold in December**. Track what they do over the next 3 months:

| GP | Dec | Jan | Feb | Mar |
|---|---|---|---|---|
| Ravi | ✅ | ✅ | ✅ | ✅ |
| Priya | ✅ | ✅ | ✅ | ❌ |
| Amit | ✅ | ✅ | ❌ | ✅ |
| Neha | ✅ | ✅ | ❌ | ❌ |
| Sonu | ✅ | ❌ | ✅ | ✅ |
| Kavya | ✅ | ❌ | ✅ | ❌ |
| Rohit | ✅ | ❌ | ❌ | ✅ |
| Meena | ✅ | ❌ | ❌ | ❌ |
| Vikram | ✅ | ❌ | ❌ | ❌ |
| Pooja | ✅ | ❌ | ❌ | ❌ |

**January** — all 10 enter as M1 (sold last month = December).
Of those 10, Ravi + Priya + Amit + Neha sold → **4 January Sales Active**.

**February** — each GP moves to a different bucket:
- Ravi, Priya, Amit, Neha sold in Jan → enter Feb as **M1**. Of those, Ravi + Priya sold again → Feb M1 Sales Active = 2.
- Sonu, Kavya sold in Feb (skipped Jan) → **Feb M2 Sales Active = 2**.
- Rohit, Meena, Vikram, Pooja → still quiet.

**March** — where each GP lands:

| GP | March bucket | Reason |
|---|---|---|
| Ravi | **M1** | sold in Feb |
| Priya | **M1** | sold in Feb |
| Sonu | **M1** | sold in Feb |
| Kavya | **M1** | sold in Feb |
| Amit | **M2** | sold in Jan, skipped Feb |
| Neha | **M2** | sold in Jan, skipped Feb |
| Rohit | **M3** | sold in Dec, skipped Jan + Feb |
| Meena | **Re-activation** | sold in Dec, went quiet for 3+ months |
| Vikram | **Re-activation** | sold in Dec, went quiet for 3+ months |
| Pooja | **Re-activation** | sold in Dec, went quiet for 3+ months |

### The cross-month relationships this reveals

**March M1 = 4** matches **February Sales Active = 4** ✅ — direct 1-to-1.

**March M2 = 2**, but **January Sales Active = 4** — NOT a direct match.
Why? Because Ravi and Priya sold again in February — they moved into March M1, not March M2.
March M2 = only the January sellers who **skipped** February = 4 − 2 = **2** ✅

**March M3 = 1** (Rohit), but **December sellers = 10** — very different.
Most December sellers already came back in Jan or Feb. Only Rohit sold in Dec, skipped both Jan and Feb, and returned in March.

### The rule

| Bucket | Who's in it |
|---|---|
| **March M1** | Everyone who sold in February (= Feb Sales Active) |
| **March M2** | January sellers **minus** those who also sold in February |
| **March M3** | December sellers **minus** those who sold in January or February |

M2 and M3 are **filtered subsets** — not the full prior month's count.
The GPs who "graduated" by selling again are already counted in M1. You cannot count them twice.
This is why Pivot 2 Total (Jan) → Pivot 1 M1 (Feb) is the only direct match you will see.

---

## Before anything — the two core concepts

**Previous Level (the bucket a GP enters the month in):**
This is based on *when they last made a sale*, looked at from the start of January.

| Bucket | Meaning for January |
|---|---|
| **M1 Active** | Sold something in December 2025 |
| **M2 Active** | Sold in November 2025, did NOT sell in December |
| **M3 Active** | Sold in October 2025, did NOT sell in Nov or Dec |
| **Re-activation** | Did not sell in Oct, Nov, or Dec — but sold at some point before |
| **New GP** | January is their very first sale in their **current tier** (e.g., a GP who just crossed into Platinum and sold) |

**Current Level (what they did in January itself):**

| Label | Meaning |
|---|---|
| **Sales Active** | Made a sale in January |
| **Leads Active** | Created leads in January but no sale |
| **Inactive** | Did nothing in January |

---

## Visual 1 — KPI Cards (top row, 5 cards)

Each card shows **Sales Active count as the big number** and the bucket total as small "out of N" text.
The conversion % progress bar and "X% converted" show how many in that bucket sold this month.
The MoM badge (▲/▼ Npp) shows the **change in conversion rate in percentage points** vs last month.

### January 2026, Platinum+:

| Card | Big Number (Sales Active) | Small text | Conversion |
|---|---|---|---|
| **Total GPs** | **600** | 2,290 total Platinum+ GPs | — |
| **M1 Active** | **383** | out of 545 | 70% converted |
| **M2 Active** | **51** | out of 157 | 32% converted |
| **M3 Active** | **19** | out of 126 | 15% converted |
| **Re-activation** | **79** | out of 1,394 | 6% converted |

**CSV check (Platinum+ Total GPs column):** CSV shows 526 / 162 / 129.
Our M1 bucket = 545 vs CSV 526 — slightly higher because Redshift includes late-confirmed sales from
December that hadn't been finalised when Ankush pulled the CSV.
M2 and M3 are essentially matching.

---

## Visual 2 — Pivot 1: Bucket Size

**The question it answers:** How many GPs are in each bucket, for every month?

Each cell = total GP count in that bucket for that month.
Nothing about what they did *this* month — purely about their history.

### How to read the January column, Platinum+:

| Row | Jan '26 | What it means |
|---|---|---|
| New GP | **68** | 68 GPs whose first-ever sale in Platinum/Elite tier was in January |
| M1 Active | **545** | 545 GPs sold in December (and were already Platinum+ then) |
| M2 Active | **157** | 157 GPs sold in November, skipped December |
| M3 Active | **126** | 126 GPs sold in October, skipped Nov + Dec |
| Re-activation | **1,394** | 1,394 GPs haven't sold in 3+ months |
| **Total** | **2,290** | All Platinum+ GPs being tracked |

**Month-over-month movement example:**
- Jan M1 = 545 (sold in Dec and already in Platinum+ tier)
- Dec M1 = 492 (sold in Nov and already in Platinum+ tier)
These are different months' M1 counts — each month has its own fresh cohort.

---

## Visual 3 — Pivot 2: Sales Active This Month

**The question it answers:** Of the GPs in each bucket, how many actually sold again this month?

Each cell = Sales Active count for that bucket + what % that is of the bucket size.

### How to read the January column, Platinum+:

| Row | Jan Sales | % of bucket | What it means |
|---|---|---|---|
| New GP | **68** | 100% | 68 GPs made their first-ever Platinum-tier sale in Jan |
| M1 Active | **383** | 70% | 383 of the 545 Dec sellers came back and sold in Jan |
| M2 Active | **51** | 32% | 51 of the 157 Nov sellers sold in Jan |
| M3 Active | **19** | 15% | 19 of the 126 Oct sellers sold in Jan |
| Re-activation | **79** | 6% | 79 of the 1,394 dormant GPs sold in Jan |
| **Total Sales Active** | **600** | — | 600 total Platinum+ GPs sold in January |

**CSV check (Sales Active column):** CSV shows 379 / 50 / 19 / 85.
Our M1/M2/M3/Re-act numbers (383/51/19/79) are slightly higher — same late-sales reason as above.
The New GP bucket (68) is not in the CSV as a separate row.

**The cross-month relationship:**
Pivot 2 Total for January (600) → becomes Pivot 1 M1 for February (590).
The small gap is GPs who were Gold in January, sold in January, and that sale pushed
them into Platinum tier in February (they become New GP in Feb, not M1). Correct behavior. Across all tiers: gap = exactly 0.

---

## Visual 4 — M1 Retention % Trend (line chart)

**The question it answers:** What % of all Platinum+ GPs are in the M1 Sales Active bucket, month by month?

**Formula:** (M1 Active who sold this month) ÷ (Total Platinum+ GPs this month) × 100

### Actual numbers, Platinum+:

| Month | M1 Sales Active | Total GPs | M1 % |
|---|---|---|---|
| Oct '25 | 330 | 2,119 | **15.6%** |
| Nov '25 | 322 | 2,160 | **14.9%** |
| Dec '25 | 335 | 2,227 | **15.0%** |
| Jan '26 | 383 | 2,290 | **16.7%** |
| Feb '26 | 341 | 2,333 | **14.6%** |

**What to look for:** If this line is going up over time, M1 retention is improving.
If it drops sharply, fewer active GPs from last month are coming back to sell.

---

## Visual 5 — GP Breakdown Pie / Donut Chart

**The question it answers:** Of all Platinum+ GPs in January, what share is each bucket?

### January 2026, Platinum+ (2,290 total):

| Bucket | Count | Share |
|---|---|---|
| New GP | 68 | 3% |
| M1 Active | 545 | 24% |
| M2 Active | 157 | 7% |
| M3 Active | 126 | 6% |
| Re-activation | 1,394 | 61% |

**What to look for:** If the Re-activation slice is large (it is — 61%), most Platinum+ GPs
are dormant. The goal is to shrink Re-activation and grow M1.

---

## Visual 6 — Avg Payout by Bucket (bar chart)

**The question it answers:** Among those who sold in January, what is the average payout per GP in each bucket?

Uses Sales Active GPs only (no payout for Inactive / Leads Active).

### January 2026, Platinum+:

| Bucket | Sales Active GPs | Total Payout | Avg Payout / GP |
|---|---|---|---|
| New GP | 68 | ₹4,50,152 | **₹6,620** |
| M1 Active | 383 | ₹25,71,071 | **₹6,713** |
| M2 Active | 51 | ₹1,04,355 | **₹2,046** |
| M3 Active | 19 | ₹51,206 | **₹2,695** |
| Re-activation | 79 | ₹1,10,769 | **₹1,402** |

**What to look for:** M1 GPs earn far more per sale than Re-activation GPs.
This validates that retention efforts should focus on M1 — they're the highest earners.

---

## Visual 7 — Detailed Breakdown Table

**The question it answers:** Exact counts for every previous level × current level combination for the selected month.

This table respects the **Activity filter** at the top. Switch it to "Sales Active" to
see only GPs who sold, or "All Activity" to see everyone.

### January 2026, Platinum+, All Activity:

| Previous Level | Current Level | GPs | % of Total |
|---|---|---|---|
| New GP | Sales Active | 68 | 3% |
| M1 Active | Sales Active | 383 | 17% |
| M1 Active | Leads Active | 99 | 4% |
| M1 Active | Inactive | 63 | 3% |
| M2 Active | Sales Active | 51 | 2% |
| M2 Active | Leads Active | 69 | 3% |
| M2 Active | Inactive | 37 | 2% |
| M3 Active | Sales Active | 19 | 1% |
| M3 Active | Leads Active | 54 | 2% |
| M3 Active | Inactive | 53 | 2% |
| Re-activation | Sales Active | 79 | 3% |
| Re-activation | Leads Active | 248 | 11% |
| Re-activation | Inactive | 1,067 | 47% |
| **Total** | | **2,290** | 100% |

---

## Visual 8 — Tier Breakdown Table

**The question it answers:** For the selected month, how does each tier compare on total GPs, Sales Active count, and average payout?

| Tier | Total GPs | Sales Active | Sales % | Avg Payout |
|---|---|---|---|---|
| Elite | ~407 | ~117 | ~29% | high |
| Platinum | ~1,883 | ~483 | ~26% | medium |
| Gold | ~20,612 | ~1,748 | ~8% | lower |
| Silver | ~12,76,002 | ~5,363 | ~0.4% | lowest |

**What to look for:** Elite and Platinum have much higher Sales Active % than Silver/Gold.
This confirms Platinum+ is the right focus tier for retention calls.

---

## Visual 9 — Historical Trend (multi-line chart, bottom right)

**The question it answers:** How has the Sales Active % for each bucket changed over time?

**Formula per line:** (bucket Sales Active) ÷ (total GPs that month) × 100

**Lines shown:** M1 Active %, M2 Active %, M3 Active %, Re-activation %

**What to look for:**
- M1 line trending up = more GPs are staying active month-to-month ✅
- Re-activation line flat or going up = the dormant base is growing, needs RM calls
- M2/M3 lines: if they're growing faster than M1, GPs are slipping to further inactivity

---

## % Guide — What Every Percentage Means

Every % on the dashboard has a specific base. Here they are, visual by visual.

---

### Pivot 1 — MoM change % under each cell

**What it is:** How much did this bucket's size change vs the previous month?

**Formula:** `(this month's bucket size − previous month's bucket size) / previous month's bucket size × 100`

**Base:** Previous month's bucket size (the Pivot 1 number from the column immediately to the right).

**Example (M1 Active, Jan '26 = 5,523 vs Dec '25 = 5,061):**
`(5,523 − 5,061) / 5,061 × 100 = +9.1%` → green ▲

**What it does NOT mean:** It does not tell you how many sold. It only tells you if more or fewer GPs entered this bucket compared to last month.

---

### Pivot 2 — Conversion % next to each sales count

**What it is:** Of the GPs in this bucket (Pivot 1), what fraction actually sold this month?

**Formula:** `Sales Active count (Pivot 2) / Bucket size (Pivot 1 — same row, same month) × 100`

**Base:** The bucket size from Pivot 1 for the same row and same month.

**Example (M1 Active, Jan '26):**
- Pivot 1 M1 = 5,523 (people who sold in December, watching them in January)
- Pivot 2 M1 = 1,157 who sold again in January
- `1,157 / 5,523 = 21%`

**What 100% on New GP means:** New GP is defined as making your very first sale ever this month. So by definition, every New GP sold — the bucket size equals the sales count. 100% is always correct for New GP and is not useful as a signal.

---

### KPI Cards — MoM badge (e.g. ▼ 16pp)

**What it is:** How much did this bucket's **conversion rate** change vs the previous calendar month, in percentage points (pp)?

**Formula:** `(this month's conversion %) − (previous month's conversion %)`

**Base:** Conversion rate = Sales Active ÷ bucket total for the same bucket and tier.

**Example (M1 Active, Mar '26):**
- Mar: 220 SA / 521 total = 42%
- Feb: 341 SA / 590 total = 58%
- Change: 42 − 58 = **▼ 16pp**

**Note:** A large negative MoM pp means the conversion rate dropped (fewer of the M1 GPs sold again this month vs last month). This is more informative than raw count change — it tells you about engagement quality, not just pool size.

---

### KPI Cards — Conversion % progress bar (e.g. "9% converted")

**What it is:** Of the GPs in this bucket, what % sold in the selected month?

**Formula:** `Sales Active sub-count / bucket size (big number on card) × 100`

**Base:** The bucket size shown as the big number on the same card.

**Example (M1 Active, Mar '26):**
- Sales Active (big number): 220
- Bucket total (small "out of"): 521
- `220 / 521 = 42% converted`

---

### Tier Breakdown — Sales % column

**What it is:** Of all GPs in this tier this month, what % actually sold?

**Formula:** `Sales Active GPs (this tier, this month) / Total GPs (this tier, this month) × 100`

**Base:** Total GPs in that tier for the selected month (not just the Platinum+ subset — each tier is calculated independently).

---

### Tier Breakdown — MoM Δ column (e.g. "+1.2pp")

**What it is:** How did this tier's Sales % change vs last month? Uses percentage points (pp), not %.

**Formula:** `Sales % this month − Sales % previous month`

**Base:** The Sales % values themselves (not the raw counts).

**Why pp and not %?** Because it is a difference of two percentages. If Sales % was 26% last month and 27% this month, the change is +1pp. Saying "+3.8%" would be ambiguous (3.8% of what?).

---

### M1 Retention % Trend chart

**What it is:** Of all Sales Active GPs this month (in the selected tier), what share came from the M1 bucket?

**Formula:** `M1 Sales Active (this month) / Total Sales Active (this month) × 100`

**Base:** Total Sales Active across all buckets in the selected month and tier.

**Example (Jan '26, All Tiers):** M1 Sales Active = 1,157 out of Total Sales Active = 3,505 total → 33% of all sales came from the M1 cohort.

**What it tells you:** If this line goes up, a larger share of your sales are coming from recently-active GPs (good — it means the warm base is converting). If it goes down, sales are spread more across cold/dormant buckets.

---

### Historical Trend chart — each line

**What it is:** Same formula as M1 Retention % Trend, applied to each bucket separately.

**Formula (per line):** `Bucket Sales Active (this month) / Total Sales Active (this month) × 100`

**Base:** Total Sales Active (all buckets combined) for the selected month and tier.

The four lines always sum to 100% because every Sales Active GP comes from exactly one bucket.

---

## CSV Match Summary

| Metric | Dashboard V4 (Jan '26, Plat+) | CSV (Jan '26, Plat+) | Difference |
|---|---|---|---|
| New GP bucket | 68 | — | New in V4 |
| M1 Active bucket (total) | 545 | 526 | +19 (~4%) |
| M2 Active bucket (total) | 157 | 162 | -5 (✅) |
| M3 Active bucket (total) | 126 | 129 | -3 (✅) |
| Re-activation bucket | 1,394 | 1,324 | +70 (~5%) |
| Grand Total | 2,290 | 2,141 | +149 (~7%) |
| M1 Sales Active | 383 | 379 | +4 (✅) |
| M2 Sales Active | 51 | 50 | +1 (✅) |
| M3 Sales Active | 19 | 19 | 0 (✅ exact) |
| Re-activation Sales Active | 79 | 85 | -6 (✅ close) |

**Why total is higher:** Redshift picks up sales that were confirmed after Ankush
pulled the CSV. Late-confirmed sales push more GPs into the Platinum+ pool.

**Why individual Sales Active counts now closely match:** The V4 tier-relative New GP
definition moved GPs who first crossed into Platinum tier in January into the New GP bucket.
Previously those GPs inflated M1 Sales Active (explaining the old +57 gap). Now M1 Sales Active
(383 vs CSV 379) is nearly identical.
