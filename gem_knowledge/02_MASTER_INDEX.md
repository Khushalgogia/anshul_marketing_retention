# Gromo Warehouse — Master Table Index (V7)

**Maintained by:** Data Analytics Team  
**Last updated:** 2026-03-03  
**Purpose:** Single-page reference for all known tables in `gromo_warehouse`. Use this to identify which table(s) to query for a given use case, which column to join on, and which tables are still pending documentation.

---

## Index

| # | Table | Schema | Status | Grain | Primary Key | Standard Time Filter |
|---|---|---|---|---|---|---|
| 1 | [gromo_fintech_users](#1-gromo_warehousegromo_fintech_users) | gromo_warehouse | ✅ Documented | One row per registered GP (GromoPro) user | `gpuid` | `JSON_EXTRACT_PATH_TEXT(createdat, '$date')::date` |
| 2 | [lead_info](#2-gromo_warehouselead_info) | gromo_warehouse | ✅ Documented | One row per lead application | `leadid` | `CAST(json_extract_path_text(createdat, '$date') AS DATE)` |
| 3 | [customers](#3-gromo_warehousecustomers) | gromo_warehouse | ✅ Documented | One row per unique customer | `customeruuid` | `CAST(TIMESTAMP 'epoch' + (CAST(JSON_EXTRACT_PATH_TEXT(createdat, '$date') AS BIGINT) / 1000) * INTERVAL '1 second' AS DATE)` |
| 4 | overall_gp_lead_info | gromo_warehouse | ⚠️ NOT YET DOCUMENTED | GP-level summary (derived) | `gpuid` (expected) | — |
| 5 | overall_lead_info | gromo_warehouse | ⚠️ NOT YET DOCUMENTED | Lead/sales transaction summary (derived) | `gpuid` (expected) | — |
| 6 | customers_all_info | gromo_warehouse | ⚠️ NOT YET DOCUMENTED | Enriched/master version of `customers` | `customeruuid` (expected) | — |
| 7 | [user_credit_details](#7-gromo_warehouseuser_credit_details) | gromo_warehouse | ✅ Documented | One row per credit bureau (Equifax) pull per user | `id` | `created_at` |
| 8 | [account_details](#8-gromo_warehouseaccount_details) | gromo_warehouse | ✅ Documented | One row per credit account line within a bureau pull | `id` | `created_at` |
| 9 | [enquiry_history](#9-gromo_warehouseenquiry_history) | gromo_warehouse | ✅ Documented | One row per credit enquiry within a bureau pull | `id` | `enquiry_date` |
| 10 | [products](#10-gromo_warehouseproducts) | gromo_warehouse | ✅ Documented | One row per unique financial product (dimension/lookup table) | `_id` | N/A (dimension table — not time-filtered) |
| 11 | sheet1 | gromo_warehouse | ⛔ SKIP — AD-HOC IMPORT | One-off Google Sheets import, not a stable base table | — | — |
| 12 | [wallet_transactions](#12-gromo_warehousewallet_transactions) | gromo_warehouse | ✅ Documented | One row per credit or debit event in a GP's brand payout wallet | `id` | `transaction_date` (stored in IST) |
| 13 | [wallet_scratch_card_transactions](#13-gromo_warehousewallet_scratch_card_transactions) | gromo_warehouse | ✅ Documented | One row per credit or debit event in a GP's scratch card wallet | `id` | `transaction_date` (stored in IST) |
| 14 | [user_scratch_cards](#14-gromo_warehouseuser_scratch_cards) | gromo_warehouse | ✅ Documented | One row per scratch card that has been unlocked and made available to a GP | `id` | `createdat + INTERVAL '5 hours 30 minutes'` (stored in UTC) |
| 15 | [locked_scratch_cards](#15-gromo_warehouselocked_scratch_cards) | gromo_warehouse | ✅ Documented | One row per scratch card issued to a GP, in its locked (unclaimed) state | `id` | `createdat + INTERVAL '5 hours 30 minutes'` (stored in UTC) |
| 16 | wallet_master | gromo_warehouse | ⚠️ NOT YET DOCUMENTED | Maps wallet IDs (`wallet_unique_id`) to `gpuid` — required to resolve GP identity from all wallet transaction tables | `wallet_unique_id` (expected) | — |
| 17 | overall_gp_info | gromo_warehouse | ⚠️ NOT YET DOCUMENTED | GP profile, acquisition info, tier, and performance metrics (calculated/derived from `gromo_fintech_users`) | `gpuid` (expected) | — |
| 18 | [temp_lead](#18-gromo_warehousetemp_lead) | gromo_warehouse | ✅ Documented | One row per temp lead — created on mobile + OTP verification | `id` | `created_at` (proper timestamp, IST) |
| 19 | [lead_payout_info](#19-gromo_warehouselead_payout_info) | gromo_warehouse | ✅ Documented | One row per KPI payout event for a lead | `_id` | `JSON_EXTRACT_PATH_TEXT(createdat, '$date')::date` |
| 20 | credit_summary | gromo_warehouse | ⚠️ NOT YET DOCUMENTED | Aggregated credit summary metrics per bureau pull | `ucd_id` (expected FK to `user_credit_details.id`) | — |
| 21 | [loan_lead_data](#21-gromo_warehouseloan_lead_data) | gromo_warehouse | ✅ Documented | One row per lender API response per lead (~83M rows) | `id` | `created_at` |
| 22 | [kyc_masters](#22-gromo_warehousekyc_masters) | gromo_warehouse | ✅ Documented | One row per KYC verification record (GPs + loan applicants) | `id` | `createdat` |
| 23 | [pan_masters](#23-gromo_warehousepan_masters) | gromo_warehouse | ✅ Documented | One row per PAN card record — fallback PAN lookup via `kyc_masters` | `id` | `createdat` |

---

## Table Summaries

---

### 1. `gromo_warehouse.gromo_fintech_users`

**Source:** MongoDB → Redshift sync  
**Grain:** One row per registered GromoPro (GP). A person cannot appear more than once.  
**Primary key:** `gpuid`  
**Standard time filter:** `JSON_EXTRACT_PATH_TEXT(createdat, '$date')::date`

**Key columns:**

| Purpose | Column(s) |
|---|---|
| GP unique identifier | `gpuid` |
| GP full name | `firstname \|\| ' ' \|\| lastname` |
| GP phone | `phone` |
| GP signup date | `JSON_EXTRACT_PATH_TEXT(createdat, '$date')::date` |
| Referrer GP | `refferedby` (holds referrer's `gpuid`; note: intentional typo in source) |
| Acquisition channel | `source`, `medium`, `campaign` |
| Onboarding stage | `stage`, `iskycdone`, `isprofilecompleted` |
| Partner tier | `partnertype_gptype` |
| CRM link | `zohoid`, `ownercrmid` |

**Use case routing:**

| Question | Use this table |
|---|---|
| Who are our GPs? Demographics, signup trends | ✅ Primary source |
| Which GP referred which GP? | ✅ Self-join on `refferedby = gpuid` |
| GP-level activity counts (loans, policies, accounts) | ✅ `disbursedloancount`, `issuedpolicycount`, `accountopenedcount` |
| GP onboarding funnel (KYC, profile completion) | ✅ Primary source |
| GP PAN card for TDS reporting | ✅ `pancard` column |
| Lead/sales detail per GP | ➡️ Join to `lead_info` on `gpuid` |
| Temp lead volume per GP (pre-conversion funnel) | ➡️ Join to `temp_lead` on `gpuid = gp_id` |
| GP profile, tier, acquisition channel (enriched) | ➡️ `overall_gp_info` (⚠️ not yet documented) |
| GP-level summary metrics (pre-aggregated) | ➡️ `overall_gp_lead_info` (⚠️ not yet documented) |

**Critical data quirks:**
- Boolean columns store strings `"true"` / `"false"` / `""` — do not use native `TRUE`/`FALSE`
- All date columns are MongoDB JSON strings — extract with `JSON_EXTRACT_PATH_TEXT(col, '$date')`
- `refferedby` is an intentional source-system typo (one 'r') — do not correct in queries
- `phone` is a numeric string — no `+91`, no spaces

---

### 2. `gromo_warehouse.lead_info`

**Source:** MongoDB → Redshift sync  
**Grain:** One row per lead application. A customer can have multiple leads (one per product applied for).  
**Primary key:** `leadid`  
**Standard time filter:** `CAST(json_extract_path_text(createdat, '$date') AS DATE)`

**Key columns:**

| Purpose | Column(s) |
|---|---|
| Lead unique identifier | `leadid` |
| Owning GP | `gpuid` |
| Customer | `customeruuid` |
| Product applied for | `productid` (raw MongoDB OID — resolve via `products` table or CASE statement) |
| Lead created date | `json_extract_path_text(createdat, '$date')` |
| Sale conversion flag | `dateofsale` — non-null and non-empty = converted |
| Revenue | `totalpayinamount`, `firstkpipayinamount`, `secondkpipayinamount`, `thirdkpipayinamount` |
| Lead status | `leadstatus` (machine), `displaystatus` (human-readable) |
| Agency vs direct | `memberid` — empty = direct GP lead; non-empty = agency lead. When non-empty: `gpuid` = agency owner's GP_ID, `memberid` = sub-agent's own ID who created the lead |
| Self-sale flag | `isselflead` |
| CRM reference | `crmleadid` |

**Use case routing:**

| Question | Use this table |
|---|---|
| How many leads / sales did a GP generate? | ✅ Primary source — group by `gpuid` |
| What is the conversion rate across products? | ✅ Primary source — `dateofsale` non-null = converted |
| Revenue (pay-in) per GP or per product | ✅ `totalpayinamount` |
| Agency vs direct lead breakdown | ✅ Filter on `memberid` |
| Self-sale vs third-party sale | ✅ Filter on `isselflead` |
| Was there a temp lead before this lead was created? | ➡️ Join to `temp_lead` on `leadid = mapping_lead_id` |
| Customer contact details for a lead | ➡️ Join to `customers` on `customeruuid` |
| Product name resolution | ➡️ Join to `products` on `productid` (⚠️ not yet documented) — or use CASE on `productid` |
| KPI-level payout breakdown per lead | ➡️ Join to `lead_payout_info` on `_id = leadid` — ⚠️ FAN-OUT RISK: pre-aggregate `lead_payout_info` before joining |

**Critical data quirks:**
- All date columns are MongoDB JSON strings — use `json_extract_path_text(col, '$date')` then CAST
- `memberid` stores empty strings (not NULLs) for non-agency leads — always check both `IS NULL` and `= ''`
- `productid` is a raw MongoDB OID string — not human-readable without a join or CASE statement
- `dateofsale` is empty string (not NULL) when no sale — filter with `IS NOT NULL AND != ''`
- **Agency structure:** `gpuid` = agency owner's GP_ID; `memberid` = sub-agent's own ID. One agency can have many sub-agents (many distinct `memberid` values per `gpuid`). Each sub-agent belongs to exactly one agency. To find an agency's sub-agents: `SELECT DISTINCT memberid FROM lead_info WHERE gpuid = '<agency_gpuid>' AND memberid != ''`. To find a sub-agent's agency: `SELECT DISTINCT gpuid FROM lead_info WHERE memberid = '<sub_agent_id>'`
- **`isagencyuser`** in `gromo_fintech_users` identifies agency owners but is **not fully reliable** alone (~428 GPs missing the flag). Use two-signal approach: `isagencyuser = True` OR `gpuid` appears in `lead_info` with non-empty `memberid`

---

### 3. `gromo_warehouse.customers`

**Source:** MongoDB → Redshift sync  
**Grain:** One row per unique customer registered on the Gromo platform.  
**Primary key:** `customeruuid`  
**Standard time filter:** `CAST(TIMESTAMP 'epoch' + (CAST(JSON_EXTRACT_PATH_TEXT(createdat, '$date') AS BIGINT) / 1000) * INTERVAL '1 second' AS DATE)`

> ⚠️ Note: `customers.createdat` stores the date as a Unix epoch millisecond integer inside a MongoDB JSON string — the extraction pattern is different from `gromo_fintech_users` and `lead_info`. See date extraction pattern in full table docs.

**Key columns:**

| Purpose | Column(s) |
|---|---|
| Customer unique identifier | `customeruuid` |
| Customer phone | `primaryphonenumber` |
| Customer full name | `firstname \|\| ' ' \|\| lastname` |
| Customer state | `JSON_EXTRACT_PATH_TEXT(permanentaddress, 'state')` |
| Employment type | `JSON_EXTRACT_PATH_TEXT(professionaldetails, 'employmentType')` |
| Monthly income | `JSON_EXTRACT_PATH_TEXT(financialdetails, 'monthlyIncome')` |
| KYC / PAN | `JSON_EXTRACT_PATH_TEXT(kycdetails, 'pan')`, `JSON_EXTRACT_PATH_TEXT(kycdetails, 'isPanVerified')` |
| Credit score | `JSON_EXTRACT_PATH_TEXT(creditdetails, 'creditScore')` |
| Linked GPs | `gplinked` (SUPER type — JSON array of GP objects, each containing `gpId`) |
| Customer status | `customerstatus` |

**Use case routing:**

| Question | Use this table |
|---|---|
| Customer demographics, geography, employment | ✅ Primary source |
| KYC and PAN verification status | ✅ `kycdetails` JSON |
| Credit bureau data (score, DPD, utilisation) | ✅ `creditdetails` JSON |
| Which GPs is a customer linked to? | ✅ `gplinked` SUPER array |
| Full lead history for a customer | ➡️ Join to `lead_info` on `customeruuid` |
| Temp lead history for a customer (pre-conversion) | ➡️ Join to `temp_lead` on `customeruuid = customer_id` |
| Enriched / master customer view | ➡️ `customers_all_info` (⚠️ not yet documented) |
| Full Equifax bureau pull for a customer | ➡️ Join to `user_credit_details` on `customeruuid = customer_uuid` |
| Credit account lines for a customer | ➡️ Via `user_credit_details` → `account_details` on `ucd_id` |
| Credit enquiry history for a customer | ➡️ Via `user_credit_details` → `enquiry_history` on `ucd_id` |

**Critical data quirks:**
- Many customers registered with phone number only — most columns will be empty strings for incomplete profiles
- Boolean fields (`isphonenumberverified`, `iscustomergp`, etc.) store string `"true"`/`"false"` despite boolean schema type
- `gplinked` is a Redshift SUPER type (JSON array) — use SUPER access syntax or `JSON_EXTRACT_PATH_TEXT` carefully
- `_id` is a MongoDB artifact — use `customeruuid` for all joins
- Scalar count columns (`leadcount`, `salecount`, etc.) are frequently null even for active customers — meaning to be confirmed before use

---

### 7. `gromo_warehouse.user_credit_details`

**Source:** MySQL → Redshift (Airbyte CDC) — Equifax bureau data  
**Grain:** One row per credit bureau pull per user. A user can have multiple rows — one per monthly pull.  
**Primary key:** `id` (referred to as `ucd_id` in all child tables)  
**Standard time filter:** `created_at`

> ⚠️ **ANALYST WARNING — DUPLICATE PULL RISK:** Any query that does not filter to the latest pull per `customer_uuid` will double-count users and surface stale credit data. Always identify the most recent pull first using `created_at` or `expired_at`. Use `ROW_NUMBER() OVER (PARTITION BY customer_uuid ORDER BY created_at DESC)` to isolate the latest pull.

> This table is the **spine of the credit data model**. All credit-related tables (`account_details`, `enquiry_history`, `credit_summary`) join back to this table via the `id` column (referenced as `ucd_id` in child tables).

**Key columns:**

| Purpose | Column(s) |
|---|---|
| Bureau pull identifier (PK / FK for child tables) | `id` — this is the `ucd_id` referenced by `account_details`, `enquiry_history`, `credit_summary` |
| User identifier | `customer_uuid` — joins to `customers.customeruuid` |
| Credit score | `credit_score` — three states: positive integer = score, `-1` = new to credit, `NULL` = unavailable |
| Monthly income (bureau-reported) | `total_income` — ⚠️ misleading name; confirmed monthly, not annual. Apply sanity filter: `BETWEEN 1000 AND 10000000` |
| Bureau source | `source` — always `equifax` in observed data |
| PAN | `pan` |
| Phone (for alternative joins) | `mobile_number` — ⚠️ inconsistent country code formatting; normalise before joining |
| State (bureau-reported) | `state` — reliably populated |
| Pull created date | `created_at` |
| Pull expiry date | `expired_at` — use to identify the most recent active pull per user |

**Use case routing:**

| Question | Use this table |
|---|---|
| What is a customer's Equifax credit score? | ✅ Primary source — filter `credit_score > 0` for scored users; handle `-1` (new to credit) and `NULL` separately |
| Bureau-reported income for a customer | ✅ `total_income` with sanity filter `BETWEEN 1000 AND 10000000` |
| When was this user's last bureau pull? | ✅ `MAX(created_at)` per `customer_uuid` |
| Credit account lines for a user | ➡️ Join to `account_details` on `id = ucd_id` — ⚠️ always filter to latest pull first |
| Enquiry history for a user | ➡️ Join to `enquiry_history` on `id = ucd_id` — ⚠️ always filter to latest pull first |
| Aggregated credit metrics (summary) | ➡️ Join to `credit_summary` on `id = ucd_id` (⚠️ not yet documented) |
| Customer profile alongside bureau data | ➡️ Join to `customers` on `customer_uuid = customeruuid` |

**Critical data quirks:**
- `credit_score = -1` means new to credit (no bureau history) — treat separately from `NULL` (unavailable) and positive integers (actual score)
- `total_income` name is misleading — confirmed to be **monthly** income despite the name. Apply sanity filter before use.
- `monthly_income` column exists but is `NULL` in virtually all rows — do not use; use `total_income` instead
- `city` and `district` columns are always empty/garbage — use `customers` table for geographic data
- `mobile_number` has inconsistent country code prefix (some rows include `91`, some do not) — normalise before joining
- `is_deleted` semantics are unclear — do not use in analysis
- All `_airbyte_*` and `_ab_cdc_*` columns are pipeline metadata — not for analysis

---

### 8. `gromo_warehouse.account_details`

**Source:** MySQL → Redshift (Airbyte CDC) — Equifax bureau data  
**Grain:** One row per credit account line within a bureau pull. A user with 5 accounts will have 5 rows per pull, and a new set of 5 rows each monthly re-pull.  
**Primary key:** `id` (this is `account_details.id` — distinct from `user_credit_details.id` / `ucd_id`)  
**Standard time filter:** `created_at`

> ⚠️ **ANALYST WARNING — MULTIPLY-COUNTED ACCOUNTS:** Any user-level aggregation must (1) aggregate within `account_details` by `ucd_id`, and (2) also filter to the latest pull per `customer_uuid` in `user_credit_details`. Without both steps, accounts will be counted multiple times across monthly pulls.

**Key columns:**

| Purpose | Column(s) |
|---|---|
| Account line identifier (PK) | `id` |
| Link to bureau pull | `ucd_id` — FK to `user_credit_details.id` |
| Account type | `account_type` (e.g. `Auto Loan`, `Personal Loan`, `Credit Card`, `Overdraft`) |
| Account status | `account_status` — see reference list in full docs |
| Open/closed flag | `is_open` — `1` = open, `0` = closed |
| Lending institution | `institution` |
| Original credit amount | `COALESCE(sanction_amount, high_credit_amount)` — ⚠️ these two are mutually exclusive; always use COALESCE |
| Outstanding balance | `balance` |
| DPD (delinquency) | `dpd_1m`, `dpd_3m`, `dpd_12m`, `dpd_24m`, etc. — ⚠️ corrupt values possible (bureau-side issue); no sanity cap |
| Legal status | `suit_filed_status` — ⚠️ garbage value `"^"` exists; always exclude |
| Asset classification | `asset_classification` (e.g. `Standard`, `Sub-standard`, `Doubtful`, `Loss`) |

**Use case routing:**

| Question | Use this table |
|---|---|
| How many open accounts does a user have? | ✅ `SUM(is_open)` grouped by `ucd_id` — filter to latest pull first |
| What is a user's total outstanding balance? | ✅ `SUM(balance)` grouped by `ucd_id` — filter to latest pull first |
| What types of credit does a user hold? | ✅ `account_type` breakdown — filter to latest pull first |
| Has a user had legal action on any account? | ✅ `suit_filed_status IN ('Suit Filed', 'Willful Default', ...)` — exclude `'^'` |
| Worst DPD across accounts for a user | ✅ `MAX(dpd_1m)` etc. by `ucd_id` — filter to latest pull first |
| Bureau pull this account belongs to | ➡️ Join to `user_credit_details` on `ucd_id = id` |
| Customer profile for this account | ➡️ Via `user_credit_details.customer_uuid` → `customers.customeruuid` |

**Critical data quirks:**
- `sanction_amount` and `high_credit_amount` are mutually exclusive — always use `COALESCE(sanction_amount, high_credit_amount)` for original credit amount
- All three counter columns (`no_of_times_suit_filed`, `no_of_times_willful_default`, `no_of_times_settled`) are always `0` — do not use; use `suit_filed_status` instead
- `last_payment_date` and `date_closed` use empty string (not NULL) when unavailable — filter with `IS NOT NULL AND != ''`
- `suit_filed_status = '^'` is a garbage value — always exclude
- DPD columns can contain implausibly large values (bureau-side corruption) — do not apply a sanity cap; flag anomalous aggregation results for review
- All `_airbyte_*` and `_ab_cdc_*` columns are pipeline metadata — not for analysis

---

### 9. `gromo_warehouse.enquiry_history`

**Source:** MySQL → Redshift (Airbyte CDC) — Equifax bureau data  
**Grain:** One row per credit enquiry within a bureau pull. A user with 8 enquiries will have 8 rows per pull, and a new set of 8 rows per monthly re-pull.  
**Primary key:** `id`  
**Standard time filter:** `enquiry_date`

> ⚠️ **ANALYST WARNING — MULTIPLY-COUNTED ENQUIRIES:** Same pattern as `account_details` — always filter to the latest pull per `customer_uuid` in `user_credit_details` before aggregating at the user level. Without this, enquiries are counted multiple times across monthly pulls.

**Key columns:**

| Purpose | Column(s) |
|---|---|
| Enquiry row identifier (PK) | `id` |
| Link to bureau pull | `ucd_id` — FK to `user_credit_details.id` |
| Institution that pulled the bureau | `enquiry_institution` |
| Enquiry purpose code | `enquiry_purpose` — ⚠️ mapping not yet confirmed; do not use in analysis |
| Credit amount enquired for | `enquiry_amount` — varchar; ⚠️ must cast explicitly before aggregating; 33.9% NULL; 81 non-numeric rows; negative values possible |
| Date of enquiry | `enquiry_date` — timestamp; time component always midnight; combine with `enquiry_time` for full datetime |
| Time of enquiry | `enquiry_time` — varchar `HH:MM`; no NULLs, no anomalies |

**Use case routing:**

| Question | Use this table |
|---|---|
| How many enquiries does a user have (total / last 3m / last 6m / last 12m)? | ✅ `COUNT(id)` with date filters on `enquiry_date` — filter to latest pull first |
| Which institutions have pulled this user's bureau? | ✅ `COUNT(DISTINCT enquiry_institution)` — filter to latest pull first |
| When was the most recent enquiry? | ✅ `MAX(enquiry_date)` by `ucd_id` |
| Total / average enquiry amount | ✅ Cast with regex guard before aggregating — see data quirks |
| Bureau pull this enquiry belongs to | ➡️ Join to `user_credit_details` on `ucd_id = id` |
| Customer profile for this enquiry | ➡️ Via `user_credit_details.customer_uuid` → `customers.customeruuid` |

**Critical data quirks:**
- `enquiry_amount` is varchar — always cast with a regex guard before aggregating: `CASE WHEN enquiry_amount IS NOT NULL AND enquiry_amount ~ '^-?[0-9]+$' THEN enquiry_amount::bigint END`
- Negative `enquiry_amount` values exist (likely integer overflow from bureau) — be aware when interpreting aggregations
- `enquiry_purpose` codes have no confirmed mapping — do not use until documented
- Do not name CTEs `enquiry_history` inside queries that select from this table — it will shadow the table name; use an alias like `enq_agg`
- All `_airbyte_*` and `_ab_cdc_*` columns are pipeline metadata — not for analysis

---

### 12. `gromo_warehouse.wallet_transactions`

**Source:** MySQL → Redshift (Airbyte CDC)  
**Grain:** One row per credit or debit event in a GP's brand payout (BR) wallet.  
**Primary key:** `id`  
**Standard time filter:** `transaction_date` (stored in IST)

> ⚠️ This is the **brand payout wallet** ledger — NOT the scratch card wallet. For scratch card money, see `wallet_scratch_card_transactions` (#13). The two are unioned in TDS reports for a full financial picture.

**Key columns:**

| Purpose | Column(s) |
|---|---|
| Transaction unique ID | `transaction_unique_id` (format: `BR_XXXXXXXX_5_NNNNNN_transactionid`) |
| Brand wallet ID | `source_wallet_id` (format: `BR_XXXXXXXX_5_NNNNNN`) — join to `wallet_master` to get `gpuid` |
| Direction | `transaction_direction` — `'in'` = credit, `'out'` = debit |
| Transaction type | `event_description` — primary classification (`'KPI_1'`, `'KPI_2'`, `'GC_1'`) |
| Lead that triggered payout | `event_id` |
| Product name | `event_type` |
| Gross amount | `transaction_amount` |
| TDS deducted | `tds_amount` |
| Net amount to GP | `final_amount` |
| Settlement status | `isfullysettled` (1 = fully settled, 0 = outstanding) |
| Remaining unsettled | `outstanding_amount` |
| Payout expiry | `expiry_applicable_date` |
| Bank transfer reference | `linked_transaction_id` (Cashfree ID) |
| Reason for OUT row | `linked_transaction_reason` |
| Transaction date | `transaction_date` (IST) |

**Use case routing:**

| Question | Use this table |
|---|---|
| Brand KPI and GC payouts per GP | ✅ Primary source — filter `transaction_direction = 'in'` |
| How much has a GP transferred to bank? | ✅ Filter `transaction_direction = 'out'`, `linked_transaction_reason like '%transfer%'` |
| How much has expired without being claimed? | ✅ Filter `transaction_direction = 'out'`, `linked_transaction_reason like '%expired%'` |
| Full GP payout picture (brand + SC combined) | ➡️ UNION with `wallet_scratch_card_transactions` |
| Resolve `gpuid` from this table | ➡️ Join to `wallet_master` on `source_wallet_id = wallet_unique_id` |
| GP name, state, tier | ➡️ Via `wallet_master` → `overall_gp_info` on `gpuid` |
| GP PAN for TDS | ➡️ Via `wallet_master` → `gromo_fintech_users` on `gpuid` |

**Payout category logic:**
```sql
CASE
  WHEN event_description LIKE '%GC%'  THEN 'PAYOUT-GC'
  WHEN event_description LIKE '%KPI%' THEN 'PAYOUT-BRAND'
  ELSE 'Others'
END
```

**Critical data quirks:**
- No direct `gpuid` column — must join to `wallet_master` first
- `linked_transaction_status` casing inconsistent (`'success'` vs `'SUCCESS'`) — always use `lower()`
- `running_balance` is always `0` — balance tracking is elsewhere
- Exclude internal wallet: `substring(source_wallet_id, 4, 8) NOT IN ('I1OJ5690')`
- `transaction_date` is IST — use `CONVERT_TIMEZONE` if needed

---

### 13. `gromo_warehouse.wallet_scratch_card_transactions`

**Source:** MySQL → Redshift (Airbyte CDC)  
**Grain:** One row per credit or debit event in a GP's scratch card (SC) wallet.  
**Primary key:** `id`  
**Standard time filter:** `transaction_date` (stored in IST)

> ⚠️ This is the **scratch card wallet** ledger — NOT the brand payout wallet. For brand payouts (KPI, GC), see `wallet_transactions` (#12). The two are unioned in TDS reports for a full financial picture.

**Key columns:**

| Purpose | Column(s) |
|---|---|
| SC wallet ID | `source_wallet_id` (format: `SC_XXXXXXXX_5_NNNNNN`) — join to `wallet_master` to get `gpuid` |
| Direction | `transaction_direction` — `'in'` = card credited, `'out'` = transfer/expiry |
| Transaction type | `transaction_type` — `'scratchCard'`, `'levelBonus'`, `'expired'`, `'transfer'`, `'reward debit'` |
| Card type detail | `scratchcard_type` — `'CARD_SCRATCHED'`, `'PENNY_DROP'`, `'expired'`, `'reversal'` |
| Scratch card link | `scratchcard_id` (format: `SCRATCHED_NNNNNN`) — join to `user_scratch_cards` via `SPLIT_PART(scratchcard_id, '_', 2)` |
| Gross amount | `transaction_amount` |
| TDS deducted | `tds_amount` |
| Net amount | `final_amount` |
| Remaining unsettled | `outstanding_amount` |
| Settlement status | `isfullysettled` (1 = fully settled, 0 = outstanding) |
| Bank transfer reference | `linked_transaction_id` |
| Transaction date | `transaction_date` (IST) |

**Use case routing:**

| Question | Use this table |
|---|---|
| Scratch card credits per GP | ✅ Filter `transaction_direction = 'in'`, `transaction_type = 'scratchCard'` |
| How much SC wallet balance transferred to bank? | ✅ Filter `transaction_direction = 'out'`, `transaction_type in ('transfer', 'reward debit')` |
| How much SC balance expired? | ✅ Filter `transaction_direction = 'out'`, `transaction_type = 'expired'` |
| Full GP payout picture (brand + SC combined) | ➡️ UNION with `wallet_transactions` |
| Resolve `gpuid` from this table | ➡️ Join to `wallet_master` on `source_wallet_id = wallet_unique_id` |
| Get `scfor`, campaign for a credited card | ➡️ Join to `user_scratch_cards` via `SPLIT_PART(scratchcard_id, '_', 2) = usc.id` (IN rows only) |
| GP name, state, tier | ➡️ Via `wallet_master` → `overall_gp_info` on `gpuid` |
| GP PAN for TDS | ➡️ Via `wallet_master` → `gromo_fintech_users` on `gpuid` |

**Transaction type reference:**

| transaction_direction | transaction_type | scratchcard_type | Meaning |
|---|---|---|---|
| in | scratchCard | CARD_SCRATCHED | Card scratched — credited to SC wallet |
| in | levelBonus | _(empty)_ | Level-up bonus credited |
| out | reward debit | PENNY_DROP | Bank transfer via penny drop |
| out | expired | expired | Amount expired unused |
| out | transfer | _(empty / transfer)_ | Direct bank transfer |
| out | transfer | reversal | Transfer reversal |

**Critical data quirks:**
- No direct `gpuid` column — must join to `wallet_master` first
- `scratchcard_id` is empty on OUT rows — only join to `user_scratch_cards` when `transaction_direction = 'in'`
- `linked_transaction_status` casing inconsistent — always use `lower()`
- Use `transaction_date` for all filtering — `created_at` is unreliable for pre-April 2022 backfilled records

---

### 14. `gromo_warehouse.user_scratch_cards`

**Source:** MySQL → Redshift (Airbyte CDC)  
**Grain:** One row per scratch card that has been unlocked and made available to a GP.  
**Primary key:** `id`  
**Standard time filter:** `createdat + INTERVAL '5 hours 30 minutes'` (stored in UTC)

> This is the **second step** in the scratch card lifecycle. Sits between `locked_scratch_cards` (issuance) and `wallet_scratch_card_transactions` (financial movement). Contains the `scfor` field used for all SC category reporting.

**Key columns:**

| Purpose | Column(s) |
|---|---|
| Card unique identifier | `id` — referenced by `wallet_scratch_card_transactions.scratchcard_id` as `SPLIT_PART(scratchcard_id, '_', 2)` |
| GP identifier | `gpuid` — direct, no wallet_master needed |
| Card category | `scfor` — primary classification field for all SC reports |
| Campaign | `campaign` |
| Card state | `scratched` — `'true'` = revealed/claimed, `'false'` = available but not yet scratched |
| Value revealed | `scratchcardvalue` — INR for policy/referral cards; points/XP for CHAPTER/Course Completion cards |
| Lead that triggered card | `eventid` |
| Link to locked card | `lockedscratchcardid` — FK to `locked_scratch_cards.id` (null for CHAPTER/Course Completion) |
| Unlock timestamp | `createdat` (UTC) |

**Use case routing:**

| Question | Use this table |
|---|---|
| What category of SC was issued? (`scfor` breakdown) | ✅ Primary source for all SC category reporting |
| Which cards have been scratched vs not? | ✅ Filter `scratched = 'true'` for claimed; no filter for all unlocked |
| Full SC lifecycle (issued → unlocked → credited) | ✅ Join back to `locked_scratch_cards` via `lockedscratchcardid` and forward to `wallet_scratch_card_transactions` via `id` |
| GP identity for SC cards | ✅ `gpuid` is direct — no wallet_master needed |
| Financial movement after scratching | ➡️ Join to `wallet_scratch_card_transactions` via `SPLIT_PART(scratchcard_id, '_', 2)` |

**`scfor` category mapping (abbreviated):**

| scfor pattern | Mapped category |
|---|---|
| `REFERRAL_FIRST_LEAD_%` | Referral First Lead |
| `REFERRAL_FIRST_SALE_BY_%` | Referral First Sale |
| Contains month name | Monthly Brand Sale |
| `%Course Comp%` | Course Completion Reward |
| `Spin%` | Spin The Wheel |
| `%SALE_REWARD%` | Do Sale Reward |
| All others | Others |

**Critical data quirks:**
- `scratchcardvalue` is NOT always INR — for CHAPTER and Course Completion cards it is points/XP. Always filter by `scfor` before treating as monetary
- `lockedscratchcardid` is null for CHAPTER and Course Completion cards — use FULL OUTER JOIN in production
- Always filter `scratched = 'true'` when you want only claimed/credited cards
- `createdat` is UTC — add `+ INTERVAL '5 hours 30 minutes'` for IST

---

### 15. `gromo_warehouse.locked_scratch_cards`

**Source:** MySQL → Redshift (Airbyte CDC)  
**Grain:** One row per scratch card issued to a GP, in its locked (unclaimed) state.  
**Primary key:** `id`  
**Standard time filter:** `createdat + INTERVAL '5 hours 30 minutes'` (stored in UTC)

> This is the **first step** in the scratch card lifecycle — cards are created here when GroMo issues a reward to a GP. When the GP scratches the card, a row is created in `user_scratch_cards` and this row's `active` flag flips to `false`.

**Key columns:**

| Purpose | Column(s) |
|---|---|
| Card unique identifier | `id` — referenced by `user_scratch_cards.lockedscratchcardid` |
| GP identifier | `gpuid` — direct, no wallet_master needed |
| Card state | `active` — ⚠️ COUNTER-INTUITIVE: `true` = still LOCKED, `false` = UNLOCKED/scratched |
| Face value | `amount` (INR) |
| Card category | `scfor` — same classification field as `user_scratch_cards` |
| Card type label | `type` (e.g. `'First Policy Reward'`, `'Policy Reward'`) |
| Expiry | `expirydate` (epoch milliseconds — divide by 1000 before converting) |
| Issue timestamp | `createdat` (UTC) |

**Use case routing:**

| Question | Use this table |
|---|---|
| How many scratch cards were issued (total, including never-scratched)? | ✅ Primary source |
| What value of cards is outstanding (issued but not yet scratched)? | ✅ Filter `active = true` |
| SC issuance trends over time | ✅ Group by `createdat` |
| Has this card been scratched? | ✅ `active = false` means scratched |
| Full SC lifecycle (issued → unlocked → credited) | ➡️ Join to `user_scratch_cards` via `lockedscratchcardid = id` |

**Critical data quirks:**
- `active = true` means **LOCKED** (not yet scratched). `active = false` means **UNLOCKED**. The naming is inverted from intuitive expectations — always use an explicit CASE mapping
- `expirydate` and `startdate` are epoch **milliseconds** — always divide by 1000: `TIMESTAMP 'epoch' + col / 1000 * INTERVAL '1 second'`
- `createdat` is UTC — add `+ INTERVAL '5 hours 30 minutes'` for IST
- `scratchcardid` column is fully deprecated — null across all rows, do not use

---

### 18. `gromo_warehouse.temp_lead`

**Source:** MySQL → Redshift (Airbyte CDC)  
**Grain:** One row per temp lead — created the instant a user completes mobile number + OTP verification on the Gromo platform.  
**Primary key:** `id`  
**Standard time filter:** `created_at` (proper timestamp — filter with e.g. `created_at >= '2025-01-01'`)

> `temp_lead` is **upstream of `lead_info`**. Every `lead_info` record should have a corresponding `temp_lead`, but not vice versa — many temp leads never convert to proper leads. This makes `temp_lead` the correct table for top-of-funnel analysis (OTP completions, pre-conversion drop-off).

**Key columns:**

| Purpose | Column(s) |
|---|---|
| Temp lead primary key | `id` |
| GP who owns this lead | `gp_id` — join to `gromo_fintech_users.gpuid` for GP profile |
| Agency identifier | `member_id` — populated only for agency leads; holds the agency's GP ID (matches `gp_id` when populated) |
| Customer identifier | `customer_id` — join to `customers.customeruuid` |
| Conversion link to lead_info | `mapping_lead_id` — join to `lead_info.leadid`; empty if never converted |
| Product category | `product_type` — ⚠️ known data quality issues; always filter to canonical values |
| Lending partner | `product_code` (e.g. `TATACAPITAL_PL`, `KREDITBEE`) |
| Journey type | `journey_id` — `1` = specific product link, `2` = generic link; only reliable for loan products |
| Lead status | `lead_status`, `lead_sub_status` |
| Product switch log | `remarks` — format: `"Lead updated from [X] to [Y]"` when BRE redirect occurs |
| Loan details JSON | `loan_extra_fields` — contains loan amount, tenure, address fields |
| Creation timestamp | `created_at` |

**Use case routing:**

| Question | Use this table |
|---|---|
| Top-of-funnel volume: how many users completed OTP? | ✅ Primary source — COUNT on `id` or `customer_id` |
| Pre-conversion drop-off: OTP completions vs actual leads | ✅ LEFT JOIN to `lead_info` on `mapping_lead_id = leadid`; null join = not converted |
| Journey 1 vs Journey 2 breakdown for loan products | ✅ Filter `journey_id IN (1, 2)` and loan `product_type` values |
| Which product did a customer originally request vs end up with? | ✅ `product_code` + `remarks` column |
| GP-level temp lead count | ✅ Group by `gp_id` |
| Agency vs direct temp leads | ✅ `member_id IS NOT NULL AND member_id != ''` = agency lead |
| Full GP profile for a temp lead's GP | ➡️ Join to `gromo_fintech_users` on `gp_id = gpuid` |
| Customer demographics for a temp lead | ➡️ Join to `customers` on `customer_id = customeruuid` |
| Revenue / sale outcome for a converted temp lead | ➡️ Join to `lead_info` on `mapping_lead_id = leadid` |

---

### 19. `gromo_warehouse.lead_payout_info`

**Source:** MongoDB → Redshift sync  
**Grain:** One row per KPI payout event for a lead. A single lead can have multiple rows — one per KPI milestone triggered (e.g. one row for "Account Opened", another for "1st Transaction").  
**Primary key:** `_id`  
**Standard time filter:** `JSON_EXTRACT_PATH_TEXT(createdat, '$date')::date`

> ⚠️ **FAN-OUT WARNING:** Because one lead maps to multiple rows in this table, joining directly to `lead_info` without pre-aggregation will inflate lead and sale counts. **Always aggregate `lead_payout_info` in a CTE first, then join to `lead_info`.** See J-15 in the Joins Map for the mandatory join pattern.

**Key columns:**

| Purpose | Column(s) |
|---|---|
| Payout record identifier | `_id` |
| Link to lead | `leadid` — stored as MongoDB OID string (e.g. `{"$oid":"699231cd..."}`); joins to `lead_info._id` directly without extraction |
| Payout amount | `amount` (integer, INR) |
| KPI name | `kpiname` (e.g. `'Account opened'`, `'1st transaction'`) |
| KPI type code | `kpitype` (e.g. `'KPI_1'`, `'KPI_2'`) |
| KPI achieved date | `kpidate` — MongoDB JSON string; extract via `JSON_EXTRACT_PATH_TEXT(kpidate, '$date')` |
| Payout status | `status` (e.g. `'success'`, `'pending'`) |
| Payout category | `type` (e.g. `'account'`, `'activation'`) |
| Pay-in amount (from brand) | `payin_amount` — use `lead_info.totalpayinamount` instead for pay-in reporting; this column is secondary |
| Created date | `createdat` — MongoDB JSON string; standard time filter column |

**Use case routing:**

| Question | Use this table |
|---|---|
| Total payout per lead (all KPI milestones combined) | ✅ `SUM(amount) GROUP BY leadid` — include all statuses (do not filter by `status`) |
| Total payout per GP per month | ✅ Pre-aggregate by `leadid`, then join to `lead_info` on `_id` for `gpuid` |
| Which KPI milestones were hit for a given lead? | ✅ Filter by `leadid`, show `kpiname`, `kpitype`, `kpidate` |
| GP identity for a payout row | ➡️ Join to `lead_info` on `leadid = lead_info._id` to get `gpuid` — no `gpuid` on this table |
| Product name for a payout row | ➡️ Join to `lead_info` on `leadid = lead_info._id`, then resolve `productid` via `products` (⚠️ not yet documented) |

**Critical data quirks:**
- **Always SUM all `amount` values regardless of `status`** — it is standard GroMo practice to include `'pending'` records in payout totals. Do not filter `WHERE status = 'success'` for payout calculations
- `leadid` on this table is a MongoDB OID string that joins to `lead_info._id` (not `lead_info.leadid`) — double-check the join column on the `lead_info` side
- No `gpuid` column — GP identity must be resolved via `lead_info`
- Date columns follow MongoDB JSON format — extract with `JSON_EXTRACT_PATH_TEXT(col, '$date')`

**Columns pending clarification:**

| Column | Status |
|---|---|
| `active` | ⚠️ Meaning not yet confirmed (`'true'`/`'false'` string boolean) |
| `freebie` | ⚠️ Whether this marks promotional/free payouts not yet confirmed |
| `kpiname` | ⚠️ Full set of possible values not yet confirmed |
| `status` | ⚠️ Full set of possible values beyond `'success'`/`'pending'` not yet confirmed |
| `type` | ⚠️ Full set of possible values beyond `'account'`/`'activation'` not yet confirmed |

---

### 10. `gromo_warehouse.products`

**Source:** MongoDB → Redshift sync  
**Grain:** One row per unique financial product that a GroMo partner can sell to a customer.  
**Primary key:** `_id` (MongoDB ObjectId string, e.g. `638f202b1d463ff955ce5a3e`)  
**Standard time filter:** N/A — this is a dimension/lookup table, not time-filtered.

> This is a **dimension table**. It is used solely to resolve a `productid` in `lead_info` into a human-readable product name and category. Not used for time-series analysis.

**Key columns:**

| Purpose | Column(s) |
|---|---|
| Product unique identifier | `_id` (MongoDB ObjectId string) |
| Human-readable product name | `name` (e.g. `'HDFC Credit Card'`, `'KreditBee Personal Loan'`) |
| Product sub-category | `subtype` (e.g. `'Credit Card'`, `'Personal Loan'`, `'Demat Account'`) |
| Broad product category | `type` |
| Product type numeric ID | `producttypeid` |
| Product code / brand | `code` (e.g. `'KREDITBEE'`, `'KOTAK'`, `'HDFC'`) |

**Use case routing:**

| Question | Use this table |
|---|---|
| What product name does a `productid` in `lead_info` map to? | ✅ Join `lead_info.productid` → `products._id` using OID extraction (see join pattern below) |
| Product-level breakdown of leads or sales | ✅ Join to `lead_info`, group by `products.subtype` or `products.name` |
| List of all available products | ✅ `SELECT _id, name, subtype, type, code FROM products` |

**Join pattern (lead_info → products):**

`lead_info.productid` stores a MongoDB OID as a JSON string: `{"$oid":"638f202b1d463ff955ce5a3e"}`. Extract the raw ID:

```sql
LEFT(
    SUBSTRING(li.productid::text, 10, 50),
    LENGTH(SUBSTRING(li.productid::text, 10, 50)) - 2
) = p._id::text
```

**Critical data quirks:**
- `productid` in `lead_info` is a raw MongoDB OID JSON string — not a plain string. Always use the extraction logic above.
- Duplicate product names may exist across different `_id` values (versioned products). The `_id` join is always unique.
- A small number of rows are test/internal products (e.g. `'Kartikeya Testing'`). Consider filtering in production reports.
- Commission, count, and boolean columns on this table are not used for analytics — ignore them.

---

### 21. `gromo_warehouse.loan_lead_data`

**Source:** MySQL → Redshift (Airbyte CDC)  
**Grain:** One row per lender API response for one lead. When 5 lenders are checked for one lead, there will be 5 rows.  
**Primary key:** `id`  
**Standard time filter:** `created_at`

**Key columns:**

| Purpose | Column(s) |
|---|---|
| Record identifier (PK) | `id` |
| Link to temp lead | `lead_id` — FK to `temp_lead.id` (cast required: `CAST(temp_lead.id AS VARCHAR)`) |
| Customer identifier | `customer_id` — matches `customers.customeruuid` and `temp_lead.customer_id` |
| Lender/product code | `product_code` (e.g. `MONEYVIEW`, `LNT`, `KREDITBEE`, `BAJAJ_EMI`) |
| Lender response payload | `lead_meta_data` — full JSON of lender API response (eligibility, loan offers, rejection reasons) |
| Eligibility outcome | `JSON_EXTRACT_PATH_TEXT(lead_meta_data, 'isEligible')` — `'true'` or `'false'` |
| Loan offer details | `JSON_EXTRACT_PATH_TEXT(lead_meta_data, 'loanAmount')`, `'loanEmi'`, `'rateOfInterest'`, `'loanTenure'` |
| Lender-side IDs | `reference_lead_id`, `reference_application_id`, `reference_customer_id`, `reference_customer_external_id` — sparse; check `IS NOT NULL AND != ''` |
| API call timestamp | `created_at` |

**Use case routing:**

| Question | Use this table |
|---|---|
| Which lenders was a lead checked against? | ✅ Primary source — filter by `lead_id`, show `product_code` |
| Was a customer eligible for a specific lender? | ✅ `JSON_EXTRACT_PATH_TEXT(lead_meta_data, 'isEligible')` |
| Loan offer details (amount, EMI, interest rate) | ✅ Extract from `lead_meta_data` JSON |
| Eligibility rate by lender over time | ✅ Group by `product_code`, extract `isEligible`, filter by `created_at` |
| Rejection reasons by lender | ✅ `JSON_EXTRACT_PATH_TEXT(lead_meta_data, 'errorDesc')` |
| GP-level lender response analysis | ➡️ Join to `temp_lead` on `lead_id = CAST(temp_lead.id AS VARCHAR)` to get `gp_id` |
| Customer demographics for lender responses | ➡️ Via `temp_lead` → `customers` on `customer_id = customeruuid` |
| Conversion outcome for a checked lead | ➡️ Via `temp_lead.mapping_lead_id` → `lead_info.leadid` |

**Critical data quirks:**
- `lead_id` is varchar; `temp_lead.id` is bigint — **cast required** in join: `loan_lead_data.lead_id = CAST(temp_lead.id AS VARCHAR)`
- `is_active` is `1` across all ~83M rows — do not filter on this column; it adds no information
- `reference_*` columns are populated only by specific lenders (see full docs); majority of rows have empty strings — always check `IS NOT NULL AND != ''`
- `lead_meta_data` JSON structure varies by lender — not all fields are present in every row
- `product_code` and `product_type_id` are a strict 1-to-1 mapping — use `product_code` for readability
- No `gpuid` column — resolve GP identity via `temp_lead.gp_id`
- All `_airbyte_*` and `_ab_cdc_*` columns are pipeline metadata — not for analysis

---

### 22. `gromo_warehouse.kyc_masters`

**Source:** MySQL → Redshift (Airbyte CDC)  
**Grain:** One row per KYC verification record. Covers GPs (`clientname = 'gromo'`), loan applicants (`clientname = 'loan'`), and other channels (`gromo_one`, `gromo_agency`).  
**Primary key:** `id` (bigint)  
**Standard time filter:** `createdat`

> ⚠️ **`clientid` IS THE GPUID:** This table does not have a `gpuid` column. The `clientid` column holds the GPUID for GP records and matches `gromo_fintech_users.gpuid`. Only ~921K of ~3.93M unique clientids are GPUIDs — filter by `clientname IN ('gromo', 'gromo_one', 'gromo_agency')` for GP data.

**Key columns:**

| Purpose | Column(s) |
|---|---|
| KYC record identifier (PK) | `id` — referenced by `pan_masters.userid` |
| User/GP identifier | `clientid` — matches `gromo_fintech_users.gpuid` for GP records |
| Source system | `clientname` — `'gromo'` (921K), `'loan'` (2.97M), `'gromo_one'` (52K), `'gromo_agency'` (8.4K) |
| Overall KYC status | `status` — `'verified'` (696K), `'pending'` (3.26M) |
| PAN verification status | `panstatus` — `'verified'`, `'not_verified_name'`, `'pending'`, etc. |
| Bank verification status | `bankstatus` — `'not_required'`, `'verified'`, `'pending'`, etc. |
| Name match status | `namematchstatus` — `'not_required'`, `'verified'`, `'pending'`, `'rejected'` |

**Use case routing:**

| Question | Use this table |
|---|---|
| Does a GP have a KYC record? | ✅ Filter `clientname IN ('gromo', 'gromo_one', 'gromo_agency')`, join on `clientid = gpuid` |
| Get PAN for a GP (fallback) | ➡️ Join to `pan_masters` on `pan_masters.userid = kyc_masters.id` |
| KYC verification funnel | ✅ Group by `status`, `panstatus`, `bankstatus` |

**Critical data quirks:**
- `clientid` is NOT named `gpuid` — but holds GPUID values for GP records
- Only ~921K of ~3.93M clientids are GPUIDs — always filter by `clientname` for GP data
- ~26K duplicate clientids exist (multiple KYC records per user)
- Timestamps are proper timestamps — no JSON extraction needed
- All `_airbyte_*` and `_ab_cdc_*` columns are pipeline metadata

---

### 23. `gromo_warehouse.pan_masters`

**Source:** MySQL → Redshift (Airbyte CDC)  
**Grain:** One row per PAN card record, linked to `kyc_masters` via `userid = kyc_masters.id`.  
**Primary key:** `id` (bigint)  
**Standard time filter:** `createdat`

> ⚠️ **NO DIRECT GPUID COLUMN.** To resolve a PAN to a GP: `pan_masters.userid → kyc_masters.id → kyc_masters.clientid` (= GPUID).

> This is the **fallback PAN lookup** when `gromo_fintech_users.pancard` is empty. ~2,362 GPUIDs have a PAN here but not in `gromo_fintech_users`.

**Key columns:**

| Purpose | Column(s) |
|---|---|
| PAN record identifier (PK) | `id` |
| Link to KYC record | `userid` — FK to `kyc_masters.id` |
| PAN number | `pannumber` — standard 10-char Indian PAN format (e.g. `BRBPV7470G`), 100% populated |
| Name on PAN card | `nameonpancard` — legal name, 100% populated |
| PAN verification status | `status` — mirrors `kyc_masters.panstatus` values |
| Source system | `source` — `'BRANDS'` (99.97%), `'INSURANCE'` (0.03%) |
| Date of birth | `dateofbirth` — proper timestamp, 99.7% populated |

**Use case routing:**

| Question | Use this table |
|---|---|
| GP PAN number (when `gromo_fintech_users.pancard` is empty) | ✅ Join through `kyc_masters` on `userid = id`, then `clientid = gpuid` |
| Legal name from PAN card | ✅ `nameonpancard` |
| PAN verification status | ✅ `status` column |
| Combined PAN lookup (prefer gfu, fall back to pan_masters) | ✅ `COALESCE(NULLIF(gfu.pancard, ''), p.pannumber)` |

**Critical data quirks:**
- No direct `gpuid` column — must join through `kyc_masters`
- 217 users have multiple PAN records — deduplicate with `ROW_NUMBER()` or filter `status = 'verified'`
- `pannumber` is 100% populated — but not all are `status = 'verified'`
- `source` is almost entirely `'BRANDS'` (99.97%)
- Timestamps are proper timestamps — no JSON extraction needed
- All `_airbyte_*` and `_ab_cdc_*` columns are pipeline metadata

---

## GLOBAL WAREHOUSE RULES & DATA QUIRKS
*Apply these rules universally across the `gromo_warehouse` unless a specific table dictates otherwise.*

1. **The "Empty String" Trap (NULL Handling):** MongoDB sync artifacts mean that missing data is frequently stored as an empty string `''` rather than a standard SQL `NULL`. 
   * *Rule:* When checking for existence, always check both: `WHERE column_name IS NOT NULL AND column_name != ''`.
2. **JSON Date Extraction:**
   Dates synced from MongoDB are stored as JSON strings. 
   * *Rule:* Always extract using: `JSON_EXTRACT_PATH_TEXT(column_name, '$date')::timestamp` (or `::date`). Do not use `SUBSTRING()`.
3. **Time Zone Standardization (UTC vs IST):**
   * *Redshift (Source of Truth):* MongoDB date strings are stored in **UTC**.
   * *Zoho / Downstream Tools:* Dashboards are typically viewed in **IST**.
   * *Rule:* When grouping by Day/Month for financial reconciliation with downstream tools, always convert to IST: `CAST(CONVERT_TIMEZONE('UTC', 'Asia/Kolkata', JSON_EXTRACT_PATH_TEXT(createdat, '$date')::timestamp) AS DATE)`.
4. **String Booleans:**
   Boolean columns often contain text (`'true'`, `'false'`, `''`). Do not use native SQL booleans (`IS TRUE`). Always query as text: `WHERE iskycdone = 'true'`.
5. **Standard Filtering (Direct GPs vs Agencies):**
   To isolate standard GP performance (excluding agencies), universally apply this filter to `lead_info` and `temp_lead`:
   `WHERE (memberid IS NULL OR memberid = '')`
6. **SUPER Array Unnesting:**
   When joining/unnesting SUPER arrays (e.g. `customers.gplinked`, `customers.creditdetails`), **ALWAYS** use this syntax:
   `LEFT JOIN array_column AS alias ON TRUE`
   Never place filter conditions inside the `ON` clause of a SUPER join. Use `JSON_SERIALIZE()` + `JSON_EXTRACT_PATH_TEXT()` to safely read values from the unnested object. Direct dot notation (e.g. `alias.key`) often fails silently due to strict Redshift SUPER typing.

**Canonical `product_type` values** (always filter to these; exclude all others as dirty data):

`Personal Loan`, `Credit Card`, `Credit Line`, `Business Loan`, `Demat Account`, `Saving Account`, `Home Loan`, `Loan against Securities`, `Investment`, `UPI`, `Instant Deals`, `Secured Credit Card`

**Critical data quirks:**
- `product_type` has severe data quality issues: URL-encoded values (`Personal%20Loan`), truncated strings (`Per`, `Pers`), embedded URLs, concatenated duplicates — **always filter to canonical values**
- `journey_id = -1` (~34 rows) — likely error state, exclude from analysis
- Empty string `product_type` (~14,800 rows) — origin unclear, exclude from analysis
- Journey-level analysis is **only reliable for loan product types** — Credit Card, Demat, etc. show `journey_id = 1` but journey analysis is not meaningful for those products
- `mapping_lead_id` uses empty string (not NULL) when no conversion — always filter with `IS NOT NULL AND != ''`
- All Airbyte CDC columns (`_ab_cdc_*`, `_airbyte_*`) are pipeline metadata — not used in business queries

---

*End of Master Index. Add new tables below as each batch is processed.*
