# Gromo Warehouse — Joins Map (V7)

**Maintained by:** Data Analytics Team  
**Last updated:** 2026-03-03  
**Purpose:** Authoritative record of all confirmed and unresolved join relationships across tables in `gromo_warehouse`. Each join was explicitly confirmed by the data team. Do not assume joins from column name similarity alone — verify here first.

---

## How to Read This File

| Field | Meaning |
|---|---|
| **Status** | ✅ Confirmed / ⚠️ UNRESOLVED — see notes |
| **Cardinality** | e.g. one-to-many = one row in Table A matches many rows in Table B |
| **Join type** | Recommended SQL join type for standard use cases |
| **Notes** | Data quality warnings, caveats, or open questions relevant to this join |

---

## Confirmed Joins

---

### J-01 — `gromo_fintech_users` → `lead_info` (GP to Leads)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table A** | `gromo_warehouse.gromo_fintech_users` |
| **Table A column** | `gpuid` |
| **Table B** | `gromo_warehouse.lead_info` |
| **Table B column** | `gpuid` |
| **Cardinality** | One-to-many (one GP → many leads) |
| **Recommended join type** | LEFT JOIN (to retain GPs with zero leads) or INNER JOIN (to restrict to GPs with at least one lead) |
| **Confirmed by** | Data team, 2026-02-18 |

**Notes:**
- `gpuid` is the primary business identifier for a GP in both tables. Format examples: `"61CI6766"`, `"A24D2335"`.
- Use LEFT JOIN when building GP-level reports that should include GPs with no leads.
- Use INNER JOIN when you only care about GPs who have submitted at least one lead.

**Example:**
```sql
SELECT
    u.gpuid,
    u.firstname || ' ' || u.lastname AS gp_name,
    COUNT(l.leadid) AS total_leads,
    COUNT(CASE WHEN l.dateofsale IS NOT NULL AND l.dateofsale != '' THEN 1 END) AS total_sales
FROM gromo_warehouse.gromo_fintech_users u
LEFT JOIN gromo_warehouse.lead_info l
    ON u.gpuid = l.gpuid
GROUP BY u.gpuid, gp_name
ORDER BY total_sales DESC;
```

---

### J-02 — `lead_info` → `customers` (Lead to Customer)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table A** | `gromo_warehouse.lead_info` |
| **Table A column** | `customeruuid` |
| **Table B** | `gromo_warehouse.customers` |
| **Table B column** | `customeruuid` |
| **Cardinality** | Many-to-one (many leads → one customer) |
| **Recommended join type** | LEFT JOIN (to retain leads whose customer record may be missing or incomplete) |
| **Confirmed by** | Data team, 2026-02-18 |

**Notes:**
- A single customer (`customeruuid`) can have multiple leads in `lead_info` — one per product applied for.
- Many customer records exist with only a phone number and empty fields for all other columns. Always account for empty strings in `customers` columns when joining.
- `customers` also contains `firstname`, `lastname` — these are available without a join from `lead_info` via `customerfirstname` / `customerlastname` columns directly on the lead row. Use the join when you need deeper customer attributes (address, KYC, credit data, employment).

**Example:**
```sql
SELECT
    l.leadid,
    l.gpuid,
    l.productid,
    l.displaystatus,
    c.primaryphonenumber,
    c.firstname || ' ' || c.lastname AS customer_name,
    JSON_EXTRACT_PATH_TEXT(c.permanentaddress, 'state') AS customer_state,
    CAST(json_extract_path_text(l.dateofsale, '$date') AS DATE) AS sale_date
FROM gromo_warehouse.lead_info l
LEFT JOIN gromo_warehouse.customers c
    ON l.customeruuid = c.customeruuid
WHERE l.dateofsale IS NOT NULL
  AND l.dateofsale != '';
```

---

### J-03 — `gromo_fintech_users` → `customers.gplinked[]` (GP to Customer Linkage)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table A** | `gromo_warehouse.gromo_fintech_users` |
| **Table A column** | `gpuid` |
| **Table B** | `gromo_warehouse.customers` |
| **Table B column** | `gplinked[].gpId` (element inside SUPER array) |
| **Cardinality** | Many-to-many (one GP linked to many customers; one customer linked to many GPs) |
| **Recommended join type** | Lateral join / SUPER unnest (see notes) |
| **Confirmed by** | Data team, 2026-02-18 |

**Notes:**
- `gplinked` is a Redshift SUPER type column containing a JSON array of GP-linkage objects. Each array element includes: `gpId`, `isVerifiedByGP`, `isFavorite`, `isBonusCustomer`, `isFirstSaleDone`, per-GP lead and sale counts, and `campaignInfo`.
- This is not a simple equi-join — you must unnest the `gplinked` array to access individual `gpId` values.
- For most standard GP + lead analysis, prefer **J-01** (`gromo_fintech_users` → `lead_info`) and **J-02** (`lead_info` → `customers`). Use this join (J-03) only when you specifically need per-GP customer linkage metadata from the `gplinked` array (e.g. `isVerifiedByGP`, `isFavorite`, per-GP sale count as recorded on the customer record).
- ⚠️ The scalar count columns on `customers` (`leadcount`, `salecount`, etc.) are frequently null and their relationship to the per-GP counts inside `gplinked` is not yet confirmed. Do not use them until clarified.

**Unnesting pattern (Redshift SUPER):**
⚠️ **CRITICAL:** You **must** use `LEFT JOIN ... ON TRUE` to unnest. Do NOT put filter conditions in the `ON` clause.
⚠️ **EXTRACTION:** Use `JSON_EXTRACT_PATH_TEXT(JSON_SERIALIZE(gp_link), 'gpId')` to safely extract the ID as text before filtering. Direct dot notation (`gp_link.gpId`) may fail due to case sensitivity or type mismatch.

