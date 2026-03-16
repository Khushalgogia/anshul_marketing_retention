# Dashboard Q&A — Manager Questions & Answers

Questions a manager would ask when seeing this dashboard for the first time.
All numbers use the latest available data (March 2026) or January 2026 where CSV comparison is needed.

---

## Section 1 — Basic Understanding

---

**Q: What is this dashboard tracking?**

It tracks how many of our high-value GPs (Gold Partners) are staying active month over month —
and for those who have gone quiet, how many are coming back.
It tells us: are we retaining our earners, or are we losing them?

---

**Q: What does "Platinum+" mean? Is that our best GPs?**

Yes. Platinum+ means GPs whose total lifetime earnings on the platform have crossed ₹25,000.
- **Platinum:** ₹25,000 – ₹99,999 lifetime earnings → 2,031 GPs in March 2026
- **Elite:** above ₹1,00,000 lifetime earnings → 319 GPs in March 2026
- **Platinum+ combined:** 2,350 GPs in March 2026

These are our proven earners. They have demonstrated they can sell.

---

**Q: The dashboard shows 2,350 for Platinum+. Is that our total count of Platinum+ GPs?**

Yes — 2,350 is every Platinum+ GP being tracked in March 2026.
This number grows each month as more GPs cross the ₹25,000 lifetime threshold:

| Month | Platinum+ Total |
|---|---|
| Oct 2025 | 2,119 |
| Nov 2025 | 2,160 |
| Dec 2025 | 2,227 |
| Jan 2026 | 2,290 |
| Feb 2026 | 2,333 |
| Mar 2026 | **2,350** |

It grows because the tier is based on *cumulative* lifetime earnings — once a GP crosses ₹25,000
they stay Platinum+ forever, even if they stop selling.

---

**Q: So once a GP becomes Platinum+, they never go back down?**

Correct. Tier is one-way. If a GP has earned ₹25,001 total across all their sales ever,
they are Platinum+ forever — even if they haven't sold in 2 years.
This is why Re-activation is the biggest bucket (1,452 out of 2,350 in March 2026).

---

**Q: What is Gold tier then? Is Gold different from Gold+?**

- **Gold tier** = lifetime earnings ₹5,000 – ₹24,999. There are 19,104 Gold GPs in March 2026.
- **Gold+** (as used in the CSV filename) = informal term meaning Gold AND above, i.e., Gold + Platinum + Elite.
- The dashboard's "Platinum+" filter = Platinum + Elite only (above ₹25,000). It does NOT include Gold tier.

If the CSV is called "RM's Gold+_JAN26", it likely includes Platinum and Elite GPs
(those above ₹25,000), consistent with what the dashboard shows.

---

## Section 2 — The Buckets

---

**Q: What does M1 Active mean? M2? M3?**

These tell us *when a GP last made a sale*, looking backwards from the current month.

For **March 2026**:
- **New GP (18 GPs):** First-ever sale in Platinum/Elite tier was in March
- **M1 Active (521 GPs):** Sold something in February 2026
- **M2 Active (249 GPs):** Sold in January 2026, did NOT sell in February
- **M3 Active (110 GPs):** Sold in December 2025, did NOT sell in Jan or Feb
- **Re-activation (1,452 GPs):** Have not sold since November 2025 or earlier

The M number = how many months ago their last sale was.

---

**Q: So M1 Active is not about what they did this month — it's about what they did last month?**

Exactly right. M1 Active is the *input* cohort — these are GPs who came into this month
with recent momentum (they sold last month). Whether they sell again *this* month is what
Pivot 2 and the detail table show.

Think of it like this:
- M1 = "warm leads" — sold last month, likely to sell again
- M2 = "cooling off" — missed one month
- M3 = "almost cold" — missed two months
- Re-activation = "cold" — missed three or more months

---

**Q: What is Re-activation? Why are 1,455 of our best GPs in there?**

