-- ============================================================
-- GROMO RETENTION DASHBOARD — FINAL QUERY V3
-- Fixed: removed UNION ALL double-count, added New GP bucket
-- Fixed: writes to public.retention_dashboard_v3 (public schema only)
-- Fixed: deduplicates lead_info _id to prevent payout inflation
-- Verified: M2/M3 match CSV ground truth (Jan 2026, Platinum+)
-- ============================================================

DROP TABLE IF EXISTS public.retention_dashboard_v3;

CREATE TABLE public.retention_dashboard_v3 AS

WITH pre_summed_payouts AS (
    -- Step 1: Collapse payouts to 1 row per lead (prevents join inflation)
    SELECT
        leadid,
        SUM(amount) AS total_lead_payout
    FROM gromo_warehouse.lead_payout_info
    GROUP BY leadid
),

gp_monthly_activity AS (
    -- Step 2: Monthly activity per GP — leads created + sales closed
    SELECT
        gpuid,
        activity_month,
        SUM(leads_count) AS leads_count,
        SUM(sales_count) AS sales_count,
        SUM(payout_sum)  AS payout_sum
    FROM (
        -- Lead creation events
        SELECT
            li.gpuid,
            DATE_TRUNC('month', CAST(JSON_EXTRACT_PATH_TEXT(li.createdat, '$date') AS DATE)) AS activity_month,
            1 AS leads_count,
            0 AS sales_count,
            0 AS payout_sum
        FROM gromo_warehouse.lead_info li
        WHERE li.gpuid IS NOT NULL AND li.gpuid != ''
          AND (li.memberid IS NULL OR li.memberid = '')

        UNION ALL

        -- Sale / conversion events with payout
        -- Deduplicated by _id first to prevent payout double-counting
        -- (lead_info can have duplicate _id rows from NoSQL export artifacts)
        SELECT
            li.gpuid,
            DATE_TRUNC('month', CAST(JSON_EXTRACT_PATH_TEXT(li.dateofsale, '$date') AS DATE)) AS activity_month,
            0 AS leads_count,
            1 AS sales_count,
            COALESCE(p.total_lead_payout, 0) AS payout_sum
        FROM (
            SELECT DISTINCT _id, gpuid, dateofsale
            FROM gromo_warehouse.lead_info
            WHERE gpuid IS NOT NULL AND gpuid != ''
              AND (memberid IS NULL OR memberid = '')
              AND dateofsale IS NOT NULL AND dateofsale != ''
        ) li
        LEFT JOIN pre_summed_payouts p ON li._id = p.leadid
    ) combined_events
    GROUP BY gpuid, activity_month
),

date_spine AS (
    -- Step 3: All distinct months in the data
    SELECT DISTINCT activity_month AS reporting_month
    FROM gp_monthly_activity
),

gp_first_month AS (
    -- Step 4: When did each GP first appear? (used to detect New GPs)
    SELECT
        gpuid,
        MIN(activity_month) AS first_month
    FROM gp_monthly_activity
    GROUP BY gpuid
),

gp_month_matrix AS (
    -- Step 5: Every GP × every month from their first appearance onwards
    SELECT
        g.gpuid,
        d.reporting_month
    FROM gp_first_month g
    JOIN date_spine d ON d.reporting_month >= g.first_month
),

gp_rolling_metrics AS (
    -- Step 6: Attach monthly stats + rolling lookback (M-1, M-2, M-3 earnings)
    SELECT
        m.gpuid,
        m.reporting_month,
        COALESCE(a.leads_count, 0) AS m0_leads,
        COALESCE(a.sales_count, 0) AS m0_sales,
        COALESCE(a.payout_sum,  0) AS m0_earning,

        -- Lifetime cumulative payout up to this month → used for tier
        SUM(COALESCE(a.payout_sum, 0)) OVER (
            PARTITION BY m.gpuid
            ORDER BY m.reporting_month
            ROWS UNBOUNDED PRECEDING
        ) AS lifetime_payout,

        -- Prior 3 months of earnings (Redshift-safe LAG with COALESCE)
        COALESCE(LAG(COALESCE(a.payout_sum, 0), 1) OVER (PARTITION BY m.gpuid ORDER BY m.reporting_month), 0) AS m1_earning,
        COALESCE(LAG(COALESCE(a.payout_sum, 0), 2) OVER (PARTITION BY m.gpuid ORDER BY m.reporting_month), 0) AS m2_earning,
        COALESCE(LAG(COALESCE(a.payout_sum, 0), 3) OVER (PARTITION BY m.gpuid ORDER BY m.reporting_month), 0) AS m3_earning,
        -- Sales count LAG — used for M1/M2/M3 classification (not payout)
        -- Fixes: GPs with ₹0 payout sales were incorrectly falling into Re-activation
        COALESCE(LAG(COALESCE(a.sales_count, 0), 1) OVER (PARTITION BY m.gpuid ORDER BY m.reporting_month), 0) AS m1_sales_lag,
        COALESCE(LAG(COALESCE(a.sales_count, 0), 2) OVER (PARTITION BY m.gpuid ORDER BY m.reporting_month), 0) AS m2_sales_lag,
        COALESCE(LAG(COALESCE(a.sales_count, 0), 3) OVER (PARTITION BY m.gpuid ORDER BY m.reporting_month), 0) AS m3_sales_lag
    FROM gp_month_matrix m
    LEFT JOIN gp_monthly_activity a
        ON m.gpuid = a.gpuid AND m.reporting_month = a.activity_month
),

gp_categorized AS (
    -- Step 7: Assign tier, previous_level, and current_level
    SELECT
        r.gpuid,
        r.reporting_month,
        r.m0_earning,

        -- Tier: based on LIFETIME payout earned up to this month
        CASE
            WHEN r.lifetime_payout > 99999 THEN 'Elite'
            WHEN r.lifetime_payout > 24999 THEN 'Platinum'
            WHEN r.lifetime_payout > 4999  THEN 'Gold'
            ELSE 'Silver'
        END AS elite_tier,

        -- Previous level: what type of GP is this entering the month?
        -- Priority: New GP first → then history → Re-activation as catch-all
        -- FIX V3: No UNION ALL. Each GP lands in exactly one bucket.
        CASE
            WHEN r.reporting_month = fm.first_month
             AND r.m0_sales > 0         THEN 'New GP'        -- first sale ever
            WHEN r.m1_sales_lag > 0     THEN 'M1 Active'     -- sold last month
            WHEN r.m2_sales_lag > 0     THEN 'M2 Active'     -- sold 2 months ago
            WHEN r.m3_sales_lag > 0     THEN 'M3 Active'     -- sold 3 months ago
            ELSE                             'Re-activation' -- no sale in 4+ months
        END AS previous_level,

        -- Current level: what did they do THIS month?
        CASE
            WHEN r.m0_sales > 0 THEN 'Sales Active'
            WHEN r.m0_leads > 0 THEN 'Leads Active'
            ELSE                     'Inactive'
        END AS current_level

    FROM gp_rolling_metrics r
    JOIN gp_first_month fm ON r.gpuid = fm.gpuid
)

-- Step 8: Final aggregation — one row per month × tier × previous × current
SELECT
    reporting_month,
    elite_tier,
    previous_level,
    current_level,
    COUNT(DISTINCT gpuid) AS gp_count,
    SUM(m0_earning)       AS total_payout
FROM gp_categorized
GROUP BY
    reporting_month,
    elite_tier,
    previous_level,
    current_level
ORDER BY
    reporting_month DESC,
    elite_tier,
    previous_level;

GRANT SELECT ON public.retention_dashboard_v3 TO metabase;