```sql
SELECT
    c.customeruuid,
    JSON_EXTRACT_PATH_TEXT(JSON_SERIALIZE(gp_link), 'gpId') AS linked_gpuid,
    JSON_EXTRACT_PATH_TEXT(JSON_SERIALIZE(gp_link), 'isVerifiedByGP') AS is_verified,
    JSON_EXTRACT_PATH_TEXT(JSON_SERIALIZE(gp_link), 'saleCount') AS gp_sale_count_on_customer
FROM gromo_warehouse.customers c
LEFT JOIN c.gplinked AS gp_link ON TRUE  -- Must be ON TRUE
WHERE JSON_EXTRACT_PATH_TEXT(JSON_SERIALIZE(gp_link), 'gpId') = 'A24D2335';
```

---

### J-04 — `gromo_fintech_users` → `gromo_fintech_users` (Referral Self-Join)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table** | `gromo_warehouse.gromo_fintech_users` (self-join) |
| **Referred GP column** | `refferedby` — holds the `gpuid` of the referrer |
| **Referrer GP column** | `gpuid` |
| **Cardinality** | Many-to-one (many referred GPs → one referrer GP) |
| **Recommended join type** | INNER JOIN (to see only GPs who were referred and whose referrer exists in the table) |
| **Confirmed by** | Data team, 2026-02-18 |

**Notes:**
- `refferedby` contains the `gpuid` of the GP who referred this user. It is NULL when the GP was not referred by anyone.
- ⚠️ `refferedby` is an **intentional typo** in the source system (one 'r', not two). Do not correct in queries — the column will not be found if you write `referredby`.
- Alias the two sides of the join clearly (e.g. `referred` and `referrer`) to avoid confusion.

**Example:**
```sql
SELECT
    referred.gpuid                                              AS referred_gpuid,
    referred.phone                                             AS referred_phone,
    referred.firstname || ' ' || referred.lastname             AS referred_name,
    JSON_EXTRACT_PATH_TEXT(referred.createdat, '$date')::date  AS referred_signup_date,
    referrer.gpuid                                             AS referrer_gpuid,
    referrer.phone                                             AS referrer_phone,
    referrer.firstname || ' ' || referrer.lastname             AS referrer_name,
    JSON_EXTRACT_PATH_TEXT(referrer.createdat, '$date')::date  AS referrer_signup_date
FROM gromo_warehouse.gromo_fintech_users AS referred
INNER JOIN gromo_warehouse.gromo_fintech_users AS referrer
    ON referred.refferedby = referrer.gpuid
WHERE referred.refferedby IS NOT NULL
ORDER BY referred_signup_date DESC;
```

---

### J-05 — `locked_scratch_cards` → `user_scratch_cards` (Card Issuance to Unlocking)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table A** | `gromo_warehouse.locked_scratch_cards` |
| **Table A column** | `id` AND `gpuid` |
| **Table B** | `gromo_warehouse.user_scratch_cards` |
| **Table B column** | `lockedscratchcardid` AND `gpuid` |
| **Join condition** | `usc.lockedscratchcardid = lsc.id AND usc.gpuid = lsc.gpuid` |
| **Cardinality** | One-to-one (one locked card → at most one unlocked card row, when scratched) |
| **Recommended join type** | LEFT JOIN from `locked_scratch_cards` to capture cards not yet scratched. FULL OUTER JOIN in production to also capture CHAPTER/Course Completion cards in `user_scratch_cards` that have no locked card origin. |
| **Confirmed by** | Data team, 2026-02-20 |

**Notes:**
- Not every locked card has a corresponding `user_scratch_cards` row — a GP may never scratch an issued card.
- CHAPTER and Course Completion card types appear in `user_scratch_cards` with `lockedscratchcardid = NULL` — they were created directly without a `locked_scratch_cards` entry. Production queries use FULL OUTER JOIN to capture these.
- Always include both `id` and `gpuid` in the join condition to guard against any id collisions across GPs.

**Example:**
```sql
SELECT
    lsc.id                AS locked_sc_id,
    lsc.gpuid,
    lsc.amount            AS locked_sc_amount,
    lsc.createdat + INTERVAL '5 hours 30 minutes' AS issued_at_ist,
    CASE WHEN lsc.active = true  THEN 'Locked'
         WHEN lsc.active = false THEN 'Unlocked' END AS card_status,
    usc.id                AS unlocked_sc_id,
    usc.scfor,
    usc.scratchcardvalue  AS revealed_value,
    usc.scratched
FROM gromo_warehouse.locked_scratch_cards lsc
LEFT JOIN gromo_warehouse.user_scratch_cards usc
    ON usc.lockedscratchcardid = lsc.id
    AND usc.gpuid = lsc.gpuid
WHERE lsc.gpuid = 'T4JK7734'
ORDER BY lsc.createdat DESC;
```

---

### J-06 — `user_scratch_cards` → `wallet_scratch_card_transactions` (Unlocking to Financial Credit)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table A** | `gromo_warehouse.user_scratch_cards` |
| **Table A column** | `id` |
| **Table B** | `gromo_warehouse.wallet_scratch_card_transactions` |
| **Table B column** | `scratchcard_id` (parsed via `SPLIT_PART(scratchcard_id, '_', 2)`) |
| **Join condition** | `usc.id::varchar = SPLIT_PART(wsc.scratchcard_id, '_', 2)` |
| **Cardinality** | One-to-one (one unlocked card → one IN wallet transaction row) |
| **Recommended join type** | LEFT JOIN from `user_scratch_cards` |
| **Confirmed by** | Data team, 2026-02-20 |

**Notes:**
- `scratchcard_id` has format `SCRATCHED_NNNNNN`. Use `SPLIT_PART(scratchcard_id, '_', 2)` to extract the numeric ID.
- `scratchcard_id` is empty on most OUT rows. **Always filter `transaction_direction = 'in'`** before joining.

