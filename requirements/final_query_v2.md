-- Version 2

drop table gromo_warehouse.temp_table1;

CREATE TABLE gromo_warehouse.temp_table1 AS

WITH pre_summed_payouts AS (
    -- Step 1: Squash payouts
    SELECT leadid, SUM(amount) AS total_lead_payout
    FROM gromo_warehouse.lead_payout_info
    GROUP BY 1
),
gp_monthly_activity AS (
    -- Step 2: Combine Leads and Sales into a timeline
    SELECT gpuid, activity_month, SUM(leads_count) AS leads_count, SUM(sales_count) AS sales_count, SUM(payout_sum) AS payout_sum
    FROM (
        SELECT li.gpuid, DATE_TRUNC('month', CAST(JSON_EXTRACT_PATH_TEXT(li.createdat, '$date') AS DATE)) AS activity_month, 1 AS leads_count, 0 AS sales_count, 0 AS payout_sum
        FROM gromo_warehouse.lead_info li 
        WHERE li.gpuid IS NOT NULL AND li.gpuid != '' AND (li.memberid IS NULL OR li.memberid = '')
        UNION ALL
        SELECT li.gpuid, DATE_TRUNC('month', CAST(JSON_EXTRACT_PATH_TEXT(li.dateofsale, '$date') AS DATE)) AS activity_month, 0 AS leads_count, 1 AS sales_count, COALESCE(p.total_lead_payout, 0) AS payout_sum
        FROM gromo_warehouse.lead_info li
        LEFT JOIN pre_summed_payouts p ON li._id = p.leadid
        WHERE li.gpuid IS NOT NULL AND li.gpuid != '' AND (li.memberid IS NULL OR li.memberid = '') AND li.dateofsale IS NOT NULL AND li.dateofsale != ''
    ) combined_events
    GROUP BY gpuid, activity_month
),
date_spine AS (
    -- Step 3: All unique months
    SELECT DISTINCT activity_month AS reporting_month FROM gp_monthly_activity
),
gp_first_month AS (
    -- Step 4: GP Start dates
    SELECT gpuid, MIN(activity_month) AS first_month FROM gp_monthly_activity GROUP BY gpuid
),
gp_month_matrix AS (
    -- Step 5: Continuous timeline
    SELECT g.gpuid, d.reporting_month FROM gp_first_month g JOIN date_spine d ON d.reporting_month >= g.first_month
),
gp_rolling_metrics AS (
    -- Step 6: Past performance tracking
    SELECT 
        m.gpuid, m.reporting_month,
        COALESCE(a.leads_count, 0) AS m0_leads,
        COALESCE(a.sales_count, 0) AS m0_sales,
        COALESCE(a.payout_sum, 0) AS m0_earning,
        SUM(COALESCE(a.payout_sum, 0)) OVER (PARTITION BY m.gpuid ORDER BY m.reporting_month ROWS UNBOUNDED PRECEDING) AS lifetime_payout,
        COALESCE(LAG(COALESCE(a.payout_sum, 0), 1) OVER (PARTITION BY m.gpuid ORDER BY m.reporting_month), 0) AS m1_earning,
        COALESCE(LAG(COALESCE(a.payout_sum, 0), 2) OVER (PARTITION BY m.gpuid ORDER BY m.reporting_month), 0) AS m2_earning,
        COALESCE(LAG(COALESCE(a.payout_sum, 0), 3) OVER (PARTITION BY m.gpuid ORDER BY m.reporting_month), 0) AS m3_earning
    FROM gp_month_matrix m
    LEFT JOIN gp_monthly_activity a ON m.gpuid = a.gpuid AND m.reporting_month = a.activity_month
),
gp_base_matrix AS (
    -- Step 7: The Original Flawless Matrix (Guarantees M1, M2, M3 match 100%)
    SELECT 
        gpuid, reporting_month, m0_earning,
        CASE 
            WHEN lifetime_payout > 99999 THEN 'Elite'
            WHEN lifetime_payout > 24999 THEN 'Platinum'
            WHEN lifetime_payout > 4999 THEN 'Gold'
            ELSE 'Silver'
        END AS elite_tier,
        CASE
            WHEN m1_earning > 0 THEN 'M1 Active'
            WHEN m2_earning > 0 THEN 'M2 Active'
            WHEN m3_earning > 0 THEN 'M3 Active'
            ELSE 'Re-activation'
        END AS previous_level,
        CASE
            WHEN m0_sales > 0 THEN 'Sales Active'
            WHEN m0_leads > 0 THEN 'Leads Active'
            ELSE 'Inactive'
        END AS current_level
    FROM gp_rolling_metrics
),
gp_unpivoted_overlap AS (
    -- STEP 8: THE OVERLAP INJECTION
    
    -- Part A: Keep all the original M1, M2, M3, and Reactivation rows untouched
    SELECT * FROM gp_base_matrix
    
    UNION ALL
    
    -- Part B: Inject a duplicated row for EVERY user who made a sale this month, labeling them "M0 Active"
    SELECT 
        gpuid, reporting_month, m0_earning, elite_tier,
        'M0 Active' AS previous_level, -- Forcing the M0 label into your pivot column
        current_level
    FROM gp_base_matrix
    WHERE current_level = 'Sales Active'
)
-- Step 9: Final Aggregation to feed QuickSight
SELECT 
    reporting_month,
    elite_tier,
    previous_level,
    current_level,
    COUNT(DISTINCT gpuid) AS gp_count,
    SUM(m0_earning) AS total_payout
FROM gp_unpivoted_overlap
GROUP BY 
    reporting_month, elite_tier, previous_level, current_level
ORDER BY 
    reporting_month DESC, elite_tier, previous_level;


GRANT SELECT ON gromo_warehouse.temp_table1 TO metabase;