Re-activation = Platinum+ GPs who have not made a single sale in the last 3+ months.
For January 2026, of the 1,394 Re-activation GPs:
- **1,067 did nothing** (no leads, no sales) in January
- **248 created leads** but no sale
- **79 actually sold** — these are the Re-activation wins the RMs are targeting

This bucket is large because our Platinum+ total includes all GPs who *ever* crossed ₹25,000,
including those who went inactive years ago. The RM team calls them to bring them back.

---

**Q: What is New GP? Does it show up in Platinum+?**

New GP = a GP making their **first-ever sale within their current tier**, this month.

This is **tier-relative** — not just "first sale ever on the platform". A GP who has sold before
as Gold tier, then crosses ₹25,000 lifetime earnings and sells for the first time as Platinum,
shows as "New GP" for the Platinum tier that month.

In January 2026 Platinum+, there are **68 New GPs** — GPs who first crossed into Platinum/Elite
and sold in January.

For very first-time platform users (usually Silver tier), New GP works the same way — their first
sale anywhere is their first sale in Silver tier.

---

## Section 3 — The Numbers

---

**Q: The KPI card for M1 Active shows 220 (March 2026, Platinum+). What exactly does that mean?**

220 is the **Sales Active count** — 220 M1 GPs actually sold in March.
The small "out of 521" text shows the full M1 bucket (521 GPs who sold in February entered March as M1).
So 220 / 521 = **42% converted**.

The KPI card shows Sales Active as the big number because that is the actionable outcome:
"how many actually sold?" The bucket size is context ("out of how many?").

---

**Q: The Total GPs KPI shows 2,350. But I see that only 296 are Sales Active in March. That seems very low.**

Yes — only 296 of 2,350 Platinum+ GPs (12.6%) actually sold in March 2026.
The breakdown for March is:
- **Sales Active: 296** — sold in March
- **Leads Active: 507** — created leads but no sale in March
- **Inactive: 1,547** — did nothing in March

This is the core retention problem the dashboard is designed to highlight.
The RMs are calling the M1/M2/M3/Re-activation GPs to move them back into Sales Active.

---

**Q: In Pivot 1, January shows 545 for M1 Active. But the CSV shows 526. Which one is right?**

Both are correct, measured at different points in time:
- **CSV (526):** Pulled by Ankush at a specific date in January. Some December sales
  had not yet been backend-confirmed when he pulled the data.
- **Dashboard (545):** Queried from Redshift after all December sales were fully processed.
  Those late-confirmed sales added ~19 more GPs to the December seller pool → now M1 in January.

M2, M3, and Sales Active sub-counts match very closely between the two sources.

Note: the V4 dashboard also shows a **New GP** row for Platinum+ (68 GPs in January). The CSV does
not have this row — those GPs appear elsewhere in the CSV.

---

**Q: In Pivot 2 (Sales Active), January shows 383 for M1. The CSV shows 379. That's very close now.**

Yes — in V4 (tier-relative New GP), the numbers closely match.
The old dashboard showed M1 Sales Active = 436 vs CSV 379 — a 15% gap. That gap existed
because GPs who first crossed into Platinum in January (and sold) were being miscounted as M1.
Now they are correctly in the New GP bucket (68 GPs), and M1 Sales Active is 383 — just 4 above CSV.
M2 (51 vs 50), M3 (19 vs 19), and Re-activation (79 vs 85) are also very close.

---

**Q: You say Pivot 2 total for January (600) should equal February's M1 bucket. But Feb M1 is 590. Why are they different?**

They are close but not identical. The difference happens because:
- Some GPs who sold in January as Gold tier are now **Platinum in February** — they show as
  **New GP in February's Platinum bucket**, not as M1.
- Some January Sales Active GPs had unusual patterns (e.g., only re-classified later).

Verified: **across all tiers combined, the gap is exactly 0** for every month.
The small gap in Platinum+ only exists because of tier-crossing between months.

---

## Section 4 — The Charts

---

**Q: The M1 Retention % Trend line — what is it measuring exactly?**