**Example:**
```sql
SELECT
    usc.id             AS unlocked_sc_id,
    usc.gpuid,
    usc.scfor,
    usc.scratchcardvalue,
    wsc.transaction_amount AS wallet_credited_amount,
    wsc.outstanding_amount,
    wsc.isfullysettled
FROM gromo_warehouse.user_scratch_cards usc
LEFT JOIN gromo_warehouse.wallet_scratch_card_transactions wsc
    ON usc.id::varchar = SPLIT_PART(wsc.scratchcard_id, '_', 2)
    AND wsc.transaction_direction = 'in'
WHERE usc.scratched = 'true'
  AND usc.createdat >= '2024-01-01';
```

---

### J-07 — `wallet_scratch_card_transactions` → `wallet_master` (SC Wallet to GP Identity)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table A** | `gromo_warehouse.wallet_scratch_card_transactions` |
| **Table A column** | `source_wallet_id` (format: `SC_XXXXXXXX_5_NNNNNN`) |
| **Table B** | `gromo_warehouse.wallet_master` |
| **Table B column** | `wallet_unique_id` |
| **Join condition** | `wsc.source_wallet_id = wm.wallet_unique_id` |
| **Cardinality** | Many-to-one (many SC wallet transactions → one wallet master entry per GP) |
| **Recommended join type** | INNER JOIN |
| **Confirmed by** | Data team, 2026-02-20 |

**Notes:**
- `wallet_scratch_card_transactions` has no direct `gpuid` column. This join is **required** to resolve GP identity.
- Always use `SELECT DISTINCT wallet_unique_id, gpuid FROM gromo_warehouse.wallet_master` as a subquery to avoid fan-out.

**Example:**
```sql
SELECT
    wsc.id,
    wsc.transaction_date,
    wsc.transaction_amount,
    wm.gpuid
FROM gromo_warehouse.wallet_scratch_card_transactions wsc
INNER JOIN (
    SELECT DISTINCT wallet_unique_id, gpuid
    FROM gromo_warehouse.wallet_master
) wm ON wsc.source_wallet_id = wm.wallet_unique_id
WHERE wsc.transaction_direction = 'in'
  AND wsc.status = 'active';
```

---

### J-08 — `wallet_transactions` → `wallet_master` (Brand Wallet to GP Identity)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table A** | `gromo_warehouse.wallet_transactions` |
| **Table A column** | `source_wallet_id` (format: `BR_XXXXXXXX_5_NNNNNN`) |
| **Table B** | `gromo_warehouse.wallet_master` |
| **Table B column** | `wallet_unique_id` |
| **Join condition** | `wt.source_wallet_id = wm.wallet_unique_id` |
| **Cardinality** | Many-to-one (many brand wallet transactions → one wallet master entry per GP) |
| **Recommended join type** | INNER JOIN |
| **Confirmed by** | Data team, 2026-02-20 |

**Notes:**
- `wallet_transactions` has no direct `gpuid` column. This join is **required** to resolve GP identity.
- Always exclude the internal test wallet: `substring(source_wallet_id, 4, 8) NOT IN ('I1OJ5690')`.
- Always use `SELECT DISTINCT wallet_unique_id, gpuid FROM gromo_warehouse.wallet_master` as a subquery to avoid fan-out.

**Example:**
```sql
SELECT
    wt.id,
    wt.transaction_date,
    wt.transaction_amount,
    wt.event_description,
    wm.gpuid
FROM gromo_warehouse.wallet_transactions wt
INNER JOIN (
    SELECT DISTINCT wallet_unique_id, gpuid
    FROM gromo_warehouse.wallet_master
) wm ON wt.source_wallet_id = wm.wallet_unique_id
WHERE wt.transaction_direction = 'in'
  AND wt.status = 'active'
  AND substring(wt.source_wallet_id, 4, 8) NOT IN ('I1OJ5690');
```

---

### J-09 — Wallet tables → `gromo_fintech_users` (via `wallet_master`, for GP PAN / TDS)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Tables A** | `gromo_warehouse.wallet_scratch_card_transactions`, `gromo_warehouse.wallet_transactions` |
| **Resolution path** | `source_wallet_id` → `wallet_master.wallet_unique_id` → `wallet_master.gpuid` → `gromo_fintech_users.gpuid` |
| **Cardinality** | Many-to-one (after resolving via `wallet_master`) |
| **Recommended join type** | LEFT JOIN from the resolved `gpuid` to `gromo_fintech_users` |
| **Confirmed by** | Data team, 2026-02-20 |

**Notes:**
- Used specifically to retrieve **GP PAN card** (`pancard` column) for TDS reporting.
- The path is always two hops: wallet table → wallet_master → gromo_fintech_users.

**Example (TDS report pattern):**
```sql
SELECT
    wm.gpuid,
    gf.pancard,
    SUM(wsc.transaction_amount) AS total_sc_credited
FROM gromo_warehouse.wallet_scratch_card_transactions wsc
INNER JOIN (
    SELECT DISTINCT wallet_unique_id, gpuid
    FROM gromo_warehouse.wallet_master
) wm ON wsc.source_wallet_id = wm.wallet_unique_id
LEFT JOIN gromo_warehouse.gromo_fintech_users gf
    ON wm.gpuid = gf.gpuid
WHERE wsc.transaction_direction = 'in'
  AND wsc.status = 'active'
GROUP BY wm.gpuid, gf.pancard;
```

---

### J-10 — `locked_scratch_cards` / `user_scratch_cards` → `gromo_fintech_users` (Direct `gpuid`, for GP PAN / TDS)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Tables A** | `gromo_warehouse.locked_scratch_cards`, `gromo_warehouse.user_scratch_cards` |
| **Table A column** | `gpuid` (direct — no `wallet_master` needed) |
| **Table B** | `gromo_warehouse.gromo_fintech_users` |
| **Table B column** | `gpuid` |
| **Join condition** | `lsc.gpuid = gf.gpuid` / `usc.gpuid = gf.gpuid` |
| **Cardinality** | Many-to-one (many SC card rows per GP) |
| **Recommended join type** | LEFT JOIN |
| **Confirmed by** | Data team, 2026-02-20 |

