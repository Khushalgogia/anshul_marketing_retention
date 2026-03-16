"""
One-shot script:
  1. Runs the fixed V3 SQL → rebuilds public.retention_dashboard_v3
  2. Runs generate_dashboard.py → rebuilds docs/index.html
"""
import psycopg2
import sys
import os
import subprocess
from datetime import datetime

CONFIG = {
    "host": "redshift-cluster-1.cagh582pjtts.ap-south-1.redshift.amazonaws.com",
    "port": 5439,
    "database": "dev",
    "user": "product_analytics",
    "password": "GroMo@Product@Analytics#1",
    "connect_timeout": 30,
}

SQL_PATH = os.path.join(os.path.dirname(__file__), "../requirements/final_query_v3.md")
BASE_DIR  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DROP_SQL = "DROP TABLE IF EXISTS public.retention_dashboard_v3"

CREATE_SQL = """
CREATE TABLE public.retention_dashboard_v3 AS

WITH pre_summed_payouts AS (
    SELECT
        leadid,
        SUM(amount) AS total_lead_payout
    FROM gromo_warehouse.lead_payout_info
    GROUP BY leadid
),

gp_monthly_activity AS (
    SELECT
        gpuid,
        activity_month,
        SUM(leads_count) AS leads_count,
        SUM(sales_count) AS sales_count,
        SUM(payout_sum)  AS payout_sum
    FROM (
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
    SELECT DISTINCT activity_month AS reporting_month
    FROM gp_monthly_activity
),

gp_first_month AS (
    SELECT
        gpuid,
        MIN(activity_month) AS first_month
    FROM gp_monthly_activity
    GROUP BY gpuid
),

gp_month_matrix AS (
    SELECT
        g.gpuid,
        d.reporting_month
    FROM gp_first_month g
    JOIN date_spine d ON d.reporting_month >= g.first_month
),

gp_rolling_metrics AS (
    SELECT
        m.gpuid,
        m.reporting_month,
        COALESCE(a.leads_count, 0) AS m0_leads,
        COALESCE(a.sales_count, 0) AS m0_sales,
        COALESCE(a.payout_sum,  0) AS m0_earning,
        SUM(COALESCE(a.payout_sum, 0)) OVER (
            PARTITION BY m.gpuid
            ORDER BY m.reporting_month
            ROWS UNBOUNDED PRECEDING
        ) AS lifetime_payout,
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

gp_tier_assigned AS (
    SELECT
        r.gpuid,
        r.reporting_month,
        CASE
            WHEN r.lifetime_payout > 99999 THEN 'Elite'
            WHEN r.lifetime_payout > 24999 THEN 'Platinum'
            WHEN r.lifetime_payout > 4999  THEN 'Gold'
            ELSE 'Silver'
        END AS elite_tier
    FROM gp_rolling_metrics r
),

gp_first_month_in_tier AS (
    SELECT gpuid, elite_tier, MIN(reporting_month) AS first_month_in_tier
    FROM gp_tier_assigned
    GROUP BY gpuid, elite_tier
),

gp_categorized AS (
    SELECT
        r.gpuid,
        r.reporting_month,
        r.m0_earning,
        ta.elite_tier,
        CASE
            WHEN r.reporting_month = ftm.first_month_in_tier
             AND r.m0_sales > 0         THEN 'New GP'
            WHEN r.m1_sales_lag > 0     THEN 'M1 Active'
            WHEN r.m2_sales_lag > 0     THEN 'M2 Active'
            WHEN r.m3_sales_lag > 0     THEN 'M3 Active'
            ELSE                             'Re-activation'
        END AS previous_level,
        CASE
            WHEN r.m0_sales > 0 THEN 'Sales Active'
            WHEN r.m0_leads > 0 THEN 'Leads Active'
            ELSE                     'Inactive'
        END AS current_level
    FROM gp_rolling_metrics r
    JOIN gp_tier_assigned ta
        ON r.gpuid = ta.gpuid AND r.reporting_month = ta.reporting_month
    JOIN gp_first_month_in_tier ftm
        ON r.gpuid = ftm.gpuid AND ta.elite_tier = ftm.elite_tier
)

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
    previous_level
"""

GRANT_SQL = "GRANT SELECT ON public.retention_dashboard_v3 TO metabase"

VERIFY_SQL = """
SELECT current_level, previous_level, SUM(gp_count) AS gp_count
FROM public.retention_dashboard_v3
WHERE reporting_month = '2026-01-01'
  AND elite_tier IN ('Platinum', 'Elite')
GROUP BY 1, 2
ORDER BY 1, 2
"""

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

def main():
    log("Connecting to Redshift...")
    conn = psycopg2.connect(**CONFIG)
    conn.autocommit = True
    cur = conn.cursor()

    log("Step 1/3 — DROP old table...")
    cur.execute(DROP_SQL)
    log("  dropped.")

    log("Step 2/3 — CREATE TABLE public.retention_dashboard_v3 (this may take 5–15 min)...")
    cur.execute(CREATE_SQL)
    log("  created.")

    log("Step 3/3 — GRANT SELECT to metabase...")
    cur.execute(GRANT_SQL)
    log("  granted.")

    log("Verifying Jan 2026 Platinum+ counts...")
    cur.execute(VERIFY_SQL)
    rows = cur.fetchall()
    grand_total = 0
    print(f"\n{'current_level':<15} {'previous_level':<15} {'gp_count':>10}")
    print("-" * 45)
    for r in rows:
        print(f"{str(r[0]):<15} {str(r[1]):<15} {int(r[2]):>10,}")
        grand_total += int(r[2])
    print("-" * 45)
    print(f"{'GRAND TOTAL':<30} {grand_total:>10,}")
    no_m0 = all(r[1] != 'M0 Active' for r in rows)
    print(f"\n✅ No M0 Active: {no_m0}")
    print(f"✅ Grand total ~2141: {1900 < grand_total < 2400} (got {grand_total:,})")

    cur.close()
    conn.close()

    log("\nRunning generate_dashboard.py to rebuild docs/index.html...")
    result = subprocess.run(
        [sys.executable, os.path.join(BASE_DIR, "scripts/generate_dashboard.py")],
        cwd=BASE_DIR,
        env={**os.environ, "REDSHIFT_PASSWORD": "GroMo@Product@Analytics#1"},
        capture_output=True,
        text=True
    )
    if result.returncode == 0:
        log("✅ docs/index.html rebuilt successfully.")
        if result.stdout:
            print(result.stdout)
    else:
        log("❌ generate_dashboard.py failed:")
        print(result.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
