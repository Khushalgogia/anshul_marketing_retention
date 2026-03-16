# Leads, Sales & Products Tables

**Database:** `gromo_warehouse` | **Engine:** Amazon Redshift
**Source:** MongoDB and MySQL (synced to Redshift via Airbyte)
**Last Updated:** March 2026

---

## Overview

These five tables form the **lead funnel and revenue pipeline** — from the moment a customer completes OTP verification through to product conversion and GP payout.

```
temp_lead                lead_info               lead_payout_info
─────────────            ─────────               ────────────────
Customer does OTP  ──▶   Full lead created  ──▶   KPI payout event(s)
(upstream, all            (conversion = sale       (one row per KPI
 OTP completions)          when dateofsale          milestone per lead)
      │                    is populated)
      │                        │
      ▼                        ▼
loan_lead_data            products
──────────────            ────────
Lender API responses      Lookup table to resolve
(one row per lender       productid → product name
 checked per lead)
```

**Key relationships:**
- `temp_lead.mapping_lead_id = lead_info.leadid` (not all temp leads convert to proper leads)
- `lead_payout_info.leadid = lead_info._id` (payout events reference the lead's MongoDB `_id`)
- `lead_info.productid` → join to `products._id` (requires MongoDB OID string extraction)
- `loan_lead_data.lead_id = CAST(temp_lead.id AS VARCHAR)` (lender API responses per temp lead; cast required)

---

## Table Index

| Table | Grain | Source |
|---|---|---|
| [temp_lead](#table-temp_lead) | One row per OTP-verified customer interaction | MySQL via Airbyte CDC |
| [lead_info](#table-lead_info) | One row per lead application | MongoDB |
| [lead_payout_info](#table-lead_payout_info) | One row per KPI payout event per lead | MongoDB |
| [products](#table-products) | One row per financial product (dimension/lookup) | MongoDB |
| [loan_lead_data](#table-loan_lead_data) | One row per lender API response per lead | MySQL via Airbyte CDC |

---

## Cross-References to Other Groups

| Related Table | Group | Join Condition |
|---|---|---|
| `customers` | Users & Customers | `lead_info.customeruuid = customers.customeruuid` |
| `gromo_fintech_users` | Users & Customers | `temp_lead.gp_id = gromo_fintech_users.gpuid` |
| `wallet_transactions` | Wallet & Scratch Card | via `gpuid` (brand payout KPI events create wallet credits) |
| `customers` | Users & Customers | `loan_lead_data.customer_id = customers.customeruuid` (lender responses to customer profile) |

---

## Standard Business Metric Definitions

When querying these tables to build organizational KPIs, universally apply these definitions:

**1. Definition of a "Successful Sale":**
A lead is strictly considered a sale when `dateofsale` is populated.
```sql
dateofsale IS NOT NULL AND dateofsale != ''
```

**2. Definition of a "Direct GP" (Excluding Agencies):**
```sql
(memberid IS NULL OR memberid = '')
```

**3. M0 / Current Month Sales Volume:**
Always use `dateofsale` (not `createdat`) and shift UTC to IST:
```sql
DATE_TRUNC('month', CONVERT_TIMEZONE('UTC', 'Asia/Kolkata', JSON_EXTRACT_PATH_TEXT(dateofsale, '$date')::timestamp))
```

---

---

# Table: temp_lead

**Full path:** `gromo_warehouse.temp_lead`

## Overview

**One row represents:** One temp lead — created the instant a user completes mobile number + OTP verification on the Gromo platform.

**Key characteristics:**
- This table is **upstream of `lead_info`**. A temp lead is created for every user who completes OTP, regardless of whether they go on to fill in full details.
- Not all temp leads become proper leads. A temp lead converts to a `lead_info` record only when the user provides sufficient information.
- Conversely, every `lead_info` record should have a corresponding `temp_lead`.
- The join between the two tables is: `temp_lead.mapping_lead_id = lead_info.leadid`

**Data quality warnings:**
- `product_type` has known dirty values: URL-encoded strings (`Personal%20Loan`), partial/truncated strings (`Per`, `Pers`, `Personal Lo`), junk data (URLs embedded in field), and concatenated duplicates. **Always filter to canonical values in queries.**
- `journey_id = -1` exists in a small number of rows (~34). Treat as dirty data / error.
- Empty string `product_type` (not null) exists in ~14,800 rows. Origin unclear — exclude from analysis.

---

## Columns

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `id` | bigint | YES | Primary key of the temp lead record |
| `gp_id` | varchar | YES | Gromo Partner (agent) ID who the lead is attributed to. Full GP profile is in `gromo_fintech_users`. For agency leads, this holds the **agency owner's GP ID**. |
| `member_id` | varchar | YES | Only populated for **agency leads**. Stores the **sub-agent's own ID** (the individual within the agency who created the lead). ⚠️ **VERIFY against live data** — `temp_lead` docs previously stated this holds the agency's GP ID (matching `gp_id`), but `lead_info` evidence shows it stores the sub-agent's ID instead. Confirm before use. |
| `customer_id` | varchar | YES | Unique identifier for the customer |
| `mapping_lead_id` | varchar | YES | Join key to `lead_info.leadid`. **Empty if the temp lead never converted to a proper lead.** Format appears to be a short alphanumeric code (e.g. `TC-NP3X7`, `KB-UOFO9`) |
| `first_name` | varchar | YES | Customer first name |
| `last_name` | varchar | YES | Customer last name |
| `mobile_number` | varchar | YES | Customer mobile number |
| `pincode` | varchar | YES | Customer pincode. Populated for some product types (notably Credit Card), often empty for loan products |
| `created_at` | timestamp | YES | Timestamp when the temp lead was created. **Use this column for all time-based filtering.** Stored as proper timestamp — filter with e.g. `created_at > '2025-01-01'` |
| `updated_at` | timestamp | YES | Timestamp of the last update to this record |
| `product_type` | varchar | YES | Product category the lead was created for (e.g. `Personal Loan`, `Credit Card`, `Credit Line`, `Business Loan`, `Demat Account`, `Saving Account`). ⚠️ Known data quality issues — always filter to canonical values |
| `product_code` | varchar | YES | Specific lending partner code (e.g. `TATACAPITAL_PL`, `KREDITBEE`, `BAJAJRBL`, `POONAWALLA_FINCORP`). Can be empty if the customer has not yet selected a product |
| `product_type_id` | varchar | YES | Numeric ID corresponding to the product. Can be empty |
| `journey_id` | bigint | YES | Describes the link type the customer used to arrive. `1` = GP shared a link for a specific product (specific journey). `2` = GP shared a generic link (generic journey). `null` = not applicable for this product type. `-1` = ⚠️ likely error, exclude from analysis. **Journey-level analysis is only reliable for loan product types** |
| `lead_status` | varchar | YES | Current status of the temp lead (e.g. `Pending on customer`, `Pending on bank`, `Rejected`). Detailed value mapping to be documented when needed |
| `lead_sub_status` | varchar | YES | Granular breakdown of `lead_status` (e.g. `Loan Offer selected`, `MCP Reject`, `Check Eligibility pending`). Detailed value mapping to be documented when needed |
| `remarks` | varchar | YES | Records product-switching events during the loan journey. Written when a customer fails BRE checks on their originally selected product and is redirected to another. Format: `"Lead updated from [ORIGINAL_PRODUCT] to [NEW_PRODUCT]"`. Empty for leads that did not switch products or non-loan products |
| `loan_extra_fields` | varchar | YES | JSON blob with additional loan application details. Contains fields such as `loanAmount`, `loanTenure`, `currentCity`, `currentState`, `currentPincode`, `currentAddressLine1`, `currentAddressLine2`. Populated for loan product types when customer has provided details |
| `reference_id` | varchar | YES | External reference ID from the lending partner. Empty for most leads; populated once a partner processes the application (e.g. `BFLC0095895641`) |
| `crm_id` | varchar | YES | ⚠️ NEEDS CLARIFICATION: Appears empty across all sampled rows. Possibly a CRM system reference ID |
| `lead_meta_data` | varchar | YES | ⚠️ NEEDS CLARIFICATION: Appears empty across all sampled rows. Possibly a JSON metadata field for additional lead attributes |
| `is_active` | bigint | YES | ⚠️ NEEDS CLARIFICATION: Value is `1` across all sampled rows. Likely a soft-delete flag (`1` = active, `0` = deleted/inactive) |
| `transition_id` | varchar | YES | Not used in business analysis |
| `_ab_cdc_cursor` | bigint | YES | Airbyte replication metadata — not used in business queries |
| `_ab_cdc_log_pos` | numeric | YES | Airbyte replication metadata — not used in business queries |
| `_ab_cdc_log_file` | varchar | YES | Airbyte replication metadata — not used in business queries |
| `_ab_cdc_deleted_at` | varchar | YES | Airbyte replication metadata — not used in business queries |
| `_ab_cdc_updated_at` | varchar | YES | Airbyte replication metadata — not used in business queries |
| `_airbyte_raw_id` | varchar | NO | Airbyte replication metadata — not used in business queries |
| `_airbyte_extracted_at` | timestamptz | NO | Airbyte replication metadata — not used in business queries |
| `_airbyte_meta` | super | NO | Airbyte replication metadata — not used in business queries |

---

## Join Relationships

| Relationship | Join Condition | Notes |
|---|---|---|
| `temp_lead` → `lead_info` | `temp_lead.mapping_lead_id = lead_info.leadid` | Not all temp leads have a matching `lead_info` record. Empty `mapping_lead_id` means the lead never converted |
| `temp_lead` → `gromo_fintech_users` | `temp_lead.gp_id = gromo_fintech_users.gpuid` | For full GP profile details |

---

## Canonical `product_type` Values

Use these values when filtering. Exclude all others as dirty data.

| Canonical Value | Notes |
|---|---|
| `Personal Loan` | |
| `Credit Card` | |
| `Credit Line` | |
| `Business Loan` | |
| `Demat Account` | |
| `Saving Account` | |
| `Home Loan` | |
| `Loan against Securities` | |
| `Investment` | |
| `UPI` | |
| `Instant Deals` | |
| `Secured Credit Card` | |

---

## Example Queries

### 1. Count temp leads created by a specific GP over a time period

```sql
SELECT
    DATE(created_at)       AS activity_date,
    gp_id,
    COUNT(DISTINCT customer_id) AS temp_lead_count
FROM gromo_warehouse.temp_lead
WHERE gp_id = 'GP_ID_HERE'
  AND created_at >= '2025-01-01'
  AND created_at <  '2025-02-01'
  AND product_type IN (
      'Personal Loan', 'Credit Card', 'Credit Line', 'Business Loan',
      'Demat Account', 'Saving Account', 'Home Loan',
      'Loan against Securities', 'Investment', 'UPI',
      'Instant Deals', 'Secured Credit Card'
  )
GROUP BY DATE(created_at), gp_id
ORDER BY activity_date;
```

### 2. Daily temp lead volume by product type (loan products only, clean values)

```sql
SELECT
    DATE(created_at)  AS activity_date,
    product_type,
    journey_id,
    COUNT(DISTINCT customer_id) AS unique_customers,
    COUNT(*)                    AS total_temp_leads
FROM gromo_warehouse.temp_lead
WHERE product_type IN ('Personal Loan', 'Credit Line', 'Business Loan', 'Home Loan', 'Loan against Securities')
  AND journey_id IN (1, 2)   -- exclude -1 (error) and null (not applicable)
  AND created_at >= '2025-01-01'
GROUP BY DATE(created_at), product_type, journey_id
ORDER BY activity_date, product_type, journey_id;
```

### 3. Temp leads joined to lead_info — conversion check

```sql
-- Shows which temp leads converted to proper leads
SELECT
    tl.id                   AS temp_lead_id,
    tl.gp_id,
    tl.customer_id,
    tl.product_type,
    tl.product_code,
    tl.created_at,
    tl.lead_status,
    tl.remarks,
    CASE 
        WHEN tl.mapping_lead_id IS NOT NULL 
         AND tl.mapping_lead_id != '' THEN 'Converted'
        ELSE 'Not Converted'
    END                     AS conversion_status
FROM gromo_warehouse.temp_lead tl
WHERE tl.created_at >= '2025-01-01'
  AND tl.product_type IN ('Personal Loan', 'Credit Line', 'Business Loan')
ORDER BY tl.created_at DESC;
```

---

---

# Table: lead_info

**Full path:** `gromo_warehouse.lead_info`

## Overview

**One row = one lead application.**

A customer (`customeruuid`) can have multiple leads — one per product application. Each lead belongs to exactly one customer. The natural primary key is `leadid`.

A lead is considered a **successful conversion (sale)** when `dateofsale` is non-null and non-empty.

A lead is considered an **agency lead** when `memberid` is non-null and non-empty. Otherwise it is a direct GP lead.

**Agency structure in `lead_info`:**
- `gpuid` = the **agency owner's GP_ID** (the head of the agency)
- `memberid` = the **individual sub-agent's ID** within that agency who created the lead
- One agency owner (`gpuid`) can have **many** sub-agents (many distinct `memberid` values)
- Each sub-agent belongs to **exactly one** agency (one distinct `gpuid` per `memberid`)

---

## Column Reference

| Column | Data Type | Meaning | Notes |
|---|---|---|---|
| `_id` | varchar(50) | MongoDB internal document Object ID. Stored as `{"$oid":"..."}` string. | Not analytically useful. Use `leadid` instead. |
| `leadid` | varchar(50) | **Primary identifier for the lead.** Unique per row. Example: `A2-00RNC` | Use this as the lead's natural key in all queries. |
| `customeruuid` | varchar(50) | UUID of the customer who submitted the lead. Foreign key to `gromo_warehouse.customers`. | A customer can have multiple leads (multiple rows). |
| `gpuid` | varchar(50) | Unique identifier of the Gromo Partner (GP) who owns this lead. Example: `A24D2335` | Use this to filter or group by GP. |
| `memberid` | varchar(100) | The **sub-agent's own ID** within an agency who created this lead. `gpuid` = agency owner's GP_ID; `memberid` = sub-agent's own ID. | NULL or empty string = direct GP lead (no agency). Non-null and non-empty = agency sub-agent created the lead. One agency (`gpuid`) can have many sub-agents (many distinct `memberid` values). Each sub-agent belongs to exactly one agency. Filter: `(memberid IS NULL OR memberid = '')` for direct GP leads; `(memberid IS NOT NULL AND memberid != '')` for agency leads. |
| `productid` | varchar(50) | The financial product the customer applied for. Stored as a MongoDB OID string e.g. `{"$oid":"638f202b1d463ff955ce5a3e"}` | Maps to `products._id` — see Products table below for join logic. |
| `createdat` | varchar(100) | Timestamp when the lead was created. | Stored as MongoDB Extended JSON: `{"$date":"2022-12-12T10:33:22.435Z"}`. **Primary column for time-based filtering.** Extract using `json_extract_path_text(createdat, '$date')` then CAST to DATE/TIMESTAMP. |
| `updatedat` | varchar(100) | Timestamp of the last update to this lead record. | Same MongoDB JSON format as `createdat`. |
| `dateofsale` | varchar(50) | Date the lead converted to a sale. Non-null and non-empty = successful conversion. | Same MongoDB JSON format. Extract using `json_extract_path_text(dateofsale, '$date')`. Empty string when no sale has occurred. |
| `dateofrevenue` | varchar(200) | Date revenue was recognized for this lead. Typically close to `dateofsale`. | Same MongoDB JSON format. Empty string when no revenue event has occurred. |
| `uploaddate` | varchar(200) | Upload date field. | Not analytically relevant. |
| `leadstatus` | varchar(50) | Current status of the lead. Observed values: `success`, `expired`. | Machine-readable status. See also `displaystatus`. |
| `displaystatus` | varchar(50) | Human-readable version of lead status. **40+ values observed.** Key values: `Success` (1.7M), `Rejected` (10.8M), `Expired` (4.3M), `Pending on Brand` (356K), `Success Self Sale`, `Cancelled`, `KYC`, `Pending with customer`, `Process not completed`, `Case not attributed`, `Declined`, `Duplicate`, and many more. | **⚠️ Previous doc listed only 3 values — severely incomplete.** Use `displaystatus = 'Rejected'` for lender rejections. Use `dateofsale IS NOT NULL AND dateofsale != ''` for conversions (more reliable than `displaystatus = 'Success'`). |
| `leadsubstatus` | varchar(255) | Sub-status providing additional detail on the lead's current state. | Often empty. |
| `leadtype` | varchar(50) | Type of lead. Observed values: `brands`. | ⚠️ NEEDS CLARIFICATION: full set of possible values not confirmed. |
| `leadsubtype` | varchar(50) | Sub-type of lead. Observed values: `fresh`. | ⚠️ NEEDS CLARIFICATION: full set of possible values not confirmed. |
| `isselflead` | boolean | `true` = the customer is also the GP (self-sale). `false` = the customer is a third party. | **⚠️ Values are Python-style `True`/`False`/`None` (capital T/F), NOT lowercase `"true"`/`"false"`.** Filter with: `isselflead NOT IN ('true', 'True')` or `isselflead IN ('True', 'true')` to be safe. `None` (1 row) = treat as non-self-lead. |
| `iscustomerlead` | boolean | ⚠️ NEEDS CLARIFICATION: unclear how this differs from `isselflead`. Always empty in sample data. | Do not use until clarified. |
| `isfraudlead` | boolean | Flag indicating the lead has been identified as fraudulent. | Empty in sample data — confirm whether this is actively populated. |
| `email` | varchar(255) | Customer's email address. | |
| `pincode` | varchar(50) | Customer's residential PIN code. | |
| `customerfirstname` | varchar(255) | Customer's first name. | Available in `customers` table as well via `customeruuid` join. |
| `customerlastname` | varchar(255) | Customer's last name. | Available in `customers` table as well via `customeruuid` join. |
| `crmleadid` | varchar(50) | Lead ID in the external CRM system (Zoho CRM based on ID format). Example: `4258914000409326021` | Use to cross-reference with CRM data. |
| `sourceofcreation` | varchar(100) | ⚠️ NEEDS CLARIFICATION: likely describes how or where the lead was originally created. Always empty in sample data. | |
| `sourceofclosure` | varchar(50) | ⚠️ NEEDS CLARIFICATION: likely describes how or where the lead was closed/converted. Always empty in sample data. | |
| `leadsourcedata.source` | varchar(100) | ⚠️ NEEDS CLARIFICATION: likely the top-level marketing/traffic source. Always empty in sample data. | Column name contains a dot — reference in SQL with double quotes: `"leadsourcedata.source"` |
| `leadsourcedata.subsource` | varchar(500) | ⚠️ NEEDS CLARIFICATION: likely the sub-source or campaign. Always empty in sample data. | Column name contains a dot — reference in SQL with double quotes: `"leadsourcedata.subsource"` |
| `payoutlist` | varchar(65535) | JSON array of payout Object IDs associated with this lead. Example: `[{"$oid":"639c14664669be1166a5316d"}]` | Empty array `[]` when no payouts exist. |
| `documentlist` | varchar(65535) | JSON array of document references submitted for this lead. | Empty array `[]` in all sample rows. |
| `appliedoffers` | varchar(65535) | ⚠️ NEEDS CLARIFICATION: likely offers or promotions applied to this lead. Always empty in sample data. | |
| `leadremarks` | varchar(1100) | Free-text remarks or notes entered on the lead. | Often empty. |
| `disbursal_amount` | varchar(20) | The amount disbursed for the product (e.g. loan amount). Stored as string. | Empty string when no disbursal has occurred. Cast to numeric for calculations. |
| `firstkpipayinamount` | double precision | First KPI milestone pay-in amount (revenue). | NULL when lead has not reached this milestone. |
| `secondkpipayinamount` | double precision | Second KPI milestone pay-in amount (revenue). | NULL when lead has not reached this milestone. |
| `thirdkpipayinamount` | double precision | Third KPI milestone pay-in amount (revenue). | NULL when lead has not reached this milestone. |
| `totalpayinamount` | double precision | Total pay-in amount across all KPI milestones. | NULL when no pay-in has occurred. Should equal sum of first + second + third KPI amounts. |
| `redirectlink` | varchar(512) | ⚠️ NEEDS CLARIFICATION: likely a URL the customer was redirected to during the lead flow. Always empty in sample data. | |
| `__v` | integer | MongoDB internal version key. Increments on document updates. | Not analytically useful. |

---

## Join Relationships

| This Table | Join Column | Related Table | Related Column | Type | Status |
|---|---|---|---|---|---|
| `lead_info` | `customeruuid` | `gromo_warehouse.customers` | `customeruuid` | LEFT JOIN | ✅ Documented |
| `lead_info` | `productid` | `gromo_warehouse.products` | `_id` | LEFT JOIN | ✅ Documented below |
| `lead_info` | `_id` | `gromo_warehouse.lead_payout_info` | `leadid` | LEFT JOIN | ✅ Documented below |

---

## Important Data Quirks

**1. Date columns store MongoDB Extended JSON strings, not native dates.**
All date columns (`createdat`, `updatedat`, `dateofsale`, `dateofrevenue`) store values like `{"$date":"2022-12-12T10:33:22.435Z"}`. They must be parsed before use. There may be anomalies where some rows store plain strings instead.

✅ Correct extraction pattern:
```sql
CAST(json_extract_path_text(createdat, '$date') AS DATE)
```

❌ Incorrect pattern (do not use — produces wrong results on this format):
```sql
CAST(SUBSTRING(createdat, 11, 10) AS DATE)
```

**2. `memberid` stores empty strings, not NULLs, for non-agency leads.**
Always use both conditions when filtering:
```sql
-- Non-agency (direct GP) leads:
WHERE (memberid IS NULL OR memberid = '')

-- Agency user leads:
WHERE (memberid IS NOT NULL AND memberid != '')
```

**3. `productid` is a raw MongoDB OID string.**
Resolve to a human-readable product name via the `products` table (see below) or a CASE statement:
```sql
CASE productid
    WHEN '{"$oid":"65c627f2cd5b4a0246430656"}' THEN 'Axis Mutual Funds'
    WHEN '{"$oid":"67a30205259fc9003abd5f63"}' THEN 'Axis Micro Investment'
    -- add more as needed
END AS product_name
```

---

## Example Queries

### 1. Filter leads by GP and time period

Get all leads created by a specific GP in the last 90 days:

```sql
SELECT
    leadid,
    customeruuid,
    productid,
    leadstatus,
    displaystatus,
    CAST(json_extract_path_text(createdat, '$date') AS DATE) AS lead_created_date,
    CAST(json_extract_path_text(dateofsale, '$date') AS DATE) AS sale_date
FROM gromo_warehouse.lead_info
WHERE gpuid = 'A24D2335'
  AND CAST(json_extract_path_text(createdat, '$date') AS DATE) 
      >= CAST(DATEADD(day, -90, GETDATE()) AS DATE);
```

---

### 2. Count and sum conversions (sales) per GP for a given month

```sql
SELECT
    gpuid,
    COUNT(leadid)                                                        AS total_leads,
    COUNT(CASE WHEN dateofsale IS NOT NULL AND dateofsale != '' 
               THEN 1 END)                                               AS total_sales,
    SUM(COALESCE(totalpayinamount, 0))                                   AS total_payin_amount
FROM gromo_warehouse.lead_info
WHERE CAST(json_extract_path_text(createdat, '$date') AS DATE) 
          BETWEEN '2024-01-01' AND '2024-01-31'
GROUP BY gpuid
ORDER BY total_sales DESC;
```

---

### 3. Join to customers table to get customer contact details for converted leads

```sql
SELECT
    l.leadid,
    l.gpuid,
    l.productid,
    c.primaryphonenumber,
    (c.firstname || ' ' || c.lastname)                                   AS customer_name,
    CAST(json_extract_path_text(l.dateofsale, '$date') AS DATE)          AS sale_date,
    l.totalpayinamount
FROM gromo_warehouse.lead_info AS l
LEFT JOIN gromo_warehouse.customers AS c
    ON l.customeruuid = c.customeruuid
WHERE l.dateofsale IS NOT NULL
  AND l.dateofsale != ''
  AND CAST(json_extract_path_text(l.createdat, '$date') AS DATE) 
      >= '2024-01-01';
```

---

## Columns Pending Clarification

| Column | Question |
|---|---|
| `iscustomerlead` | How does this differ from `isselflead`? When is it populated? |
| `isfraudlead` | Is this actively populated in production, or always empty? |
| `sourceofcreation` | What values can this take? e.g. app, web, referral? |
| `sourceofclosure` | What values can this take? |
| `leadsourcedata.source` | What marketing sources are tracked here? |
| `leadsourcedata.subsource` | What sub-sources are tracked here? |
| `appliedoffers` | What kind of offers are tracked here? JSON structure? |
| `redirectlink` | What is this URL used for in the lead flow? |
| `leadtype` | What is the full set of possible values beyond `brands`? |
| `leadsubtype` | What is the full set of possible values beyond `fresh`? |

---

---

# Table: lead_payout_info

**Full path:** `gromo_warehouse.lead_payout_info`

## Overview

**Grain / What one row represents:** A single KPI payout event for a specific lead. A single lead can have multiple records in this table if they trigger multiple KPIs (e.g., one row for "Account opened", another for "1st transaction").

---

## Columns

| Column | Data Type | Description |
|---|---|---|
| `amount` | integer | The payout amount for the KPI event. **Crucial Business Logic:** When calculating total payouts, analysts must sum ALL amounts (including records where status is 'pending'). It is standard GroMo practice to include all amounts rather than filtering only for 'success'. |
| `leadid` | character varying | Foreign key linking this payout to a specific lead. Stored as a JSON string (e.g., `{"$oid":"699231cd..."}`) and joins perfectly to `gromo_warehouse.lead_info._id` without needing string extraction. |
| `createdat` | character varying | The standard column used to filter records by time period. Stored as a JSON string (e.g., `{"$date":"2026-02-19T13:00:10.626Z"}`). |
| `_id` | character varying | ⚠️ NEEDS CLARIFICATION: The unique identifier/primary key for this specific payout record. |
| `active` | boolean | ⚠️ NEEDS CLARIFICATION: Indicates if the record is active ('true'/'false'). |
| `freebie` | boolean | ⚠️ NEEDS CLARIFICATION: Indicates if the payout is associated with a free promotional offer. |
| `kpiname` | character varying | ⚠️ NEEDS CLARIFICATION: The name of the KPI triggered (e.g., 'Account opened', '1st transaction'). |
| `kpidate` | character varying | ⚠️ NEEDS CLARIFICATION: The date the KPI was achieved, stored as a JSON string `{"$date":"..."}`. |
| `status` | character varying | ⚠️ NEEDS CLARIFICATION: The status of the payout (e.g., 'success', 'pending'). Note: Do not filter by this when calculating overall payout amounts. |
| `type` | character varying | ⚠️ NEEDS CLARIFICATION: The category or type of the payout event (e.g., 'account', 'activation'). |
| `kpitype` | character varying | ⚠️ NEEDS CLARIFICATION: A categorized code for the KPI (e.g., 'KPI_1', 'KPI_2'). |
| `updatedat` | character varying | ⚠️ NEEDS CLARIFICATION: The timestamp when this record was last modified, stored as a JSON string `{"$date":"..."}`. |
| `payin_amount` | double precision | The amount paid into the system for this lead. Note on usage: While this column exists here, standard query logic extracts the payout_amount of the lead from this table (using the `amount` column), and extracts the payin_amount from the `lead_info` table instead (using the `totalpayinamount` column). |

---

## Join Relationships

| Joined Table | Join Condition | Status |
|---|---|---|
| `gromo_warehouse.lead_info` | `lead_payout_info.leadid = lead_info._id` | ✅ Documented |
| `gromo_warehouse.products` | via `lead_info.productid` | ⚠️ Requires joining through `lead_info` |
| `gromo_warehouse.insuranceleads` | — | ⚠️ NOT YET DOCUMENTED |

> **Note:** `lead_payout_info` does not contain the GP ID (`gpuid`). Analysts must join to `lead_info` to identify which partner earned the payout.

---

## Example Queries

### 1. Calculate total payout per lead

(Demonstrates standard practice: summing all amounts without filtering for status)

```sql
SELECT 
    leadid, 
    SUM(amount) AS total_payout_amount
FROM 
    gromo_warehouse.lead_payout_info
GROUP BY 
    leadid;
```

### 2. Total payout by GP for a specific month

(Demonstrates joining to lead_info to get the GP ID, and extracting the date from the JSON string in createdat)

```sql
SELECT 
    li.gpuid AS gromo_partner_id,
    SUM(po.amount) AS total_payout_amount
FROM 
    gromo_warehouse.lead_payout_info po
JOIN 
    gromo_warehouse.lead_info li 
    ON po.leadid = li._id
WHERE 
    -- Extracting 'YYYY-MM' from the JSON string {"$date":"2026-02-16T...Z"}
    SUBSTRING(po.createdat, 11, 7) = '2026-02'
GROUP BY 
    li.gpuid
ORDER BY 
    total_payout_amount DESC;
```

---

---

# Table: products

**Full path:** `gromo_warehouse.products`

## Overview

| Property | Value |
|---|---|
| **Table** | `gromo_warehouse.products` |
| **Schema** | `gromo_warehouse` |
| **Source** | MongoDB (synced to Redshift) |
| **Grain** | One row = one unique financial product that a GroMo partner can sell to a customer |

This is a **dimension / lookup table**. It is used to resolve a `productid` in `lead_info` into a human-readable product name and category. It is not used for time-series filtering or aggregation.

---

## Relevant Columns

| Column | Data Type | Description |
|---|---|---|
| `_id` | varchar(50) | Primary key. MongoDB ObjectId string (e.g., `638f202b1d463ff955ce5a3e`). Used as the join key with `lead_info`. |
| `name` | varchar | Human-readable product name (e.g., `"HDFC Credit Card"`, `"A23 Rummy"`, `"KreditBee Personal Loan"`). |
| `subtype` | varchar | Product sub-category (e.g., `"Credit Card"`, `"Personal Loan"`, `"Demat Account"`). Use this for product-level grouping in reports. |
| `type` | varchar | Broad product category, one level above `subtype`. |
| `producttypeid` | integer | Numeric identifier for the product type. Useful for programmatic filtering by product category. |
| `code` | varchar | Short product code (e.g., `"KREDITBEE"`, `"KOTAK"`, `"HDFC"`). Typically represents the financial institution or product brand. |

---

## Non-Analytical Columns

The remaining 33 columns in this table — including commission fields (`basicinfocommission`, `completeinfocommission`, `comissiontype`), count metrics (`salecount`, `pendingleadcount`, `selfleadcount`, `selfsalecount`), date fields (`createdat`, `updatedat`), and boolean flags (`isactive`, `isdeleted`, `ispublished`, etc.) — are **not used for analytics** and can be ignored when querying this table.

---

## Join Pattern: `lead_info` → `products`

`lead_info` is the **only** table that joins to `products`.

The `productid` column in `lead_info` stores a MongoDB ObjectId as a JSON string:
```
{"$oid":"638f202b1d463ff955ce5a3e"}
```

To join to `products._id`, the ObjectId must be extracted using string manipulation:

```sql
LEFT(
    SUBSTRING(li.productid::text, 10, 50),
    LENGTH(SUBSTRING(li.productid::text, 10, 50)) - 2
) = p._id::text
```

This strips the `{"$oid":"` prefix (9 characters) and the `"}` suffix (2 characters), leaving the raw 24-character ObjectId.

---

## Example Queries

### 1. Get product name for each lead

```sql
SELECT
    li.leadid,
    p.name        AS product_name,
    p.subtype     AS product_subtype,
    p.type        AS product_type
FROM gromo_warehouse.lead_info li
LEFT JOIN gromo_warehouse.products p
    ON LEFT(
        SUBSTRING(li.productid::text, 10, 50),
        LENGTH(SUBSTRING(li.productid::text, 10, 50)) - 2
       ) = p._id::text;
```

### 2. Count leads by product subtype

```sql
SELECT
    p.subtype,
    COUNT(li.leadid) AS lead_count
FROM gromo_warehouse.lead_info li
LEFT JOIN gromo_warehouse.products p
    ON LEFT(
        SUBSTRING(li.productid::text, 10, 50),
        LENGTH(SUBSTRING(li.productid::text, 10, 50)) - 2
       ) = p._id::text
GROUP BY p.subtype
ORDER BY lead_count DESC;
```

### 3. Filter leads for a specific product

```sql
SELECT
    li.*
FROM gromo_warehouse.lead_info li
LEFT JOIN gromo_warehouse.products p
    ON LEFT(
        SUBSTRING(li.productid::text, 10, 50),
        LENGTH(SUBSTRING(li.productid::text, 10, 50)) - 2
       ) = p._id::text
WHERE p.name = 'HDFC Credit Card';
```

---

## Data Quality Notes

- **`productid` format in `lead_info`:** Stored as MongoDB JSON (`{"$oid":"..."}`), not a plain string. Always use the extraction logic above — do not attempt a direct equality join.
- **Duplicate product names:** The same `name` can appear on multiple rows with different `_id` and `producttypeid` values (e.g., versioned products). Joins on `_id` will always resolve to the correct unique row.
- **Test products:** A small number of rows are test/internal products (e.g., `"Kartikeya Testing"`). Consider filtering these out in production reports if needed.

---

# Table: loan_lead_data

**Full path:** `gromo_warehouse.loan_lead_data`

## Overview

**One row represents:** One lender API response for one lead. When a user's lead is checked against multiple lenders simultaneously, one row is created per lender — meaning the same `lead_id` will have multiple rows, one per `product_code` checked.

**Key characteristics:**
- This table records the **outcome of every lender API call** triggered by a lead. It is the raw store of eligibility checks and loan offer responses from lending partners.
- The response payload from each lender is captured in full in the `lead_meta_data` JSON column — including eligibility status, redirect URLs, loan offer amounts, interest rates, rejection reasons, and lender-specific fields.
- A lead can fan out into many rows — e.g. if 5 lenders are checked for one lead, there will be 5 rows sharing the same `lead_id`.
- This table connects upstream to `temp_lead` via `loan_lead_data.lead_id = temp_lead.id`.
- `product_code` and `product_type_id` are a strict 1-to-1 mapping — they represent the same lender/product, one as a string code and one as a numeric ID. Use `product_code` for readability.

**Data quality warnings:**
- `is_active` is `1` across all ~83M rows. The column exists as a soft-delete flag in the schema but has never been triggered. Do not filter on this column — it adds no information.
- `reference_lead_id`, `reference_customer_id`, `reference_application_id`, and `reference_customer_external_id` are populated only by specific lenders (see column table below). The vast majority of rows have empty strings in these columns — not NULL. Always check for both: `IS NOT NULL AND != ''`.
- All Airbyte CDC columns (`_ab_cdc_*`, `_airbyte_*`) are pipeline metadata — not used in business queries.

---

## Columns

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `id` | bigint | YES | Primary key of this lender API response record |
| `lead_id` | varchar | YES | Gromo's internal lead ID. Foreign key to `temp_lead.id`. Multiple rows share the same `lead_id` — one per lender checked |
| `customer_id` | varchar | YES | Gromo's internal customer UUID. Matches `customers.customeruuid` and `temp_lead.customer_id` |
| `product_code` | varchar | YES | Lender/product code identifying which lender this API call was made to (e.g. `MONEYVIEW`, `LNT`, `KREDITBEE`, `INSTAMONEY_LOANS`, `BAJAJ_EMI`). Use this column for lender-level filtering and grouping |
| `product_type_id` | varchar | YES | Numeric ID corresponding to the lender/product. Strict 1-to-1 mapping with `product_code` — same information, different format. Use `product_code` for readability |
| `is_active` | bigint | YES | Soft-delete flag. Value is `1` across all current rows (~83M). `0` would indicate a logically deleted record. **Do not filter on this column** — it carries no analytical value in the current data |
| `created_at` | timestamp | YES | Timestamp when this lender API call was made. **Use this column for all time-based filtering.** Stored as a proper timestamp |
| `updated_at` | timestamp | YES | Timestamp of the last update to this record |
| `lead_meta_data` | varchar | YES | Full JSON blob of the lender's API response. Contains eligibility outcome (`isEligible`), redirect URL for eligible leads (`redirectUrl`), loan offer details (`loanAmount`, `loanEmi`, `rateOfInterest`, `loanTenure`), rejection reasons (`errorDesc`, `message`, `code`, `status`), lender-specific application IDs, and other lender-specific fields. Structure varies by lender |
| `reference_lead_id` | varchar | YES | Lender-side lead ID returned in the API response. Mirrors the `leadId` field inside `lead_meta_data` when present. Populated for ~1% of rows (~966K of ~83M). Empty string when not returned by the lender. Always check `IS NOT NULL AND != ''` |
| `reference_application_id` | varchar | YES | Lender-side application ID. Populated only by specific lenders: **FIBE, KREDITBEE, PREFR, INCRED, LNT, PRIVO**. Empty string for all other lenders |
| `reference_customer_id` | varchar | YES | Lender-side customer identifier. Populated only by specific lenders: **FIBE, INCRED, PAYSENSE**. Empty string for all other lenders |
| `reference_customer_external_id` | varchar | YES | Lender-side external customer identifier. Populated only by specific lenders: **FIBE, INCRED**. Empty string for all other lenders |
| `_ab_cdc_cursor` | bigint | YES | Airbyte replication metadata — not used in business queries |
| `_ab_cdc_log_pos` | numeric | YES | Airbyte replication metadata — not used in business queries |
| `_ab_cdc_log_file` | varchar | YES | Airbyte replication metadata — not used in business queries |
| `_ab_cdc_deleted_at` | varchar | YES | Airbyte replication metadata — not used in business queries |
| `_ab_cdc_updated_at` | varchar | YES | Airbyte replication metadata — not used in business queries |
| `_airbyte_raw_id` | varchar | NO | Airbyte replication metadata — not used in business queries |
| `_airbyte_extracted_at` | timestamptz | NO | Airbyte replication metadata — not used in business queries |
| `_airbyte_meta` | super | NO | Airbyte replication metadata — not used in business queries |

---

## Join Relationships

| Relationship | Join Condition | Cardinality | Notes |
|---|---|---|---|
| `loan_lead_data` → `temp_lead` | `loan_lead_data.lead_id = CAST(temp_lead.id AS VARCHAR)` | Many-to-one (many lender responses → one temp lead) | `lead_id` is stored as varchar; `temp_lead.id` is bigint — cast required |

---

## Key `lead_meta_data` JSON Fields

The `lead_meta_data` column structure varies by lender, but these fields appear consistently across most lenders:

| JSON Field | Meaning |
|---|---|
| `isEligible` | Boolean — whether the customer was eligible for this lender's product |
| `redirectUrl` | URL to redirect the customer to the lender's application flow (present when `isEligible = true`) |
| `approvalRating` | Rating string (e.g. `"Good"`) — appears in most rows regardless of eligibility |
| `approvalImage` | S3 URL for the approval image shown in the app |
| `status` | Lender-specific status string (e.g. `"SUCCESS"`, `"FAIL"`, `"reject"`) |
| `errorDesc` / `message` | Rejection reason text when `isEligible = false` |
| `loanAmount` | Approved loan amount (present for eligible responses with a loan offer) |
| `loanEmi` | Calculated EMI for the approved offer |
| `rateOfInterest` | Annual interest rate (%) |
| `loanTenure` | Tenure in months |
| `leadId` | Lender's own lead ID — mirrored in `reference_lead_id` column when populated |
| `applicationId` | Lender's application ID — mirrored in `reference_application_id` column when populated |

**Extracting JSON fields in Redshift:**
```sql
JSON_EXTRACT_PATH_TEXT(lead_meta_data, 'isEligible')    -- returns 'true' or 'false' as string
JSON_EXTRACT_PATH_TEXT(lead_meta_data, 'loanAmount')     -- returns numeric value as string
JSON_EXTRACT_PATH_TEXT(lead_meta_data, 'status')         -- returns status string
```

---

## Example Queries

### 1. Count lender API calls by eligibility outcome for a given time period

```sql
SELECT
    product_code,
    JSON_EXTRACT_PATH_TEXT(lead_meta_data, 'isEligible') AS is_eligible,
    COUNT(*)                                              AS response_count
FROM gromo_warehouse.loan_lead_data
WHERE created_at >= '2025-01-01'
  AND created_at <  '2025-02-01'
GROUP BY product_code, is_eligible
ORDER BY product_code, is_eligible;
```

### 2. All lender responses for a specific lead — full eligibility check history

```sql
SELECT
    lld.id,
    lld.lead_id,
    lld.product_code,
    lld.created_at,
    JSON_EXTRACT_PATH_TEXT(lld.lead_meta_data, 'isEligible')  AS is_eligible,
    JSON_EXTRACT_PATH_TEXT(lld.lead_meta_data, 'status')      AS status,
    JSON_EXTRACT_PATH_TEXT(lld.lead_meta_data, 'loanAmount')  AS loan_amount,
    JSON_EXTRACT_PATH_TEXT(lld.lead_meta_data, 'errorDesc')   AS rejection_reason
FROM gromo_warehouse.loan_lead_data lld
WHERE lld.lead_id = 'LEAD_ID_HERE'
ORDER BY lld.created_at;
```

### 3. Join to `temp_lead` — GP-level lender response volume

```sql
SELECT
    tl.gp_id,
    lld.product_code,
    COUNT(*)                                                                          AS total_api_calls,
    COUNT(CASE WHEN JSON_EXTRACT_PATH_TEXT(lld.lead_meta_data, 'isEligible') = 'true'
               THEN 1 END)                                                            AS eligible_count,
    COUNT(CASE WHEN JSON_EXTRACT_PATH_TEXT(lld.lead_meta_data, 'isEligible') = 'false'
               THEN 1 END)                                                            AS ineligible_count
FROM gromo_warehouse.loan_lead_data lld
INNER JOIN gromo_warehouse.temp_lead tl
    ON lld.lead_id = CAST(tl.id AS VARCHAR)
WHERE lld.created_at >= '2025-01-01'
  AND lld.created_at <  '2025-02-01'
  AND tl.gp_id = 'GP_ID_HERE'
GROUP BY tl.gp_id, lld.product_code
ORDER BY total_api_calls DESC;
```

---

_To join to `customers` or `gromo_fintech_users`, route through `temp_lead` first using the join above._