**Notes:**
- Unlike the wallet transaction tables (J-09), SC card tables carry `gpuid` directly — no `wallet_master` hop required.

---

### J-11 — `wallet_transactions` UNION `wallet_scratch_card_transactions` (Full GP Transfer Picture)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Type** | UNION (not a JOIN) |
| **Tables** | `gromo_warehouse.wallet_transactions` (brand payouts) + `gromo_warehouse.wallet_scratch_card_transactions` (SC encashments) |
| **Label convention** | Rows from `wallet_transactions` labeled `'Brands'`; rows from `wallet_scratch_card_transactions` labeled `'SC'` |
| **Confirmed by** | Data team, 2026-02-20 |

**Notes:**
- Both tables share the same core financial column structure and both require a join to `wallet_master` to resolve `gpuid` before the UNION.
- This UNION is the foundation of the **TDS report**.

**Example (TDS UNION pattern):**
```sql
SELECT 'Brands' AS wallet_type, wm.gpuid, wt.transaction_date, wt.transaction_direction,
    wt.transaction_amount, wt.tds_amount, wt.final_amount, wt.outstanding_amount,
    wt.linked_transaction_id AS cashfree_txn_id
FROM gromo_warehouse.wallet_transactions wt
INNER JOIN (SELECT DISTINCT wallet_unique_id, gpuid FROM gromo_warehouse.wallet_master) wm
    ON wt.source_wallet_id = wm.wallet_unique_id
WHERE wt.status = 'active'
  AND substring(wt.source_wallet_id, 4, 8) NOT IN ('I1OJ5690')
UNION ALL
SELECT 'SC' AS wallet_type, wm.gpuid, wsc.transaction_date, wsc.transaction_direction,
    wsc.transaction_amount, wsc.tds_amount, wsc.final_amount, wsc.outstanding_amount,
    wsc.linked_transaction_id AS cashfree_txn_id
FROM gromo_warehouse.wallet_scratch_card_transactions wsc
INNER JOIN (SELECT DISTINCT wallet_unique_id, gpuid FROM gromo_warehouse.wallet_master) wm
    ON wsc.source_wallet_id = wm.wallet_unique_id
WHERE wsc.status = 'active';
```

---

### J-12 — `temp_lead` → `gromo_fintech_users` (Temp Lead to GP Profile)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table A** | `gromo_warehouse.temp_lead` |
| **Table A column** | `gp_id` |
| **Table B** | `gromo_warehouse.gromo_fintech_users` |
| **Table B column** | `gpuid` |
| **Join condition** | `tl.gp_id = gf.gpuid` |
| **Cardinality** | Many-to-one (many temp leads → one GP) |
| **Recommended join type** | LEFT JOIN |
| **Confirmed by** | Data team, 2026-02-23 |

**Example:**
```sql
SELECT
    gf.gpuid,
    gf.firstname || ' ' || gf.lastname AS gp_name,
    gf.phone                           AS gp_phone,
    DATE(tl.created_at)                AS activity_date,
    COUNT(DISTINCT tl.customer_id)     AS unique_customers,
    COUNT(tl.id)                       AS total_temp_leads
FROM gromo_warehouse.temp_lead tl
LEFT JOIN gromo_warehouse.gromo_fintech_users gf
    ON tl.gp_id = gf.gpuid
WHERE tl.created_at >= '2025-01-01'
  AND tl.product_type IN ('Personal Loan', 'Credit Line', 'Business Loan')
GROUP BY gf.gpuid, gp_name, gf.phone, DATE(tl.created_at)
ORDER BY activity_date, total_temp_leads DESC;
```

---

### J-13 — `temp_lead` → `lead_info` (Temp Lead Conversion)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table A** | `gromo_warehouse.temp_lead` |
| **Table A column** | `mapping_lead_id` |
| **Table B** | `gromo_warehouse.lead_info` |
| **Table B column** | `leadid` |
| **Join condition** | `tl.mapping_lead_id = li.leadid` |
| **Cardinality** | One-to-one (one temp lead → at most one lead_info record) |
| **Recommended join type** | LEFT JOIN from `temp_lead` |
| **Confirmed by** | Data team, 2026-02-23 |

**Notes:**
- `mapping_lead_id` is **empty string** (not NULL) when the temp lead never converted. Filter: `IS NOT NULL AND != ''`.
- Primary join for top-of-funnel conversion analysis.

**Example:**
```sql
SELECT
    DATE(tl.created_at) AS activity_date, tl.gp_id, tl.product_type,
    COUNT(tl.id) AS total_temp_leads,
    COUNT(CASE WHEN tl.mapping_lead_id IS NOT NULL AND tl.mapping_lead_id != '' THEN 1 END) AS converted_leads,
    COUNT(CASE WHEN li.dateofsale IS NOT NULL AND li.dateofsale != '' THEN 1 END) AS total_sales
FROM gromo_warehouse.temp_lead tl
LEFT JOIN gromo_warehouse.lead_info li ON tl.mapping_lead_id = li.leadid
WHERE tl.created_at >= '2025-01-01'
  AND tl.product_type IN ('Personal Loan', 'Credit Line', 'Business Loan')
  AND tl.journey_id IN (1, 2)
GROUP BY DATE(tl.created_at), tl.gp_id, tl.product_type
ORDER BY activity_date, total_temp_leads DESC;
```

---

### J-14 — `temp_lead` → `customers` (Temp Lead to Customer Profile)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table A** | `gromo_warehouse.temp_lead` |
| **Table A column** | `customer_id` |
| **Table B** | `gromo_warehouse.customers` |
| **Table B column** | `customeruuid` |
| **Join condition** | `tl.customer_id = c.customeruuid` |
| **Cardinality** | Many-to-one (many temp leads → one customer) |
| **Recommended join type** | LEFT JOIN |
| **Confirmed by** | Data team, 2026-02-23 |

