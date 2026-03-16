# Credit Bureau Tables

**Database:** `gromo_warehouse` | **Engine:** Amazon Redshift
**Source:** Equifax Bureau via Airbyte CDC from MySQL
**Last Updated:** March 2026

---

## Overview

These three tables form the **credit bureau data hierarchy**. All data originates from Equifax credit bureau pulls and is replicated via Airbyte CDC from MySQL into Redshift.

```
Level 1:  user_credit_details     — One row per bureau pull per user (the spine)
              │
Level 2:  ├── account_details     — One row per credit account within a pull
              │
          └── enquiry_history     — One row per credit enquiry within a pull
```

> ⚠️ **Critical Pattern:** Any user-level aggregation must first filter to the **latest pull per `customer_uuid`** (using `MAX(id)` or `ROW_NUMBER()` on `created_at`), then aggregate within that pull. Otherwise, accounts and enquiries will be multiply-counted across monthly pulls.

---

## Table Index

| Table | Grain | Rows (approx.) | Columns |
|---|---|---|---|
| [user_credit_details](#table-user_credit_details) | One row per bureau pull per user | ~millions | 28 |
| [account_details](#table-account_details) | One row per credit account within a bureau pull | ~156,002,178 | 47 |
| [enquiry_history](#table-enquiry_history) | One row per credit enquiry within a bureau pull | ~18,197,452 | 17 |

---

## Cross-References to Other Groups

| Related Table | Group | Join Condition |
|---|---|---|
| `customers` | Users & Customers | `customers.customeruuid = user_credit_details.customer_uuid` |
| `overall_lead_info` | (Not yet documented) | via `user_credit_details.mobile_number` |

---

---

# Table: user_credit_details

**Full path:** `gromo_warehouse.user_credit_details`

## Purpose

This is the central identity and credit data table. It stores one record per credit bureau (Equifax) pull per user. It acts as the spine of the credit data model — all credit-related tables (`credit_summary`, `account_details`, `enquiry_history`) join back to this table via the `id` column (referenced externally as `ucd_id`).

---

## What One Row Represents

**One row = one credit bureau pull for one user at one point in time.**

The user is identified by `customer_uuid`. Each pull creates a new `id`, which becomes the `ucd_id` foreign key used in all related tables. A user can have multiple rows — one per pull — but pulls happen at most monthly, triggered by the user logging in the following month.

> ⚠️ **ANALYST WARNING — DUPLICATE PULL RISK:** Any query that does not filter to the latest pull per `customer_uuid` will double-count users and may surface stale credit data. Always identify the most recent pull before aggregating at the user level. Use `expired_at` or `created_at` to determine recency.

---

## Join Relationships

| Related Table | Join Condition | Notes |
|---|---|---|
| `gromo_warehouse.credit_summary` | `credit_summary.ucd_id = user_credit_details.id` | ⚠️ Not yet documented |
| `gromo_warehouse.account_details` | `account_details.ucd_id = user_credit_details.id` | ✅ Documented below |
| `gromo_warehouse.enquiry_history` | `enquiry_history.ucd_id = user_credit_details.id` | ✅ Documented below |
| `gromo_warehouse.customers` | `customers.customeruuid = user_credit_details.customer_uuid` | ✅ Documented in Users & Customers group |
| `gromo_warehouse.overall_lead_info` | Joined in practice via `overall_lead_info.customer_mobile_number = user_credit_details.mobile_number` | ⚠️ Not yet documented |

---

## Column Reference

### Identity & Keys

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `id` | bigint | YES | **Primary key.** Unique identifier for each credit bureau pull record. This is the value referred to as `ucd_id` in all related tables (`credit_summary`, `account_details`, `enquiry_history`). Do not confuse with `customer_uuid` — one user can have many `id` values, one per pull. |
| `customer_uuid` | varchar | YES | Unique identifier for the user in the source system. This is the user-level key — one user maps to one `customer_uuid` but can have many `id` rows over time. Joins to `customers.customeruuid`. |
| `credit_log_id` | bigint | YES | Identifier for the specific credit report log entry in the bureau system. Represents the bureau-side reference for this pull. |
| `pan` | varchar | YES | Permanent Account Number — the unique tax identifier issued by the Indian Income Tax Department. Used as a key identifier for credit bureau lookups. May be empty string in some rows. |

---

### Personal Demographics

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `first_name` | varchar | YES | User's first name as returned by the bureau. |
| `middle_name` | varchar | YES | User's middle name as returned by the bureau. May be empty string. |
| `last_name` | varchar | YES | User's last name as returned by the bureau. May be empty string in some rows. |
| `gender` | varchar | YES | User's gender as returned by the bureau (e.g., `Male`, `Female`). |
| `date_of_birth` | timestamp | YES | User's date of birth. Stored as a timestamp — time component is always midnight and should be ignored. Use date part only. |
| `age` | bigint | YES | User's age in years at the time of the bureau pull, calculated from `date_of_birth`. |
| `martial_status` | varchar | YES | User's marital status as returned by the bureau. ⚠️ Mostly empty in practice — reliability unconfirmed. Verify whether `customers` table carries this field before relying on it here. |
| `occupation` | varchar | YES | User's occupation as reported to the bureau (e.g., `SALARIED`, `SELF EMPLOYED`). May be empty string. |

---

### Contact Information

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `mobile_number` | varchar | YES | User's registered mobile phone number. Used in practice to join to `overall_lead_info.customer_mobile_number`. Note: some values include country code prefix (e.g., `919...`) and some do not — normalise before joining. |
| `email_address` | varchar | YES | User's registered email address as returned by the bureau. May be empty string. |

---

### Address

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `address` | varchar | YES | Full street address as returned by the bureau. Quality varies — some entries are well-structured, others are freeform concatenated strings. |
| `address_type` | varchar | YES | ⚠️ **Do not use.** Always empty string in practice. The type of address was not captured from the bureau. |
| `city` | varchar | YES | ⚠️ **Do not use.** Unreliable/garbage in this table — always empty in practice. Use the `customers` table (joined via `customer_uuid = customeruuid`) for accurate city data. |
| `district` | varchar | YES | ⚠️ **Do not use.** Unreliable/garbage in this table — always empty in practice. Use the `customers` table for accurate district data. |
| `state` | varchar | YES | State from the bureau pull. Appears reliably populated in practice (e.g., `Maharashtra`, `Uttar Pradesh`). |
| `postal` | bigint | YES | PIN code from the bureau pull. Stored as bigint — pad with leading zeros if formatting as a 6-digit PIN. |

---

### Credit Data

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `credit_score` | bigint | YES | Credit score as calculated by Equifax at the time of this pull. **Three distinct states:** (1) Positive integer = actual bureau score. (2) `-1` = user is new to credit and has no credit history. (3) `NULL` = credit score was not available for this pull. Always handle all three cases explicitly. A filter for creditworthy users should use `credit_score > 0`, not just `credit_score IS NOT NULL`. |
| `source` | varchar | YES | Source of the credit bureau data. Always `equifax` in observed data. |

---

### Income (Bureau-Reported)

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `total_income` | bigint | YES | **Monthly income in rupees as reported by Equifax.** Despite the name, confirmed to represent monthly (not annual) income based on distribution analysis (median ≈ ₹33,697). ⚠️ **Significant data quality issues:** contains garbage values including `1`, negative numbers, and `2,147,483,647` (INT_MAX overflow from source). Recommended sanity filter before use: `total_income BETWEEN 1000 AND 10000000`. Approximately 29,000 rows fall below ₹1,000 and should be treated as unreliable. |
| `monthly_income` | bigint | YES | ⚠️ **Do not use.** Also bureau-sourced monthly income, but is `NULL` in virtually all rows. Likely deprecated or broken in the ingestion pipeline. Use `total_income` instead (with the sanity filter noted above). |
| `monthly_expense` | bigint | YES | ⚠️ **Reliability unknown.** User's stated monthly expenses as sourced from the bureau. Always `NULL` in observed sample data. Do not rely on this field without further investigation. |

---

### Record Lifecycle

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `created_at` | timestamp | YES | Timestamp when this bureau pull record was first created in the source system. |
| `updated_at` | timestamp | YES | Timestamp when this bureau pull record was last updated in the source system. |
| `expired_at` | timestamp | YES | Timestamp when this credit data record is considered expired and a fresh pull will be triggered on the user's next login. Use this (or `created_at`) to identify the most recent active pull per `customer_uuid`. |
| `is_deleted` | bigint | YES | ⚠️ **Do not use.** Exists in schema but is irrelevant for analysis. Values observed are `1` and `NULL` only — semantics are unclear and this field is not used in any confirmed analytical context. |

---

### CDC & Pipeline Metadata (Do Not Use for Analysis)

These columns are infrastructure metadata injected by Airbyte and the CDC pipeline. They are not meaningful for business analysis.

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `_airbyte_raw_id` | varchar(36) | NO | Airbyte-generated unique ID for the raw sync record. |
| `_airbyte_extracted_at` | timestamp with time zone | NO | Timestamp when Airbyte extracted this record from the source. |
| `_airbyte_meta` | super | NO | JSON metadata from the Airbyte sync process (e.g., change tracking). |
| `_ab_cdc_updated_at` | varchar | YES | CDC timestamp of the last update to this record in the MySQL source. |
| `_ab_cdc_deleted_at` | varchar | YES | CDC timestamp of when this record was deleted in the MySQL source. |
| `_ab_cdc_log_file` | varchar | YES | Name of the MySQL binary log file associated with this CDC event (e.g., `mysql-bin-changelog.245845`). |
| `_ab_cdc_log_pos` | numeric | YES | Position within the MySQL binary log file for this CDC event. |
| `_ab_cdc_cursor` | bigint | YES | Cursor value used by Airbyte to track incremental sync position. |

---

## Known Data Quality Issues

| Issue | Column(s) Affected | Recommended Handling |
|---|---|---|
| Multiple rows per user — only latest pull is current | All columns | Always identify latest pull per `customer_uuid` using `expired_at` or `created_at` before user-level aggregation |
| Three-state credit score including sentinel `-1` | `credit_score` | Explicitly handle `> 0`, `= -1`, and `IS NULL` as separate cases |
| Income field has garbage values (negatives, INT_MAX, placeholder `1`) | `total_income` | Apply filter `total_income BETWEEN 1000 AND 10000000` before use |
| Address sub-fields are empty/garbage | `city`, `district`, `address_type` | Use `customers` table instead |
| `monthly_income` is effectively unused | `monthly_income` | Do not use — use `total_income` with sanity filter |
| `is_deleted` semantics are unclear | `is_deleted` | Do not use |
| `mobile_number` has inconsistent country code formatting | `mobile_number` | Normalise (strip leading `91`) before joining to other tables |
| `total_income` column name is misleading | `total_income` | Document and communicate clearly — it is monthly income despite the name |

---

## Example Queries

### 1. Get the most recent credit bureau pull for each user

```sql
SELECT *
FROM (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY customer_uuid
            ORDER BY created_at DESC
        ) AS rn
    FROM gromo_warehouse.user_credit_details
)
WHERE rn = 1;
```

### 2. Distribution of active (non-expired, non-new-to-credit) credit scores

```sql
SELECT
    CASE
        WHEN credit_score BETWEEN 300 AND 579  THEN '300–579 (Poor)'
        WHEN credit_score BETWEEN 580 AND 669  THEN '580–669 (Fair)'
        WHEN credit_score BETWEEN 670 AND 739  THEN '670–739 (Good)'
        WHEN credit_score BETWEEN 740 AND 799  THEN '740–799 (Very Good)'
        WHEN credit_score >= 800               THEN '800+ (Excellent)'
    END AS score_band,
    COUNT(*) AS num_users
FROM (
    SELECT *,
        ROW_NUMBER() OVER (
            PARTITION BY customer_uuid
            ORDER BY created_at DESC
        ) AS rn
    FROM gromo_warehouse.user_credit_details
    WHERE credit_score > 0  -- excludes -1 (new to credit) and NULL (unavailable)
)
WHERE rn = 1
GROUP BY 1
ORDER BY 1;
```

### 3. Join latest credit pull to customer profile

```sql
SELECT
    c.primaryphonenumber,
    c.communicationaddress,
    ucd.credit_score,
    ucd.total_income,
    ucd.occupation,
    ucd.state,
    ucd.created_at AS last_bureau_pull_date
FROM (
    SELECT *,
        ROW_NUMBER() OVER (
            PARTITION BY customer_uuid
            ORDER BY created_at DESC
        ) AS rn
    FROM gromo_warehouse.user_credit_details
) ucd
JOIN gromo_warehouse.customers c
    ON c.customeruuid = ucd.customer_uuid
WHERE ucd.rn = 1
  AND ucd.credit_score > 0
  AND ucd.total_income BETWEEN 1000 AND 10000000;
```

---

---

# Table: account_details

**Full path:** `gromo_warehouse.account_details`
**Total Rows:** ~156,002,178 | **Total Columns:** 47

## Overview

The `account_details` table stores individual credit account lines as reported by the Equifax credit bureau. Each row represents a single credit account (e.g., a loan, credit card, or overdraft facility) that appears on a user's bureau report for a given bureau pull.

This table sits one level below `user_credit_details`, which records the bureau pull itself. The full data hierarchy is:

| Level | Table | Meaning |
|---|---|---|
| 1 | `customers` | One row per registered user (identified by `customer_uuid`) |
| 2 | `user_credit_details` | One row per bureau pull per user — each monthly pull creates a new row |
| 3 | `account_details` ◀ this table | One row per credit account within a bureau pull. A user with 5 accounts will have 5 rows per pull. |

> ⚠️ **Critical:** Any user-level aggregation must first aggregate within `account_details` by `ucd_id`, then also filter to the latest pull per `customer_uuid` in `user_credit_details` — otherwise accounts will be multiply-counted across monthly pulls.

---

## Primary Key & Join Relationships

### Primary Key

| Column | Notes |
|---|---|
| `id` | Unique identifier for each account line row. This is `account_details.id` — it is **NOT** the same as `user_credit_details.id` (= `ucd_id`). Do not confuse the two in joins. |

### Foreign Key

| Column | References |
|---|---|
| `ucd_id` | `user_credit_details.id` — links each account line to the bureau pull it belongs to. |

### Related Tables

| Table | Join Condition | Status |
|---|---|---|
| `user_credit_details` | `account_details.ucd_id = user_credit_details.id` | ✅ Documented |
| `customers` | `user_credit_details.customer_uuid = customers.customeruuid` | ✅ Documented |
| `credit_summary` | `credit_summary.ucd_id = user_credit_details.id` | ⚠️ Not yet documented |
| `enquiry_history` | `enquiry_history.ucd_id = user_credit_details.id` | ✅ Documented |
| `overall_lead_info` | via `user_credit_details.mobile_number` | ⚠️ Not yet documented |

---

## Column Reference

### Identity & Account Info

| Column | Type | Description | Notes / Warnings |
|---|---|---|---|
| `id` | bigint | Primary key. Unique identifier for this account line row. | Distinct from `user_credit_details.id` |
| `ucd_id` | bigint | Foreign key to `user_credit_details.id`. Links this account line to the bureau pull it belongs to. | Group key for per-user aggregation |
| `account_number` | varchar | Masked account number as reported by the bureau (e.g., `XXXX4951`). | Masked — not usable for exact matching |
| `account_type` | varchar | Type of credit account as classified by the bureau. | e.g. `Auto Loan`, `Personal Loan`, `Credit Card`, `Business Loan`, `Overdraft` |
| `account_status` | varchar | Current repayment status as reported by the bureau. | See Reference Value Lists section below for full value list |
| `institution` | varchar | Name of the lending institution that issued this account. | Use `COUNT(DISTINCT institution)` for unique lender count |
| `ownership_type` | varchar | The user's relationship to this account. | Values: `Individual`, `Joint Account`, `Guarantor`, `Authorized User`, `Consumer Debt` |
| `is_open` | bigint | Whether the account is currently active. `1` = open, `0` = closed. | Use `SUM` or `MAX` for open account counts |
| `asset_classification` | varchar | RBI asset quality classification. | Values: `Standard`, `Sub-standard`, `Doubtful`, `Loss`, `Special Mention Account`, empty string |
| `suit_filed_status` | varchar | Legal and resolution status of this account. | ⚠️ See Reference Value Lists section below. Value `"^"` is garbage — exclude. |

### Financial Amounts

| Column | Type | Description | Notes / Warnings |
|---|---|---|---|
| `balance` | bigint | Current outstanding balance on this account in rupees. | |
| `sanction_amount` | bigint | Original credit amount sanctioned on this account in rupees. Populated for ~96.6% of rows. | ⚠️ Use `COALESCE(sanction_amount, high_credit_amount)` — see note below |
| `high_credit_amount` | bigint | Highest credit amount ever recorded on this account in rupees. Populated for ~3.3% of rows where `sanction_amount` is NULL. | ⚠️ Mutually exclusive with `sanction_amount` — never both populated simultaneously. Use `COALESCE`. |
| `credit_limit` | bigint | The credit limit on this account in rupees. | Relevant for revolving credit (credit cards). NULL for most loan accounts. |
| `past_due_amount` | bigint | Amount currently past due on this account in rupees. | |
| `write_off_amount` | bigint | Amount written off on this account in rupees. | NULL when no write-off has occurred |
| `installment_amount` | bigint | Monthly EMI / instalment amount in rupees. | NULL when not reported by bureau |
| `last_payment_amount` | bigint | Amount of the most recent payment made on this account in rupees. | NULL when not reported |
| `collateral_value` | bigint | Value of the collateral backing this account in rupees. | NULL when account is unsecured |

> **`sanction_amount` vs `high_credit_amount`:** These are mutually exclusive — the bureau populates one or the other depending on account type and reporting institution, never both. Use `COALESCE(sanction_amount, high_credit_amount)` whenever you need the original credit amount. 153,250 rows (~0.1%) have both as NULL — handle NULLs explicitly.

### Loan Terms

| Column | Type | Description | Notes / Warnings |
|---|---|---|---|
| `interest_rate` | bigint | Annual interest rate as reported by the bureau. Whole number percentage. | NULL when not reported |
| `repayment_tenure` | bigint | Original repayment tenure of this account in months. | NULL when not reported |
| `term_frequency` | varchar | Repayment frequency as reported by the bureau. | Values: `Monthly`, `On-Demand`, empty string when not reported |
| `collateral_type` | varchar | Type of collateral backing this account. | Values: `Property`, `Others`, empty string when unsecured |

### Delinquency — DPD Columns

> ⚠️ **DPD = Days Past Due as reported by Equifax.** Known data quality issue: the bureau occasionally sends corrupt or implausible values (e.g., `32,246` DPD = ~88 years). This is a bureau-side issue — do **NOT** apply a sanity cap. Be aware of this when interpreting aggregation results that seem unexpectedly high.

| Column | Type | Description |
|---|---|---|
| `dpd_1m` | bigint | Days past due in the last 1 month. ⚠️ Corrupt values possible — bureau issue. |
| `dpd_2m` | bigint | Days past due over the last 2 months. ⚠️ Same caveat. |
| `dpd_3m` | bigint | Days past due over the last 3 months. ⚠️ Same caveat. |
| `dpd_6m` | bigint | Days past due over the last 6 months. **⚠️ Column exists but is 0% populated (completely empty across all 159M rows — confirmed March 2026). Do NOT use in analysis.** |
| `dpd_9m` | bigint | Days past due over the last 9 months. ⚠️ Same caveat. |
| `dpd_12m` | bigint | Days past due over the last 12 months. ⚠️ Same caveat. |
| `dpd_18m` | bigint | Days past due over the last 18 months. ⚠️ Same caveat. |
| `dpd_24m` | bigint | Days past due over the last 24 months. ⚠️ Same caveat. |
| `dpd_30m` | bigint | Days past due over the last 30 months. ⚠️ Same caveat. |
| `dpd_36m` | bigint | Days past due over the last 36 months. ⚠️ Same caveat. |

### Risk & Litigation Counters

> ⚠️ **All three counter fields below are broken — they are always `0` across all 156 million rows. Do not use them.** Use `suit_filed_status` instead.

| Column | Type | Description | Notes / Warnings |
|---|---|---|---|
| `no_of_times_suit_filed` | bigint | Intended to count legal suits filed on this account. | ⚠️ **DO NOT USE** — always `0`. Use `suit_filed_status`. |
| `no_of_times_willful_default` | bigint | Intended to count willful defaults on this account. | ⚠️ **DO NOT USE** — always `0`. Use `suit_filed_status`. |
| `no_of_times_settled` | bigint | Intended to count times this account has been settled. | ⚠️ **DO NOT USE** — always `0`. Use `suit_filed_status`. |

### Date Columns

> ⚠️ **`date_closed` and `last_payment_date` use empty string (`""`) instead of NULL when the value is not available.** Filtering with `IS NOT NULL` alone will NOT exclude missing values. Always use both conditions: `column IS NOT NULL AND column != ''`

| Column | Type | Description | Notes / Warnings |
|---|---|---|---|
| `date_opened` | varchar | Date the account was opened. Time component is always midnight — use date part only. | |
| `date_closed` | varchar | Date the account was closed. | ⚠️ Empty string when open. Filter: `IS NOT NULL AND != ''` |
| `date_reported` | varchar | Date up to which this account's data was last reported by the institution to the bureau. | |
| `last_payment_date` | varchar | Date of the last payment made on this account. | ⚠️ Empty string when unavailable. Filter: `IS NOT NULL AND != ''` |
| `created_at` | timestamp | Timestamp when this record was created in the source MySQL database. | Not for analysis |
| `updated_at` | timestamp | Timestamp when this record was last updated in the source MySQL database. | Not for analysis |

### Airbyte / CDC Metadata

These columns are internal Airbyte and CDC pipeline fields — not intended for analysis.

| Column | Type | Purpose |
|---|---|---|
| `_airbyte_raw_id` | varchar | Airbyte internal sync record ID |
| `_airbyte_extracted_at` | timestamp | Timestamp when Airbyte extracted this record |
| `_airbyte_meta` | varchar | Airbyte sync metadata JSON (e.g., change tracking) |
| `_ab_cdc_updated_at` | timestamp | CDC last update timestamp from source MySQL |
| `_ab_cdc_deleted_at` | varchar | CDC deletion timestamp. Empty string when not deleted. |
| `_ab_cdc_log_file` | varchar | CDC source binlog file name |
| `_ab_cdc_log_pos` | bigint | CDC position within source binlog file |
| `_ab_cdc_cursor` | bigint | Airbyte CDC cursor value for incremental sync tracking |

---

## Reference Value Lists

### `account_status` Values

| Value | Meaning |
|---|---|
| `Current Account` | Account is active and payments are up to date |
| `Closed Account` | Account has been fully closed |
| `Standard` | Account is performing — no delinquency (RBI classification) |
| `Special Mention Account` | Early warning — minor delinquency, watch category (RBI) |
| `Sub-standard` | Non-performing for less than 12 months (RBI) |
| `Doubtful` | Non-performing for more than 12 months (RBI) |
| `Loss` | Account identified as loss but not yet written off (RBI) |
| `1-29 days past due` | Overdue between 1 and 29 days |
| `30-59 days past due` | Overdue between 30 and 59 days |
| `60-89 days past due` | Overdue between 60 and 89 days |
| `90-119 days past due` | Overdue between 90 and 119 days |
| `120-149 days past due` | Overdue between 120 and 149 days |
| `150-179 days past due` | Overdue between 150 and 179 days |
| `180+ days past due` | Overdue 180 or more days |
| `720+ days past due` | Overdue 720 or more days (severe delinquency) |
| `Settled` | Account settled — typically for less than the full amount owed |
| `Post Write Off Settled` | Account settled after having been written off |
| `Charge Off/Written Off` | Account written off by the lender |
| `Suit Filed` | Legal suit filed against the borrower |

### `suit_filed_status` Values

| Value | Row Count (approx.) | Meaning |
|---|---|---|
| `""` (empty string) | 155,843,935 | No legal action or special status — the vast majority of accounts |
| `Suit Filed` | 127,666 | Active legal suit filed against the borrower on this account |
| `Willful Default` | 19,711 | Borrower has been classified as a willful defaulter |
| `Suit Filed-Willful Default` | 8,484 | Legal suit filed AND classified as willful default |
| `Settled` | 1,790 | Account has been settled (resolution status) |
| `Restructured Loan` | 71 | Loan terms have been restructured |
| `Post Written Off Settled` | 462 | Account settled after being written off |
| `Written Off` | 47 | Account written off by the lender |
| `"^"` | 12 | ⚠️ Garbage value — exclude from all analysis |

---

## Known Data Quality Issues

| Issue | Affected Columns | Recommended Handling |
|---|---|---|
| DPD values can be corrupt or implausible (bureau-side issue) | All `dpd_*` columns | Do NOT apply a sanity cap. Validate when results seem unexpectedly high. |
| Three counter fields always contain `0` — broken, never populated | `no_of_times_suit_filed`, `no_of_times_willful_default`, `no_of_times_settled` | Do not use any of these. Use `suit_filed_status` instead. |
| Empty string used instead of NULL when date is unavailable | `last_payment_date`, `date_closed` | Always filter: `column IS NOT NULL AND column != ''` |
| Garbage value `"^"` present in `suit_filed_status` | `suit_filed_status` | Exclude: `WHERE suit_filed_status != '^'` |
| `sanction_amount` and `high_credit_amount` are mutually exclusive bureau variants | `sanction_amount`, `high_credit_amount` | Use `COALESCE(sanction_amount, high_credit_amount)`. 153,250 rows have both as NULL. |

---

## Example Queries

### 1. Count open accounts and unique lenders per bureau pull

```sql
SELECT
    ucd.id                                           AS ucd_id,
    ucd.customer_uuid,
    COUNT(ad.id)                                     AS total_accounts,
    SUM(CASE WHEN ad.is_open = 1 THEN 1 ELSE 0 END) AS open_accounts,
    COUNT(DISTINCT ad.institution)                   AS unique_lenders
FROM gromo_warehouse.user_credit_details  ucd
JOIN gromo_warehouse.account_details      ad  ON ad.ucd_id = ucd.id
GROUP BY ucd.id, ucd.customer_uuid;
```

### 2. Worst delinquency and total exposure on a user's latest pull

Filter to the latest bureau pull per customer before aggregating. Uses `COALESCE` for the original credit amount.

```sql
WITH latest_pull AS (
    SELECT customer_uuid,
           MAX(id) AS latest_ucd_id   -- latest pull per customer
    FROM gromo_warehouse.user_credit_details
    GROUP BY customer_uuid
)
SELECT
    lp.customer_uuid,
    MAX(ad.dpd_1m)                                            AS worst_dpd_1m,
    SUM(ad.balance)                                           AS total_balance,
    SUM(COALESCE(ad.sanction_amount, ad.high_credit_amount))  AS total_sanctioned
FROM latest_pull  lp
JOIN gromo_warehouse.account_details  ad  ON ad.ucd_id = lp.latest_ucd_id
GROUP BY lp.customer_uuid;
```

### 3. Accounts with active legal action

Use `suit_filed_status` — do not use the broken counter fields. Exclude the garbage `"^"` value.

```sql
SELECT
    ad.ucd_id,
    ad.institution,
    ad.account_type,
    ad.balance,
    ad.suit_filed_status
FROM gromo_warehouse.account_details  ad
WHERE ad.suit_filed_status IN (
    'Suit Filed',
    'Suit Filed-Willful Default',
    'Willful Default'
)
  AND ad.suit_filed_status != '^';   -- exclude garbage value
```

---

## Common Analyst Mistakes

| ❌ Mistake | ✅ Correct Approach |
|---|---|
| Aggregating `account_details` without filtering to the latest bureau pull — counts accounts multiple times across monthly pulls | Always join with `user_credit_details` and filter to `MAX(id)` per `customer_uuid` before aggregating |
| Using `sanction_amount` alone and missing Business Loan accounts where `high_credit_amount` is populated instead | Always use `COALESCE(sanction_amount, high_credit_amount)` for original credit amount |
| Using `no_of_times_suit_filed`, `no_of_times_willful_default`, or `no_of_times_settled` — all always `0` | Use `suit_filed_status` for legal and default status |
| Filtering `last_payment_date IS NOT NULL` — misses rows where it is empty string | Filter: `last_payment_date IS NOT NULL AND last_payment_date != ''` |
| Treating `dpd_*` values in the thousands as valid — may be corrupt bureau data | No sanity cap — but flag anomalous results and validate when aggregations look unexpectedly high |
| Including `suit_filed_status = '^'` in analysis | Always exclude: `WHERE suit_filed_status != '^'` |

---

---

# Table: enquiry_history

**Full path:** `gromo_warehouse.enquiry_history`
**Total Rows:** ~18,197,452 | **Total Columns:** 17

## Overview

The `enquiry_history` table stores individual credit enquiries as reported by the Equifax credit bureau. Each row represents a single instance of a lender pulling a user's bureau report on a specific date, as it appeared on a given bureau pull.

This table sits at the same level as `account_details` — one level below `user_credit_details`. The full data hierarchy is:

| Level | Table | Meaning |
|---|---|---|
| 1 | `customers` | One row per registered user (identified by `customer_uuid`) |
| 2 | `user_credit_details` | One row per bureau pull per user — each monthly pull creates a new row |
| 3 | `enquiry_history` ◀ this table | One row per credit enquiry within a bureau pull. A user with 8 enquiries on their report will have 8 rows per pull. |

> ⚠️ **Critical:** Like `account_details`, any user-level aggregation must first aggregate within `enquiry_history` by `ucd_id`, then also filter to the latest pull per `customer_uuid` in `user_credit_details` — otherwise enquiries will be multiply-counted across monthly pulls.

---

## Primary Key & Join Relationships

### Primary Key

| Column | Notes |
|---|---|
| `id` | Unique identifier for each enquiry row. |

### Foreign Key

| Column | References |
|---|---|
| `ucd_id` | `user_credit_details.id` — links each enquiry to the bureau pull it belongs to. |

### Related Tables

| Table | Join Condition | Status |
|---|---|---|
| `user_credit_details` | `enquiry_history.ucd_id = user_credit_details.id` | ✅ Documented |
| `account_details` | via `ucd_id` → `user_credit_details.id` | ✅ Documented |
| `customers` | via `user_credit_details.customer_uuid = customers.customeruuid` | ✅ Documented |
| `credit_summary` | `credit_summary.ucd_id = user_credit_details.id` | ⚠️ Not yet documented |
| `overall_lead_info` | via `user_credit_details.mobile_number` | ⚠️ Not yet documented |

---

## Column Reference

### Identity & Enquiry Info

| Column | Type | Description | Notes / Warnings |
|---|---|---|---|
| `id` | bigint | Primary key. Unique identifier for this enquiry row. | |
| `ucd_id` | bigint | Foreign key to `user_credit_details.id`. Links this enquiry to the bureau pull it belongs to. | Group key for per-user aggregation |
| `enquiry_institution` | varchar | Name of the institution (lender) that pulled the bureau report. | e.g., `HDFC Bank Limited`, `Bhanix Finance And Investment Limited` |
| `enquiry_purpose` | varchar | Numeric code indicating the purpose of the enquiry. | ⚠️ **NEEDS CLARIFICATION:** Mapping not yet available. Values seen: `00`, `02`, `03`, `05`, `06`, `10`, `51`, `0E`. Do not use until mapping is confirmed. |
| `enquiry_amount` | varchar | The loan/credit amount the lender was enquiring about, in rupees. Stored as varchar. | ⚠️ See Known Data Quality Issues — must cast explicitly before aggregating. 33.9% of rows are NULL. |

### Date & Time Columns

> `enquiry_date` and `enquiry_time` are stored separately and must be combined for full datetime precision. Both fields are clean and consistent across all 18.2M rows — no NULLs, no anomalies.

| Column | Type | Description | Notes / Warnings |
|---|---|---|---|
| `enquiry_date` | timestamp | Date the enquiry was made. Time component is always midnight — use date part only. | Combine with `enquiry_time` for full datetime |
| `enquiry_time` | varchar | Time the enquiry was made. Always stored in `HH:MM` format. No NULLs, no empty strings, no format anomalies across all rows. | Combine with `enquiry_date` for full datetime |
| `created_at` | timestamp | Timestamp when this record was created in the source MySQL database. | Not for analysis |
| `updated_at` | timestamp | Timestamp when this record was last updated in the source MySQL database. | Not for analysis |

> **Combining date and time:** Use `(enquiry_date::date)::varchar || ' ' || enquiry_time` to construct the full enquiry datetime as a string, or handle separately depending on the use case.

### Airbyte / CDC Metadata

These columns are internal Airbyte and CDC pipeline fields — not intended for analysis.

| Column | Type | Purpose |
|---|---|---|
| `_airbyte_raw_id` | varchar | Airbyte internal sync record ID |
| `_airbyte_extracted_at` | timestamp | Timestamp when Airbyte extracted this record |
| `_airbyte_meta` | super | Airbyte sync metadata JSON (e.g., change tracking) |
| `_ab_cdc_updated_at` | varchar | CDC last update timestamp from source MySQL |
| `_ab_cdc_deleted_at` | varchar | CDC deletion timestamp. Empty string when not deleted. |
| `_ab_cdc_log_file` | varchar | CDC source binlog file name |
| `_ab_cdc_log_pos` | numeric | CDC position within source binlog file |
| `_ab_cdc_cursor` | bigint | Airbyte CDC cursor value for incremental sync tracking |

---

## enquiry_purpose Code Reference

⚠️ **Mapping not yet confirmed.** The following codes have been observed in the data but their meanings have not been verified. Do not use this column in analysis until the mapping is documented.

| Code | Meaning |
|---|---|
| `00` | ⚠️ Unknown |
| `02` | ⚠️ Unknown |
| `03` | ⚠️ Unknown |
| `05` | ⚠️ Unknown |
| `06` | ⚠️ Unknown |
| `10` | ⚠️ Unknown |
| `51` | ⚠️ Unknown |
| `0E` | ⚠️ Unknown |

---

## Known Data Quality Issues

| Issue | Affected Column | Recommended Handling |
|---|---|---|
| `enquiry_amount` is varchar, not numeric — raw aggregation will fail | `enquiry_amount` | Always cast explicitly before aggregating. See pattern below. |
| 81 rows contain non-numeric values in `enquiry_amount` | `enquiry_amount` | Bureau-side data quality issue. Exclude non-numeric rows using regex before casting. |
| Negative values exist in `enquiry_amount` (min: -1,952,734,592) | `enquiry_amount` | Likely integer overflow from corrupt bureau data — same class of issue as DPD in `account_details`. Be aware when aggregating. |
| 33.9% of rows (6,167,482) have `enquiry_amount` as NULL | `enquiry_amount` | Always handle NULLs explicitly. Exclude with `IS NOT NULL` or use `COALESCE`. |
| `enquiry_purpose` codes have no confirmed mapping | `enquiry_purpose` | Do not use in analysis until mapping is confirmed. |
| CTE named `enquiry_history` in example queries shadows the actual table | — | Avoid naming CTEs after the table they select from. Use an alias like `enq_agg` instead. |

**Safe casting pattern for `enquiry_amount`:**

```sql
-- Exclude NULLs and non-numeric rows before casting
CASE
    WHEN enquiry_amount IS NOT NULL
     AND enquiry_amount ~ '^-?[0-9]+$'
    THEN enquiry_amount::bigint
END AS enquiry_amount_numeric
```

> Note: This pattern will also include negative values. If you want to further exclude negatives (likely corrupt), add `AND enquiry_amount::bigint > 0`.

---

## Example Queries

### 1. Count enquiries and most recent enquiry date per bureau pull

```sql
SELECT
    ucd.id                                                              AS ucd_id,
    ucd.customer_uuid,
    COUNT(eh.id)                                                        AS total_enquiries,
    MAX(eh.enquiry_date)                                                AS most_recent_enquiry_date,
    DATEDIFF(day, MAX(eh.enquiry_date), CURRENT_DATE)                   AS days_since_last_enquiry,
    COUNT(CASE WHEN eh.enquiry_date >= DATEADD(month, -6, CURRENT_DATE)
               THEN 1 END)                                              AS enquiries_last_6m,
    COUNT(CASE WHEN eh.enquiry_date >= DATEADD(month, -12, CURRENT_DATE)
               THEN 1 END)                                              AS enquiries_last_12m
FROM gromo_warehouse.user_credit_details  ucd
JOIN gromo_warehouse.enquiry_history      eh  ON eh.ucd_id = ucd.id
GROUP BY ucd.id, ucd.customer_uuid;
```

### 2. Total and average enquiry amount per bureau pull (with safe casting)

```sql
SELECT
    ucd.id                                                              AS ucd_id,
    ucd.customer_uuid,
    COUNT(eh.id)                                                        AS total_enquiries,
    SUM(CASE
            WHEN eh.enquiry_amount IS NOT NULL
             AND eh.enquiry_amount ~ '^[0-9]+$'
            THEN eh.enquiry_amount::bigint
        END)                                                            AS total_enquiry_amount,
    AVG(CASE
            WHEN eh.enquiry_amount IS NOT NULL
             AND eh.enquiry_amount ~ '^[0-9]+$'
            THEN eh.enquiry_amount::bigint
        END)                                                            AS avg_enquiry_amount,
    MAX(CASE
            WHEN eh.enquiry_amount IS NOT NULL
             AND eh.enquiry_amount ~ '^[0-9]+$'
            THEN eh.enquiry_amount::bigint
        END)                                                            AS max_enquiry_amount
FROM gromo_warehouse.user_credit_details  ucd
JOIN gromo_warehouse.enquiry_history      eh  ON eh.ucd_id = ucd.id
GROUP BY ucd.id, ucd.customer_uuid;
```

### 3. Enquiry activity on a user's latest bureau pull

Filter to the latest pull per customer before aggregating to avoid multiply-counting across monthly pulls.

```sql
WITH latest_pull AS (
    SELECT customer_uuid,
           MAX(id) AS latest_ucd_id
    FROM gromo_warehouse.user_credit_details
    GROUP BY customer_uuid
)
SELECT
    lp.customer_uuid,
    COUNT(eh.id)                                                        AS total_enquiries,
    COUNT(DISTINCT eh.enquiry_institution)                              AS unique_institutions,
    MAX(eh.enquiry_date)                                                AS most_recent_enquiry_date,
    COUNT(CASE WHEN eh.enquiry_date >= DATEADD(month, -3, CURRENT_DATE)
               THEN 1 END)                                              AS enquiries_last_3m
FROM latest_pull  lp
JOIN gromo_warehouse.enquiry_history  eh  ON eh.ucd_id = lp.latest_ucd_id
GROUP BY lp.customer_uuid;
```

---

## Common Analyst Mistakes

| ❌ Mistake | ✅ Correct Approach |
|---|---|
| Aggregating `enquiry_history` without filtering to the latest bureau pull — enquiries get multiply-counted across monthly pulls | Always join with `user_credit_details` and filter to `MAX(id)` per `customer_uuid` first |
| Using `SUM(enquiry_amount)` or `AVG(enquiry_amount)` directly on the varchar column | Always use explicit cast with regex guard: `CASE WHEN enquiry_amount ~ '^[0-9]+$' THEN enquiry_amount::bigint END` |
| Filtering `enquiry_amount IS NOT NULL` and assuming all remaining rows are valid numbers | 81 rows are non-NULL but non-numeric. Always add the regex check. |
| Using `enquiry_purpose` codes in analysis or filters | Mapping is not yet confirmed — do not use until documented |
| Naming a CTE `enquiry_history` inside a query that selects from this table | Use a distinct alias like `enq_agg` to avoid shadowing the source table |
| Using `enquiry_date` alone when full datetime precision is needed | Combine with `enquiry_time` (HH:MM) for full datetime |