It answers: what % of all Platinum+ GPs in that month are M1 GPs who sold again?

Formula: (M1 GPs who sold this month) ÷ (total Platinum+ GPs this month) × 100

Recent trend (V4 numbers):
- Oct 2025: 15.6%
- Nov 2025: 14.9%
- Dec 2025: 15.0%
- Jan 2026: 16.7% ← best month
- Feb 2026: 14.6%

January was the strongest month. February dipped. This is what to watch — if this line
trends down consistently, M1 retention is weakening.

---

**Q: The pie chart shows Re-activation is 61% of all Platinum+ GPs. That looks bad. Is it?**

It reflects reality — 61% of Platinum+ GPs are dormant (haven't sold in 3+ months).
This is common in any GP/agent network: a large base of past sellers who have gone quiet.
It is not a new problem — the pie has looked similar for months.

The RM team's job is to work through the Re-activation bucket via calls.
In January, they converted 79 Re-activation GPs back to Sales Active.

---

**Q: The Avg Payout bar chart shows M1 GPs earn ₹6,713 on average but Re-activation earns only ₹1,402. What does that tell us?**

M1 GPs (recently active) earn ~4.8x more per sale than Re-activation GPs (dormant GPs
making a comeback). New GP (₹6,620 avg) also earns nearly as much as M1 — new Platinum-tier
sellers come in motivated. This means:
1. Keeping M1 GPs active is more valuable than re-activating dormant ones
2. RM call time is better spent on M1 and M2 GPs than on the long-dormant Re-activation base
3. Re-activation GPs who come back tend to start with smaller, simpler products

---

**Q: The Historical Trend chart has 4 lines. How do I read it?**

Each line = what % of total Platinum+ GPs that month are Sales Active *from that bucket*.

- **M1 line (teal, highest):** % who sold last month AND sold again this month
- **M2 line (purple):** % who missed one month but came back
- **M3 line (amber):** % who missed two months but came back
- **Re-activation line (coral, lowest):** % of dormant GPs who came back

If M1 line goes up → retention is improving.
If Re-activation line goes up → more dormant GPs are being revived (RM calls working).
If M2 and M3 lines go up → more GPs are slipping and then recovering (churn cycling).

---

## Section 5 — Actions & Decisions

---

**Q: Which bucket should the RMs prioritize calling?**

In order of priority:
1. **M2 Active (249 GPs in March)** — missed only one month, still warm, highest recovery chance
2. **M3 Active (110 GPs in March)** — missed two months, still reachable
3. **M1 Active (521 GPs in March)** — just sold last month, encourage repeat sale
4. **Re-activation (1,452 GPs)** — cold, lower conversion, but large volume

The January data confirms: M1 GPs convert at 70%, M2 at 32%, M3 at 15%, Re-activation at 6%.
RMs should not spend equal time on all buckets — M1 and M2 give far better returns per call.

---

**Q: If I want to match this dashboard to the CSV Ankush maintains, which filter should I set?**

- **Tier:** Platinum + Elite
- **Month:** 2026-01 (for January)
- **Activity:** All Activity (for total bucket counts) or Sales Active (for the Sales Active sub-numbers)

Pivot 1 numbers will be slightly higher than the CSV due to late-confirmed sales.
Pivot 2 Sales Active numbers will also be slightly higher for the same reason.
M2 and M3 rows will match very closely.

---

**Q: This dashboard auto-refreshes. How often does the data change?**

The GitHub Actions workflow runs `generate_dashboard.py` daily.
It reads from `public.retention_dashboard_v4` in Redshift, which is the pre-built summary table.
The underlying table itself needs to be manually re-run (using `scripts/run_rebuild.py`)
when we want to refresh the full historical data from source.

---

## Section 6 — Understanding the Percentages

---

**Q: In Pivot 1, each cell has a small % badge like ▲9.1% or ▼12.2%. What is that measuring?**

That badge is the **MoM (month-over-month) change in bucket size**.

Formula: `(this month's count − last month's count) / last month's count × 100`

Base: the previous month's bucket size (the column to the right in the table).

Example — M1 Active, Jan '26 = 5,523 vs Dec '25 = 5,061:
`(5,523 − 5,061) / 5,061 × 100 = +9.1%`

This tells you the M1 pool grew by 9.1% — more people sold in December (Dec) than in November, so more entered January as M1. It says nothing about whether those people sold again in January.

---

**Q: In Pivot 2, each cell shows something like "1,157 / 21%". What is the 21%?**

That is the **conversion rate**: what fraction of the bucket (from Pivot 1) actually sold this month.

Formula: `Pivot 2 count / Pivot 1 count (same row, same month) × 100`

Base: the bucket size from Pivot 1 — the total GPs who entered that month in that bucket.

Example — M1 Active, Jan '26:
- Pivot 1 (bucket entering January): 5,523
- Pivot 2 (sold in January): 1,157
- `1,157 / 5,523 = 21%`

So 21% of GPs who sold in December came back and sold again in January.

---

**Q: Why does New GP always show 100% in Pivot 2?**

Because New GP is defined as a GP making their **very first sale ever** this month.
You cannot be classified as New GP without having sold — so every New GP by definition sold.
Pivot 1 count = Pivot 2 count = 100%. This is not a data error; it is logical and expected.
New GP's 100% is not a useful metric — ignore it.

---

**Q: The KPI card shows M1 Active = 3,505 with ▼33.3%. What does 33.3% mean?**

It is the **MoM change in bucket size**, same formula as the Pivot 1 badges.

Formula: `(Mar '26 M1 size − Feb '26 M1 size) / Feb '26 M1 size × 100`
= `(3,505 − 5,256) / 5,256 × 100 = −33.3%`

This means 1,751 fewer GPs entered March as M1 compared to February.
The reason: fewer GPs sold in February (Feb is often a shorter/slower month), so fewer entered March with recent-sale momentum.

---

**Q: The KPI card says "9% converted" under M1. What is the base for that 9%?**

Formula: `Sales Active sub-count / bucket size (big number on card) × 100`

For M1 Active, Mar '26:
- Bucket size (big number): 3,505
- Sales Active (teal sub-line): 319
- `319 / 3,505 = 9%`

This is the **same number as Pivot 2 for M1 in March**. The progress bar fills to 9% width to give a visual sense of the conversion.

---

**Q: The Tier Breakdown has a "Sales %" column and a "MoM Δ" column. What is the difference?**

- **Sales %** = `Sales Active GPs / Total GPs in that tier × 100` for the selected month.
  Base: total GPs in that tier for the selected month.

- **MoM Δ** = Sales % this month minus Sales % last month, expressed in **percentage points (pp)**.
  Base: the Sales % values, not the raw counts.

Why pp and not %? If Elite's Sales % went from 26% to 27%, the change is +1pp.
Saying "+3.8%" would be ambiguous — 3.8% of what?

---

**Q: The M1 Retention % Trend chart shows values like 16.8%, 19.0%. What is the base?**

Formula: `M1 Sales Active this month / Total Sales Active this month × 100`

Base: **total Sales Active** (all buckets combined) for the selected month and tier.

Example (Jan '26, Platinum+): 436 M1 Sales Active out of 600 total Sales Active = 73%.

This answers: "of everyone who sold this month, what share came from the M1 (recently warm) bucket?"
If this line rises, an increasing share of sales is coming from your warmest cohort — a healthy sign.

---

**Q: The Historical Trend chart has 4 lines that each show a %. Do they add up to 100%?**

Yes, always. Each line = `Bucket Sales Active / Total Sales Active × 100`.

Since every GP who sold belongs to exactly one bucket (M1, M2, M3, or Re-activation),
the four lines sum to 100% for any given month. New GP is excluded from this chart.

If M1's line goes up, another line must go down by the same amount.
If Re-activation's line goes up, more of the month's sales are coming from cold/dormant GPs.