**Example:**
```sql
SELECT
    tl.id AS temp_lead_id, tl.gp_id, tl.product_type, tl.created_at, tl.lead_status,
    c.primaryphonenumber,
    c.firstname || ' ' || c.lastname AS customer_name,
    JSON_EXTRACT_PATH_TEXT(c.permanentaddress, 'state') AS customer_state
FROM gromo_warehouse.temp_lead tl
LEFT JOIN gromo_warehouse.customers c ON tl.customer_id = c.customeruuid
WHERE tl.created_at >= '2025-01-01'
  AND tl.product_type = 'Personal Loan'
ORDER BY tl.created_at DESC;
```

---

### J-15 — `lead_info` → `lead_payout_info` (Lead to Financial Payouts)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table A** | `gromo_warehouse.lead_info` |
| **Table A column** | `_id` (⚠️ Note: Do not use `leadid` here) |
| **Table B** | `gromo_warehouse.lead_payout_info` |
| **Table B column** | `leadid` |
| **Cardinality** | One-to-many (one lead → multiple KPI payouts) |
| **Recommended join type** | LEFT JOIN from `lead_info` |
| **Confirmed by** | Data team, 2026-02-24 |

**🚨 CRITICAL WARNING: FAN-OUT RISK (PRE-AGGREGATION REQUIRED)**
`lead_payout_info` contains one row per KPI. Always pre-aggregate in a CTE before joining to `lead_info`.

```sql
WITH pre_summed_payouts AS (
    SELECT leadid, SUM(amount) AS total_lead_payout
    FROM gromo_warehouse.lead_payout_info
    GROUP BY 1
)
SELECT li.leadid, p.total_lead_payout
FROM gromo_warehouse.lead_info li
LEFT JOIN pre_summed_payouts p ON li._id = p.leadid;
```

---

### J-16 — `user_credit_details` → `customers` (Bureau Pull to Customer Profile)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed — resolves U-03 |
| **Table A** | `gromo_warehouse.user_credit_details` |
| **Table A column** | `customer_uuid` |
| **Table B** | `gromo_warehouse.customers` |
| **Table B column** | `customeruuid` |
| **Join condition** | `ucd.customer_uuid = c.customeruuid` |
| **Cardinality** | Many-to-one (many bureau pulls per customer → one customer record) |
| **Recommended join type** | LEFT JOIN from `user_credit_details` |
| **Confirmed by** | Data team, 2026-03-02 |

**Notes:**
- `customer_uuid` (with underscore) on `user_credit_details` is the same identifier as `customeruuid` (no underscore) on `customers` — different column naming convention, same underlying key.
- This is the **primary and preferred join** for connecting credit bureau data to customer profile. Do not use `mobile_number` as a join key when `customer_uuid` is available.
- `mobile_number` on `user_credit_details` is an alternative join path to `customers` but has formatting inconsistencies (some rows include `91` country code prefix, some do not) — normalise before use and only use when `customer_uuid` is not available.
- A customer can have multiple rows in `user_credit_details` — one per monthly pull. **Always filter to the latest pull per `customer_uuid`** using `ROW_NUMBER() OVER (PARTITION BY customer_uuid ORDER BY created_at DESC)` before joining, or you will fan-out the customer record across multiple pulls.

**Example:**
```sql
WITH latest_pull AS (
    SELECT *,
        ROW_NUMBER() OVER (
            PARTITION BY customer_uuid
            ORDER BY created_at DESC
        ) AS rn
    FROM gromo_warehouse.user_credit_details
)
SELECT
    c.customeruuid,
    c.primaryphonenumber,
    c.firstname || ' ' || c.lastname AS customer_name,
    lp.credit_score,
    lp.total_income,
    lp.state AS bureau_state,
    lp.created_at AS last_bureau_pull_date
FROM gromo_warehouse.customers c
LEFT JOIN latest_pull lp
    ON c.customeruuid = lp.customer_uuid
    AND lp.rn = 1
WHERE lp.credit_score > 0;
```

---

### J-17 — `account_details` → `user_credit_details` (Account Lines to Bureau Pull)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table A** | `gromo_warehouse.account_details` |
| **Table A column** | `ucd_id` |
| **Table B** | `gromo_warehouse.user_credit_details` |
| **Table B column** | `id` |
| **Join condition** | `ad.ucd_id = ucd.id` |
| **Cardinality** | Many-to-one (many account lines → one bureau pull) |
| **Recommended join type** | INNER JOIN (to resolve the bureau pull context for each account line) |
| **Confirmed by** | Data team, 2026-03-02 |

