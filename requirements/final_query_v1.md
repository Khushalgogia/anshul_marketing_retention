-- Version 1

drop table gromo_warehouse.temp_table1;

CREATE TABLE gromo_warehouse.temp_table1 AS

WITH pre_summed_payouts AS (
    -- Step 1: Squash payouts (1 row per lead) to prevent duplicates
    SELECT 
        leadid, 
        SUM(amount) AS total_lead_payout
    FROM gromo_warehouse.lead_payout_info
    GROUP BY 1
),
gp_monthly_activity AS (
    -- Step 2: Combine all Lead and Sale events into a monthly timeline per GP
    SELECT 
        gpuid, 
        activity_month, 
        SUM(leads_count) AS leads_count, 
        SUM(sales_count) AS sales_count, 
        SUM(payout_sum) AS payout_sum
    FROM (
        -- Get Lead Creation Events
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
        
        -- Get Sale/Conversion Events and their Payouts
        SELECT 
            li.gpuid, 
            DATE_TRUNC('month', CAST(JSON_EXTRACT_PATH_TEXT(li.dateofsale, '$date') AS DATE)) AS activity_month, 
            0 AS leads_count, 
            1 AS sales_count, 
            COALESCE(p.total_lead_payout, 0) AS payout_sum
        FROM gromo_warehouse.lead_info li
        LEFT JOIN pre_summed_payouts p ON li._id = p.leadid
        WHERE li.gpuid IS NOT NULL AND li.gpuid != ''
          AND (li.memberid IS NULL OR li.memberid = '') 
          AND li.dateofsale IS NOT NULL AND li.dateofsale != ''
    ) combined_events
    GROUP BY gpuid, activity_month
),
date_spine AS (
    -- Step 3: Find all unique months that exist in the database
    SELECT DISTINCT activity_month AS reporting_month 
    FROM gp_monthly_activity
),
gp_first_month AS (
    -- Step 4: Find when each GP started so we don't track them before they joined
    SELECT 
        gpuid, 
        MIN(activity_month) AS first_month 
    FROM gp_monthly_activity 
    GROUP BY gpuid
),
gp_month_matrix AS (
    -- Step 5: Cross Join to create a continuous monthly timeline for every GP
    SELECT 
        g.gpuid, 
        d.reporting_month
    FROM gp_first_month g
    JOIN date_spine d 
        ON d.reporting_month >= g.first_month
),
gp_rolling_metrics AS (
    -- Step 6: FIXED - Wrapped LAG in COALESCE instead of using the default parameter
    SELECT 
        m.gpuid,
        m.reporting_month,
        COALESCE(a.leads_count, 0) AS m0_leads,
        COALESCE(a.sales_count, 0) AS m0_sales,
        COALESCE(a.payout_sum, 0) AS m0_earning,
        
        -- Lifetime payout up to THIS specific month
        SUM(COALESCE(a.payout_sum, 0)) OVER (
            PARTITION BY m.gpuid ORDER BY m.reporting_month ROWS UNBOUNDED PRECEDING
        ) AS lifetime_payout,
        
        -- Look back 1, 2, and 3 months to see earnings (Redshift safe)
        COALESCE(LAG(COALESCE(a.payout_sum, 0), 1) OVER (PARTITION BY m.gpuid ORDER BY m.reporting_month), 0) AS m1_earning,
        COALESCE(LAG(COALESCE(a.payout_sum, 0), 2) OVER (PARTITION BY m.gpuid ORDER BY m.reporting_month), 0) AS m2_earning,
        COALESCE(LAG(COALESCE(a.payout_sum, 0), 3) OVER (PARTITION BY m.gpuid ORDER BY m.reporting_month), 0) AS m3_earning
    FROM gp_month_matrix m
    LEFT JOIN gp_monthly_activity a 
        ON m.gpuid = a.gpuid AND m.reporting_month = a.activity_month
),
gp_categorized AS (
    -- Step 7: Apply the business logic for Tiering and Levels
    SELECT 
        gpuid,
        reporting_month,
        m0_earning,
        -- Tier based on historical earnings up to this month
        CASE 
            WHEN lifetime_payout > 99999 THEN 'Elite'
            WHEN lifetime_payout > 24999 THEN 'Platinum'
            WHEN lifetime_payout > 4999 THEN 'Gold'
            ELSE 'Silver'
        END AS elite_tier,
        
        -- Previous Level logic
        CASE
            WHEN m1_earning > 0 THEN 'M1 Active'
            WHEN m2_earning > 0 THEN 'M2 Active'
            WHEN m3_earning > 0 THEN 'M3 Active'
            ELSE 'Re-activation'
        END AS previous_level,
        
        -- Current Level logic
        CASE
            WHEN m0_sales > 0 THEN 'Sales Active'
            WHEN m0_leads > 0 THEN 'Leads Active'
            ELSE 'Inactive'
        END AS current_level
    FROM gp_rolling_metrics
)
-- Step 8: The Final Aggregation
SELECT 
    reporting_month,
    elite_tier,
    previous_level,
    current_level,
    COUNT(DISTINCT gpuid) AS gp_count,
    SUM(m0_earning) AS total_payout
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

GRANT SELECT ON gromo_warehouse.temp_table1 TO metabase;