**Notes:**
- `ucd_id` on `account_details` is the FK referencing `user_credit_details.id`. Do not confuse `account_details.id` (the account line's own PK) with `account_details.ucd_id` (the FK to the bureau pull).
- **Always filter to the latest pull per `customer_uuid` in `user_credit_details` before aggregating at the user level** — otherwise account lines will be multiply-counted across monthly re-pulls.
- Standard pattern: use `MAX(user_credit_details.id) per customer_uuid` or `ROW_NUMBER()` to isolate the latest pull, then join `account_details` on `ucd_id`.

**Example:**
```sql
WITH latest_pull AS (
    SELECT customer_uuid, MAX(id) AS latest_ucd_id
    FROM gromo_warehouse.user_credit_details
    GROUP BY customer_uuid
)
SELECT
    lp.customer_uuid,
    COUNT(ad.id)                                              AS total_accounts,
    SUM(CASE WHEN ad.is_open = 1 THEN 1 ELSE 0 END)          AS open_accounts,
    COUNT(DISTINCT ad.institution)                            AS unique_lenders,
    SUM(ad.balance)                                           AS total_balance,
    SUM(COALESCE(ad.sanction_amount, ad.high_credit_amount))  AS total_sanctioned,
    MAX(ad.dpd_1m)                                            AS worst_dpd_1m
FROM latest_pull lp
JOIN gromo_warehouse.account_details ad ON ad.ucd_id = lp.latest_ucd_id
GROUP BY lp.customer_uuid;
```

---

### J-18 — `enquiry_history` → `user_credit_details` (Enquiry Rows to Bureau Pull)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table A** | `gromo_warehouse.enquiry_history` |
| **Table A column** | `ucd_id` |
| **Table B** | `gromo_warehouse.user_credit_details` |
| **Table B column** | `id` |
| **Join condition** | `eh.ucd_id = ucd.id` |
| **Cardinality** | Many-to-one (many enquiry rows → one bureau pull) |
| **Recommended join type** | INNER JOIN (to resolve the bureau pull context for each enquiry) |
| **Confirmed by** | Data team, 2026-03-02 |

**Notes:**
- Same pattern as J-17 — `ucd_id` on `enquiry_history` is the FK to `user_credit_details.id`.
- **Always filter to the latest pull per `customer_uuid` before aggregating at the user level** — same multiply-counting risk as `account_details`.
- Do not name CTEs `enquiry_history` inside queries that select from this table — it will shadow the table name. Use aliases like `enq_agg`.

**Example:**
```sql
WITH latest_pull AS (
    SELECT customer_uuid, MAX(id) AS latest_ucd_id
    FROM gromo_warehouse.user_credit_details
    GROUP BY customer_uuid
)
SELECT
    lp.customer_uuid,
    COUNT(eh.id)                                                        AS total_enquiries,
    COUNT(DISTINCT eh.enquiry_institution)                              AS unique_institutions,
    MAX(eh.enquiry_date)                                                AS most_recent_enquiry_date,
    COUNT(CASE WHEN eh.enquiry_date >= DATEADD(month, -6, CURRENT_DATE)
               THEN 1 END)                                              AS enquiries_last_6m
FROM latest_pull lp
JOIN gromo_warehouse.enquiry_history eh ON eh.ucd_id = lp.latest_ucd_id
GROUP BY lp.customer_uuid;
```

---

### J-19 — `lead_info` → `products` (Lead to Product Name)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table A** | `gromo_warehouse.lead_info` |
| **Table A column** | `productid` (MongoDB OID JSON string) |
| **Table B** | `gromo_warehouse.products` |
| **Table B column** | `_id` (MongoDB ObjectId string) |
| **Join condition** | `LEFT(SUBSTRING(li.productid::text, 10, 50), LENGTH(SUBSTRING(li.productid::text, 10, 50)) - 2) = p._id::text` |
| **Cardinality** | Many-to-one (many leads → one product) |
| **Recommended join type** | LEFT JOIN |
| **Confirmed by** | Data team, 2026-03-03 |

**Notes:**
- `lead_info.productid` stores a MongoDB OID as a JSON string: `{"$oid":"638f202b1d463ff955ce5a3e"}`. The raw ObjectId must be extracted before joining.
- `products._id` stores the raw ObjectId string: `638f202b1d463ff955ce5a3e`.
- The extraction pattern strips the JSON wrapper: `LEFT(SUBSTRING(li.productid::text, 10, 50), LENGTH(SUBSTRING(li.productid::text, 10, 50)) - 2)`.
- A small number of `products` rows are test entries (e.g. `'Kartikeya Testing'`) — consider filtering in production.

**Example:**
```sql
SELECT
    li.leadid, li.gpuid,
    p.name AS product_name,
    p.subtype AS product_category,
    p.code AS product_brand,
    li.displaystatus,
    CAST(json_extract_path_text(li.dateofsale, '$date') AS DATE) AS sale_date
FROM gromo_warehouse.lead_info li
LEFT JOIN gromo_warehouse.products p
    ON LEFT(
        SUBSTRING(li.productid::text, 10, 50),
        LENGTH(SUBSTRING(li.productid::text, 10, 50)) - 2
    ) = p._id::text
WHERE li.dateofsale IS NOT NULL AND li.dateofsale != ''
ORDER BY sale_date DESC;
```

---

### J-20 — `loan_lead_data` → `temp_lead` (Lender API Response to Temp Lead)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table A** | `gromo_warehouse.loan_lead_data` |
| **Table A column** | `lead_id` (varchar) |
| **Table B** | `gromo_warehouse.temp_lead` |
| **Table B column** | `id` (bigint — cast required) |
| **Join condition** | `lld.lead_id = CAST(tl.id AS VARCHAR)` |
| **Cardinality** | Many-to-one (many lender responses → one temp lead) |
| **Recommended join type** | INNER JOIN (to restrict to leads with at least one lender check) or LEFT JOIN from `temp_lead` (to see which leads had lender checks and which did not) |
| **Confirmed by** | Data team, 2026-03-06 |

**Notes:**
- `loan_lead_data.lead_id` is stored as varchar; `temp_lead.id` is bigint. **Always cast** `temp_lead.id` to varchar before joining.
- One `temp_lead` can have many `loan_lead_data` rows — one per lender checked. Pre-aggregate `loan_lead_data` before joining when you need lead-level or GP-level metrics (same fan-out risk pattern as J-15).
- `loan_lead_data` does not have `gpuid` — resolve GP identity by joining through `temp_lead.gp_id`.
- `loan_lead_data.customer_id` matches `temp_lead.customer_id` and `customers.customeruuid`, but the canonical join path is through `temp_lead`.

**Example:**
```sql
-- Pre-aggregate lender checks per lead, then join to temp_lead for GP context
WITH lender_summary AS (
    SELECT
        lead_id,
        COUNT(*)                                                                          AS total_lenders_checked,
        COUNT(CASE WHEN JSON_EXTRACT_PATH_TEXT(lead_meta_data, 'isEligible') = 'true'
                   THEN 1 END)                                                            AS eligible_count
    FROM gromo_warehouse.loan_lead_data
    WHERE created_at >= '2025-01-01'
      AND created_at <  '2025-02-01'
    GROUP BY lead_id
)
SELECT
    tl.gp_id,
    COUNT(DISTINCT tl.id)          AS total_temp_leads,
    SUM(ls.total_lenders_checked)  AS total_api_calls,
    SUM(ls.eligible_count)         AS total_eligible
FROM gromo_warehouse.temp_lead tl
INNER JOIN lender_summary ls
    ON ls.lead_id = CAST(tl.id AS VARCHAR)
WHERE tl.created_at >= '2025-01-01'
  AND tl.product_type IN ('Personal Loan', 'Credit Line', 'Business Loan')
GROUP BY tl.gp_id
ORDER BY total_api_calls DESC;
```

---

### J-21 — `kyc_masters` → `pan_masters` (KYC Record to PAN Details)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table A** | `gromo_warehouse.kyc_masters` |
| **Table A column** | `id` (bigint) |
| **Table B** | `gromo_warehouse.pan_masters` |
| **Table B column** | `userid` (bigint) |
| **Join condition** | `p.userid = k.id` |
| **Cardinality** | One-to-one (effectively — only 217 of 3.87M users have multiple PAN records) |
| **Recommended join type** | INNER JOIN (virtually all kyc_masters rows have a pan_masters match) |
| **Confirmed by** | Data Analytics via Redshift exploration, 2026-03-11 |

**Notes:**
- 3,874,708 rows match when joining — near-complete coverage.
- 217 users have multiple PAN records. For deduplication, filter `p.status = 'verified'` or use `ROW_NUMBER() OVER (PARTITION BY p.userid ORDER BY p.createdat DESC)`.
- This join produces PAN details (`pannumber`, `nameonpancard`, `dateofbirth`, `status`) for a KYC record.
- To resolve to a GP, chain with J-22: `kyc_masters.clientid = gromo_fintech_users.gpuid`.

**Example:**
```sql
SELECT
    k.clientid                  AS gpuid,
    k.status                    AS kyc_status,
    k.panstatus,
    p.pannumber,
    p.nameonpancard,
    p.status                    AS pan_verification_status,
    p.dateofbirth               AS pan_dob
FROM gromo_warehouse.kyc_masters k
JOIN gromo_warehouse.pan_masters p
    ON p.userid = k.id
WHERE k.clientname IN ('gromo', 'gromo_one', 'gromo_agency')
  AND p.status = 'verified'
LIMIT 100;
```

---

### J-22 — `kyc_masters` → `gromo_fintech_users` (KYC to GP Profile)

| Property | Value |
|---|---|
| **Status** | ✅ Confirmed |
| **Table A** | `gromo_warehouse.kyc_masters` |
| **Table A column** | `clientid` (varchar) |
| **Table B** | `gromo_warehouse.gromo_fintech_users` |
| **Table B column** | `gpuid` (varchar) |
| **Join condition** | `k.clientid = gfu.gpuid` |
| **Cardinality** | Many-to-one (a small number of GPs have multiple KYC records; each KYC record maps to at most one GP) |
| **Recommended join type** | INNER JOIN when resolving GP identity for KYC records; LEFT JOIN from `gromo_fintech_users` for completeness |
| **Confirmed by** | Data Analytics via Redshift exploration, 2026-03-11 |

**Notes:**
- `kyc_masters.clientid` is named `clientid`, NOT `gpuid` — but the values match `gromo_fintech_users.gpuid` for GP records.
- Only valid for GP records: always filter `clientname IN ('gromo', 'gromo_one', 'gromo_agency')`. The ~2.97M `clientname = 'loan'` records have their own ID scheme and will NOT match GPs.
- 920,941 unique `clientid` values match `gromo_fintech_users.gpuid`.
- **Primary use case:** Chain with J-21 for end-to-end PAN lookup: `gromo_fintech_users.gpuid → kyc_masters.clientid → kyc_masters.id → pan_masters.userid → pan_masters.pannumber`.

**Example (end-to-end fallback PAN lookup):**
```sql
-- Find PANs for GPs whose gromo_fintech_users.pancard is empty
SELECT
    gfu.gpuid,
    gfu.firstname || ' ' || gfu.lastname   AS gp_name,
    gfu.pancard                             AS gfu_pancard,
    p.pannumber                             AS fallback_pan,
    p.nameonpancard,
    p.status                                AS pan_status
FROM gromo_warehouse.gromo_fintech_users gfu
JOIN gromo_warehouse.kyc_masters k
    ON k.clientid = gfu.gpuid
    AND k.clientname IN ('gromo', 'gromo_one', 'gromo_agency')
JOIN gromo_warehouse.pan_masters p
    ON p.userid = k.id
WHERE (gfu.pancard IS NULL OR gfu.pancard = '')
  AND p.pannumber IS NOT NULL AND p.pannumber != '';
```

---

## Unresolved / Pending Joins

---

### U-01 — `gromo_fintech_users` / `lead_info` → `overall_gp_lead_info`

| Property | Value |
|---|---|
| **Status** | ⚠️ UNRESOLVED — `overall_gp_lead_info` not yet documented |
| **Expected join column** | `gpuid` (assumed) |
| **Expected cardinality** | One-to-one at GP level (derived summary table) |
| **Flagged** | 2026-02-18 |
| **Action required** | Confirm join column and cardinality when `overall_gp_lead_info` is documented |

---

### U-02 — `gromo_fintech_users` / `lead_info` / `customers` → `overall_lead_info`

| Property | Value |
|---|---|
| **Status** | ⚠️ UNRESOLVED — `overall_lead_info` not yet documented |
| **Expected join column** | `gpuid` (assumed — primary join path) |
| **Alternative join path noted** | `user_credit_details` docs reference joining to `overall_lead_info` via `user_credit_details.mobile_number = overall_lead_info.customer_mobile_number` — confirming that `overall_lead_info` carries a `customer_mobile_number` column. However, the preferred join path is via `customers.customeruuid` → `lead_info.customeruuid` when `customeruuid` is available. |
| **Expected cardinality** | Unknown |
| **Flagged** | 2026-02-18 |
| **Updated** | 2026-03-02 — noted `customer_mobile_number` as a known column on `overall_lead_info` |
| **Action required** | Confirm full join column set, cardinality, and grain when `overall_lead_info` is documented |

---

### U-03 — `customers` → `user_credit_details`

| Property | Value |
|---|---|
| **Status** | ✅ RESOLVED — see J-16 |
| **Resolved** | 2026-03-02 |
| **Resolution** | Join confirmed: `customers.customeruuid = user_credit_details.customer_uuid`. The underscore naming difference is a column naming convention difference only — same underlying key. See J-16 for full details and example. |

---

### U-04 — `customers` → `customers_all_info`

| Property | Value |
|---|---|
| **Status** | ⚠️ UNRESOLVED — `customers_all_info` not yet documented |
| **Expected join column** | `customeruuid` (assumed) |
| **Expected cardinality** | One-to-one (enriched version of same grain) |
| **Flagged** | 2026-02-18 |
| **Action required** | Confirm whether this is (a) a derived table built from `customers` with no live join needed, or (b) a separately maintained table that joins on `customeruuid` |

---

### U-05 — `customers` → `account_details` (UPDATED — no direct join)

| Property | Value |
|---|---|
| **Status** | ⚠️ UPDATED — no direct join exists between `customers` and `account_details` |
| **Correct join path** | `customers.customeruuid` → `user_credit_details.customer_uuid` (J-16) → `account_details.ucd_id` (J-17). There is no direct FK between `customers` and `account_details`. |
| **Flagged** | 2026-02-18 |
| **Updated** | 2026-03-02 — join path clarified; no action required (joins J-16 and J-17 cover this fully) |

---

### U-06 — `customers` → `enquiry_history` (UPDATED — no direct join)

| Property | Value |
|---|---|
| **Status** | ⚠️ UPDATED — no direct join exists between `customers` and `enquiry_history` |
| **Correct join path** | `customers.customeruuid` → `user_credit_details.customer_uuid` (J-16) → `enquiry_history.ucd_id` (J-18). There is no direct FK between `customers` and `enquiry_history`. |
| **Flagged** | 2026-02-18 |
| **Updated** | 2026-03-02 — join path clarified; no action required (joins J-16 and J-18 cover this fully) |

---

### U-07 — `lead_info` / `lead_payout_info` → `products` (Product Name Resolution)

| Property | Value |
|---|---|
| **Status** | ✅ RESOLVED — see J-19 |
| **Resolved** | 2026-03-03 |
| **Resolution** | Join confirmed: `lead_info.productid` (MongoDB OID JSON string) → `products._id` (raw ObjectId). Extract OID from JSON wrapper before joining. See J-19 for full details and example. |

---

### U-08 — All new tables → `overall_gp_info` (GP Profile / Tier / Performance)

| Property | Value |
|---|---|
| **Status** | ⚠️ UNRESOLVED — `overall_gp_info` not yet documented |
| **Affected tables** | `locked_scratch_cards`, `user_scratch_cards` (direct `gpuid`); `wallet_scratch_card_transactions`, `wallet_transactions` (via `wallet_master` → `gpuid`); `temp_lead` (via `gp_id`) |
| **Expected join column** | `gpuid` on all sides (`gp_id` on `temp_lead`) |
| **Flagged** | 2026-02-20 (updated 2026-02-23 to include `temp_lead`) |
| **Action required** | Document `overall_gp_info`, confirm join column and cardinality |

---

### U-09 — `temp_lead` → `overall_gp_info` (Temp Lead to GP Profile / Tier)

| Property | Value |
|---|---|
| **Status** | ⚠️ UNRESOLVED — `overall_gp_info` not yet documented |
| **Table A** | `gromo_warehouse.temp_lead` |
| **Table A column** | `gp_id` |
| **Expected Table B** | `gromo_warehouse.overall_gp_info` |
| **Expected join column** | `gpuid` (expected) |
| **Flagged** | 2026-02-23 |
| **Action required** | Confirm join column and resolve when `overall_gp_info` is documented |

---

### U-10 — `lead_payout_info` → `products` (Payout to Product Name)

| Property | Value |
|---|---|
| **Status** | ⚠️ PARTIALLY RESOLVED — `products` now documented; `lead_payout_info` does not have a direct `productid` column |
| **Resolution path** | Join `lead_payout_info.leadid` → `lead_info._id` (J-15), then `lead_info.productid` → `products._id` (J-19). Two-hop path. |
| **Flagged** | 2026-03-02 |
| **Updated** | 2026-03-03 — products documented; join must go through `lead_info` |

---

### U-11 — `credit_summary` → `user_credit_details`

| Property | Value |
|---|---|
| **Status** | ⚠️ UNRESOLVED — `credit_summary` not yet documented |
| **Expected Table A** | `gromo_warehouse.credit_summary` |
| **Expected Table A column** | `ucd_id` (referenced consistently in `user_credit_details`, `account_details`, and `enquiry_history` docs) |
| **Table B** | `gromo_warehouse.user_credit_details` |
| **Table B column** | `id` |
| **Expected join condition** | `credit_summary.ucd_id = user_credit_details.id` |
| **Expected cardinality** | One-to-one (one aggregated summary row per bureau pull) |
| **Flagged** | 2026-03-02 |
| **Action required** | Document `gromo_warehouse.credit_summary`, confirm join column, cardinality, and what metrics are pre-aggregated in this table vs computed from `account_details` directly |

---

*End of Joins Map. Update this file each batch — never remove or modify existing entries.*
