# Users & Customers Tables

**Database:** `gromo_warehouse` | **Engine:** Amazon Redshift
**Source:** MongoDB (synced to Redshift)
**Last Updated:** March 2026

---

## Overview

These are the **foundational identity, profile, and KYC/PAN verification tables** on the Gromo platform:

- **`customers`** — End users / borrowers who apply for financial products through Gromo
- **`gromo_fintech_users`** — GromoPro Partners (GPs) / agents who sell financial products to customers
- **`kyc_masters`** — Central KYC verification record for GPs and loan applicants (links GPUID to an internal user ID)
- **`pan_masters`** — PAN card details linked to `kyc_masters` — the **fallback PAN lookup** when `gromo_fintech_users.pancard` is empty

`customers` and `gromo_fintech_users` have one row per unique person and serve as the primary lookup for demographics, KYC, contact info, and status. `kyc_masters` and `pan_masters` are MySQL-sourced verification tables used primarily to resolve PAN numbers for GPs via the join chain: `kyc_masters.clientid` (= GPUID) → `kyc_masters.id` → `pan_masters.userid` → `pan_masters.pannumber`.

---

## Table Index

| Table | Grain | Primary Key | Source |
|---|---|---|---|
| [customers](#table-customers) | One row per unique customer | `customeruuid` | MongoDB |
| [gromo_fintech_users](#table-gromo_fintech_users) | One row per unique GP (agent) | `gpuid` | MongoDB |
| [kyc_masters](#table-kyc_masters) | One row per KYC verification record | `id` | MySQL (Airbyte CDC) |
| [pan_masters](#table-pan_masters) | One row per PAN card record | `id` | MySQL (Airbyte CDC) |

---

## Cross-References to Other Groups

| Related Table | Group | Join Condition |
|---|---|---|
| `user_credit_details` | Credit Bureau | `customers.customeruuid = user_credit_details.customer_uuid` |
| `lead_info` | Leads, Sales & Products | `customers.customeruuid = lead_info.customeruuid` |
| `overall_gp_lead_info` | (Not yet documented) | `gromo_fintech_users.gpuid = overall_gp_lead_info.gpuid` |
| `overall_lead_info` | (Not yet documented) | `gromo_fintech_users.gpuid = overall_lead_info.gpuid` |
| `locked_scratch_cards` | Wallet & Scratch Card | `gromo_fintech_users.gpuid = locked_scratch_cards.gpuid` |

## Intra-Group Cross-References

| Table A | Table B | Join Condition | Purpose |
|---|---|---|---|
| `kyc_masters` | `gromo_fintech_users` | `kyc_masters.clientid = gromo_fintech_users.gpuid` | Link KYC record to GP profile |
| `kyc_masters` | `pan_masters` | `pan_masters.userid = kyc_masters.id` | Get PAN details for a KYC record |
| `gromo_fintech_users` | `pan_masters` (via `kyc_masters`) | `gfu.gpuid = k.clientid` → `p.userid = k.id` | Fallback PAN lookup for GPs |

---

---

# Table: customers

**Full path:** `gromo_warehouse.customers`

## Overview

| Property | Value |
|---|---|
| **Full name** | `gromo_warehouse.customers` |
| **Source system** | MongoDB (synced to Redshift) |
| **Grain** | One row per unique customer |
| **Primary key** | `customeruuid` |
| **Approx. update frequency** | Near real-time (sync from MongoDB) |

**What one row represents:**
One unique customer registered on the Gromo platform. Each customer is uniquely identified by `customeruuid`. A customer may be linked to one or more Gromo Partners (GPs), captured in the `gplinked` column.

---

## Join Relationships

| This table | Join type | Other table | On | Notes |
|---|---|---|---|---|
| `customers.customeruuid` | LEFT/INNER JOIN | `lead_info.customeruuid` | `customers.customeruuid = lead_info.customeruuid` | ✅ Documented |
| `customers.customeruuid` | LEFT JOIN | `user_credit_details.customer_uuid` | `customers.customeruuid = user_credit_details.customer_uuid` | ✅ Documented |
| `customers` | — | `customers_all_info` | — | `customers` is the base table for `customers_all_info`. ⚠️ NOT YET DOCUMENTED |

---

## Column Reference

### Identity & Status

| Column | Data Type | Description |
|---|---|---|
| `customeruuid` | varchar | **Primary unique identifier for a customer.** UUID format. Used as the join key to `lead_info`, `user_credit_details`, and other tables. |
| `_id` | varchar | MongoDB internal document ID. Stored as JSON string `{"$oid":"..."}`. Not analytically useful — use `customeruuid` instead. |
| `customerstatus` | varchar | Current status of the customer. Observed values: `"Active"`. Other statuses may exist. |
| `__v` | integer | MongoDB document version key. Not analytically useful. |

### Personal Details

| Column | Data Type | Description |
|---|---|---|
| `firstname` | varchar | Customer's first name. May contain trailing spaces. |
| `middlename` | varchar | Customer's middle name. Often empty. |
| `lastname` | varchar | Customer's last name. May contain trailing spaces. |
| `prefix` | varchar | Name prefix (e.g. Mr, Mrs). Often empty. |
| `gender` | varchar | Customer's gender. Observed values: `"Male"`, `"Female"`. Empty for incomplete profiles. |
| `dob` | varchar | Date of birth. Stored as MongoDB date JSON: `{"$date": <unix_milliseconds>}`. See date extraction note below. |
| `fathername` | varchar | Customer's father's name. Often empty. |
| `emailid` | varchar | Customer's email address. May be empty or malformed for incomplete profiles. |
| `primaryphonenumber` | varchar | Customer's primary phone number. 10-digit Indian mobile number. |
| `isphonenumberverified` | boolean | Whether the primary phone number has been OTP-verified. **Note:** Despite `boolean` schema type, values are stored as strings `"true"` / `"false"` / `""`. Cast carefully. |
| `highesteducation` | varchar | Customer's highest education level. Often empty. |
| `haspassport` | varchar | Whether the customer has a passport. Often empty. |

### Address

| Column | Data Type | Description |
|---|---|---|
| `permanentaddress` | varchar | Customer's permanent address. Stored as JSON string with keys: `addressLine1`, `addressLine2`, `city`, `pincode` (integer), `state`. Empty for incomplete profiles. Extract with `JSON_EXTRACT_PATH_TEXT(permanentaddress, 'state')` etc. |
| `communicationaddress` | varchar | Customer's mailing/contact address. Same JSON structure as `permanentaddress`. Often identical to `permanentaddress`. |

### KYC & Compliance

| Column | Data Type | Description |
|---|---|---|
| `kycdetails` | varchar | KYC information stored as JSON string with keys: `isPanVerified` (boolean or null), `pan` (PAN number string). Empty for unverified customers. Extract with `JSON_EXTRACT_PATH_TEXT(kycdetails, 'pan')`. |
| `agreedtnc` | varchar | Whether the customer agreed to Terms & Conditions. Often empty. |
| `iscommconsented` | varchar | ⚠️ NEEDS CLARIFICATION: Likely communication consent flag. Observed values: `"t"` (true) and `"f"` (false). Low priority. |
| `isgromoexclusive` | boolean | ⚠️ NEEDS CLARIFICATION: Possibly indicates customer is exclusive to Gromo platform. Low priority. |
| `isbremigrated` | boolean | ⚠️ NEEDS CLARIFICATION: Possibly a BRE (Business Rules Engine) migration flag. Often empty. Low priority. |
| `iscustomergp` | varchar | ⚠️ NEEDS CLARIFICATION: Stored as string `"false"` / `"true"`. Possibly indicates whether the customer is also a Gromo Partner. |

### Financial Details

| Column | Data Type | Description |
|---|---|---|
| `financialdetails` | varchar | Customer's self-reported financial information. Stored as JSON string with keys: `incomeMode` (e.g. `"Bank Account"`, `"Cash"`), `monthlyIncome` (integer), `loanAmount` (integer), `loanTenure` (integer, months), `haveGstNumber` (boolean/null), `haveMutualFunds` (boolean/null). Empty for incomplete profiles. |
| `financialproducts` | varchar | JSON array string of financial products associated with the customer. Observed as empty array `"[]"` across all sample data — full structure of array items not yet confirmed. ⚠️ NEEDS CLARIFICATION: what product objects look like when populated. |
| `mutualfunddetails` | varchar | Customer's mutual fund portfolio summary. Stored as JSON string with confirmed key: `totalPortfolioValue` (numeric — value of portfolio in INR, e.g. `0`, `114`, `1106`). Empty string for customers with no mutual fund data. Extract with `JSON_EXTRACT_PATH_TEXT(mutualfunddetails, 'totalPortfolioValue')`. Additional keys may exist but not yet observed in samples. |

### Professional Details

| Column | Data Type | Description |
|---|---|---|
| `professionaldetails` | varchar | Customer's professional/employment information. Stored as JSON string with keys: `employmentType` (e.g. `"Salaried"`, `"Self Employed"`), `employersName` (string, optional). Empty for incomplete profiles. |

### Credit Details

| Column | Data Type | Description |
|---|---|---|
| `creditdetails` | super | Credit bureau data for the customer. Stored as JSON with keys including: `creditScore` (integer), `numberOfCards`, `creditCardMaxLimit`, `creditCardTotalLimit`, `creditCardVintage`, `accountBureauVintage`, `inquiriesIn30Days`, `inquiriesIn90Days`, `activeLoanAccounts`, `creditLimitUtilisation`, DPD fields (`dpd1Months`, `dpd2Months`, `dpd3Months`, `dpd12Months`, `dpd24Months`, `dpd36Months` and their `Max` variants), `defaultAccounts`, account count fields, loan type breakdown fields, `maxActiveLoanAmount`, `foir`, `createdAt`, `updatedAt`. Empty string for customers without bureau data. |

### GP Linkage

| Column | Data Type | Description |
|---|---|---|
| `gplinked` | super | JSON array of Gromo Partner (GP) objects this customer is linked to. A customer may be linked to multiple GPs. Each entry contains: `gpId` (GP unique identifier, e.g. `"2F5G2607"`), `isVerifiedByGP` (boolean), `isFavorite` (boolean), `isBonusCustomer` (boolean), `isFirstSaleDone` (boolean), `campaignInfo` (object with `source` and `medium`), `showCreditInfo` (boolean), `customerInfoPercentage` (integer), per-GP lead and sale counts (`totalLeadCount`, `leadCount`, `selfLeadCount`, `totalSelfLeadCount`, `selfSaleCount`, `expiredSelfLeadCount`, `rejectedSelfLeadCount`, `pendingLeadCount`, `saleCount`, `expiredLeadCount`, `rejectedLeadCount`), `createdAt`, `updatedAt`. |

> ⚠️ **ANALYST NOTE — SUPER Array Access:**
> This is a Redshift SUPER array. To query it correctly:
> 1. **Unnest:** Use `LEFT JOIN gplinked AS gl ON TRUE`.
> 2. **Extract:** Use `JSON_EXTRACT_PATH_TEXT(JSON_SERIALIZE(gl), 'gpId')` to get the GP ID as text.
> 3. **Filter:** Apply `WHERE` filters **after** extraction.
>
> **Do NOT** try to join directly on `gpId` or use standard dot notation (`gl.gpId`) — it often returns NULL/Empty due to strict Redshift SUPER typing.

### Aggregate Count Columns (Needs Clarification)

| Column | Data Type | Description |
|---|---|---|
| `leadcount` | double precision | ⚠️ NEEDS CLARIFICATION: Possibly total lead count for this customer. Often null. Relationship to per-GP counts inside `gplinked` not confirmed. |
| `salecount` | double precision | ⚠️ NEEDS CLARIFICATION: Possibly total sale count. Often null. |
| `selfleadcount` | double precision | ⚠️ NEEDS CLARIFICATION: Possibly self-generated lead count. Often null. |
| `selfsalecount` | double precision | ⚠️ NEEDS CLARIFICATION: Possibly self-generated sale count. Often null. |
| `pendingleadcount` | double precision | ⚠️ NEEDS CLARIFICATION: Possibly count of leads in pending state. Often null. |
| `expiredleadcount` | double precision | ⚠️ NEEDS CLARIFICATION: Possibly count of expired leads. Often null. |
| `expiredselfleadcount` | double precision | ⚠️ NEEDS CLARIFICATION: Possibly count of expired self-generated leads. Often null. |
| `rejectedleadcount` | double precision | ⚠️ NEEDS CLARIFICATION: Possibly count of rejected leads. Often null. |
| `rejectedselfleadcount` | double precision | ⚠️ NEEDS CLARIFICATION: Possibly count of rejected self-generated leads. Often null. |

### Timestamps

| Column | Data Type | Description |
|---|---|---|
| `createdat` | varchar | Timestamp when the customer record was created. Stored as MongoDB date JSON: `{"$date": <unix_milliseconds>}`. Use extraction pattern below. |
| `updatedat` | varchar | Timestamp of the last update to the customer record. Same format as `createdat`. |

### Metadata

| Column | Data Type | Description |
|---|---|---|
| `metadata` | varchar | Internal metadata JSON. Contains `isMigrated` (boolean) — indicates whether the record was migrated from a legacy system. |

---

## Date Extraction Pattern

Both `createdat` and `updatedat` store timestamps as MongoDB-style JSON strings. Use the following pattern to extract a readable timestamp in Redshift:

```sql
TIMESTAMP 'epoch' + (
    CAST(JSON_EXTRACT_PATH_TEXT(createdat, '$date') AS BIGINT) / 1000
) * INTERVAL '1 second'
```

To extract just the date:
```sql
CAST(
    TIMESTAMP 'epoch' + (
        CAST(JSON_EXTRACT_PATH_TEXT(createdat, '$date') AS BIGINT) / 1000
    ) * INTERVAL '1 second'
AS DATE)
```

---

## Example Queries

### 1. Filter customers created in a specific time period with state and employment type

```sql
SELECT
    customeruuid,
    primaryphonenumber,
    firstname || ' ' || lastname                                         AS full_name,
    gender,
    JSON_EXTRACT_PATH_TEXT(permanentaddress, 'state')                   AS state,
    JSON_EXTRACT_PATH_TEXT(professionaldetails, 'employmentType')       AS employment_type,
    JSON_EXTRACT_PATH_TEXT(financialdetails, 'monthlyIncome')           AS monthly_income,
    CAST(
        TIMESTAMP 'epoch' + (
            CAST(JSON_EXTRACT_PATH_TEXT(createdat, '$date') AS BIGINT) / 1000
        ) * INTERVAL '1 second'
    AS DATE)                                                             AS created_date
FROM gromo_warehouse.customers
WHERE
    CAST(
        TIMESTAMP 'epoch' + (
            CAST(JSON_EXTRACT_PATH_TEXT(createdat, '$date') AS BIGINT) / 1000
        ) * INTERVAL '1 second'
    AS DATE) BETWEEN '2025-01-01' AND '2025-03-31'
    AND customerstatus = 'Active';
```

### 2. Extract PAN and credit score for customers with verified KYC

```sql
SELECT
    customeruuid,
    primaryphonenumber,
    firstname || ' ' || lastname                            AS full_name,
    JSON_EXTRACT_PATH_TEXT(kycdetails, 'pan')              AS pan_number,
    JSON_EXTRACT_PATH_TEXT(kycdetails, 'isPanVerified')    AS is_pan_verified,
    JSON_EXTRACT_PATH_TEXT(creditdetails, 'creditScore')   AS credit_score
FROM gromo_warehouse.customers
WHERE
    JSON_EXTRACT_PATH_TEXT(kycdetails, 'isPanVerified') = 'true'
    AND customerstatus = 'Active';
```

### 3. Join customers to lead_info for lead-level analysis

```sql
SELECT
    c.customeruuid,
    c.primaryphonenumber,
    c.firstname || ' ' || c.lastname                                AS full_name,
    JSON_EXTRACT_PATH_TEXT(c.permanentaddress, 'state')            AS customer_state,
    JSON_EXTRACT_PATH_TEXT(c.professionaldetails, 'employmentType') AS employment_type,
    l.leadid,
    l.createdat                                                     AS lead_created_at
FROM gromo_warehouse.customers c
JOIN gromo_warehouse.lead_info l
    ON c.customeruuid = l.customeruuid
WHERE customerstatus = 'Active';
```

---

## Known Issues & Gotchas

1. **String booleans:** `isphonenumberverified`, `isgromoexclusive`, `iscustomergp` may be stored as string `"true"`/`"false"` despite boolean schema type. Always cast carefully or compare as strings.
2. **Incomplete profiles:** Many customers have empty strings in most columns — they were registered with only a phone number. Always account for empty string vs NULL when filtering JSON columns.
3. **MongoDB source:** `_id` and timestamp fields carry MongoDB artifact formatting (`$oid`, `$date`). Do not use `_id` as a join key — use `customeruuid`.
4. **`gplinked` is SUPER type:** Always use `LEFT JOIN gplinked AS gl ON TRUE` to unnest, then `JSON_EXTRACT_PATH_TEXT(JSON_SERIALIZE(gl), 'key')` to extract values. Do NOT use dot notation (`gl.gpId`) — it often fails silently due to strict Redshift SUPER typing. A customer can be linked to multiple GPs — the field is an array.
5. **Scalar count columns are null-heavy:** `leadcount`, `salecount` etc. are frequently null even for active customers. Meaning to be confirmed in a future session before use in analysis.

---

---

# Table: gromo_fintech_users

**Full path:** `gromo_warehouse.gromo_fintech_users`

## Overview

| Property | Value |
|---|---|
| **Schema** | `gromo_warehouse` |
| **Table** | `gromo_fintech_users` |
| **Source system** | MongoDB (synced to Redshift) |
| **One row represents** | One unique registered GromoPro (GP) user. A person cannot appear more than once. |
| **Primary identifier** | `gpuid` — use this for all joins, filters, and reporting |
| **Standard time filter** | `createdat` — GP signup date, extracted via `JSON_EXTRACT_PATH_TEXT(createdat, '$date')` |
| **Row count grain** | One row per GP, ever |

---

## ⚠️ Data Quality Notes (Read Before Querying)

1. **Boolean columns store strings, not native booleans.** Despite being declared as `boolean` in the Redshift schema, most boolean columns contain string values `"true"`, `"false"`, or `""` (empty string) — a MongoDB→Redshift sync artifact. Always handle empty strings in filters. Example: `WHERE iskycdone = 'true'` not `WHERE iskycdone = TRUE`.

2. **Date columns are MongoDB JSON strings.** `createdat`, `updatedat`, `dateofbirth`, `newusertraining_trainingslottime`, and similar date fields are stored as `{"$date":"2026-02-17T21:28:29.513Z"}`. Extract with `JSON_EXTRACT_PATH_TEXT(createdat, '$date')` and cast to `::date` or `::timestamp` as needed.

3. **`refferedby` is a typo.** The column is intentionally named `refferedby` (one 'r') in the source system. Do not attempt to correct it in queries.

4. **`perdayfaliurebankeditrequestcount` is a typo.** Column name contains "faliure" — this is the source system spelling.

5. **`phone` must be numeric string only.** No country codes (`+91`), no spaces, no dashes. Some queries cast `phone` to `BIGINT` for A/B group assignment — this will fail if the phone value contains non-numeric characters.

6. **GP full name = `firstname` + `lastname`.** Do not use `nameonpancard` as a name field — PAN is not collected from all GPs, so `nameonpancard` is frequently null or empty.

7. **`_id` and `__v` are MongoDB internals.** Ignore in all analysis.

8. **`updatedat` is not useful for analysis.** It reflects the last record modification, not any meaningful business event.

---

## Column Reference

### 🔑 Identifiers

| Column | Data Type | Description |
|---|---|---|
| `gpuid` | varchar(255) | **Primary business identifier for the GP.** Use this for all joins, filters, and reporting. Example values: `"61CI6766"`, `"H1NU1802"`, `"ABCD0001"`. |
| `_id` | varchar(24) | Internal MongoDB document ObjectId. **Ignore in analysis.** Example: `"6994d9c5fd3e000013009e3d"`. |
| `zohoid` | varchar(24) | GP's ID in the Zoho CRM system. Used for CRM-side joins. |
| `posid` | varchar(255) | GP's POS (Point of Sale) license ID, assigned during POS registration. Example: `"MQIK18020226"`. |
| `trainingregistrantid` | varchar(255) | GP's registrant ID for their assigned webinar/training session. |
| `gaid` | varchar(100) | Google Advertising ID of the GP's device, used for mobile attribution. |

---

### 👤 Personal Identity & Demographics

| Column | Data Type | Description |
|---|---|---|
| `firstname` | varchar(255) | GP's first name. |
| `lastname` | varchar(65535) | GP's last name. **Note: GP full name = `firstname` \|\| ' ' \|\| `lastname`. Do not use `nameonpancard` as a name field.** |
| `phone` | varchar(100) | GP's primary mobile number. Stored as a numeric string — no country codes, no spaces. This is the main contact identifier alongside `gpuid`. |
| `secondaryphone` | varchar(20) | GP's alternate/secondary phone number. |
| `email` | varchar(65535) | GP's email address. |
| `gender` | varchar(100) | GP's gender. |
| `dateofbirth` | varchar(50) | GP's date of birth. Stored as MongoDB JSON string — extract via `JSON_EXTRACT_PATH_TEXT(dateofbirth, '$date')`. Example raw value: `{"$date":"1993-10-31T00:00:00Z"}`. |
| `qualification` | varchar(255) | GP's highest educational qualification. Example values: `"Graduate"`, `"Post Graduate"`, `"10th pass"`. |
| `annualincome` | varchar(255) | GP's self-reported annual income bracket. Example values: `"2–5L"`, `"No income"`, `"0–2L"`. |
| `language` | varchar(255) | GP's preferred app language. Example values: `"en"`, `"hi"`. |

---

### 🏠 Address

| Column | Data Type | Description |
|---|---|---|
| `permanentaddress_country` | varchar(255) | Country from GP's permanent address. Note: only country is captured for permanent address — city/state/pincode are not stored. |
| `communicationaddress_country` | varchar(255) | Country from GP's communication/mailing address. |
| `communicationaddress_state` | varchar(255) | State from GP's communication address. Example values: `"GUJARAT"`, `"MADHYA PRADESH"`, `"ODISHA"`. |
| `communicationaddress_city` | varchar(65535) | City from GP's communication address. |
| `communicationaddress_pincode` | integer | PIN code from GP's communication address. Note: in sample data this sometimes appears as a comma-formatted number (e.g. `"362,225"` = pincode 362225). |

---

### 💼 Professional Details

| Column | Data Type | Description |
|---|---|---|
| `professionaldetails_profession` | varchar(255) | GP's specific profession as self-reported. Example values: `"Business Owner"`, `"Student"`, `"Financial Advisor/ CA"`, `"Sales & Marketing"`. |
| `professionaldetails_professiongroup` | varchar(255) | Broader profession category that the specific profession maps to. Example values: `"Small Merchant"`, `"Finance Agent"`, `"Student"`, `"Sales Professional"`. |
| `professionaldetails_workexperience` | varchar(255) | GP's self-reported work experience (years or range). Frequently empty. |

---

### 🏦 Bank Details

| Column | Data Type | Description |
|---|---|---|
| `bank_accountnumber` | varchar(255) | GP's bank account number. Used for payout processing. |
| `bank_accountholdername` | varchar(255) | Name registered on the GP's bank account. |
| `bank_ifsccode` | varchar(255) | IFSC code of the GP's bank branch (Indian Financial System Code — uniquely identifies a bank branch in India). |
| `bank_bankcity` | varchar(255) | City where the GP's bank branch is located. |
| `bank_bankbranch` | varchar(255) | Name of the GP's bank branch. |
| `bank_verifiedpennydrop` | boolean | Whether the bank account was successfully verified via penny drop (a small test credit transaction used to confirm account validity). |
| `bank_bankverificationfailedreason` | varchar(255) | Reason provided when bank verification failed. Empty if verification succeeded. |

---

### 🪪 PAN & KYC

| Column | Data Type | Description |
|---|---|---|
| `pancard` | varchar(255) | GP's PAN card number. Frequently empty — PAN is not collected from all GPs. |
| `nameonpancard` | varchar(255) | GP's legal name as printed on their PAN card. **Do not use as a general name field** — null/empty for GPs who have not submitted PAN. |
| `pancardverified` | boolean | Whether the GP's PAN card was successfully verified. |
| `panverificationattempts` | integer | Number of times the GP attempted PAN verification. |
| `panmismatchattempts` | integer | Number of times PAN verification failed due to a name mismatch between submitted name and PAN records. |
| `suggestedpandata` | varchar(255) | System-suggested PAN data returned when a mismatch was detected during verification. |
| `iskycdone` | boolean | Whether the GP has completed the KYC process. ⚠️ NEEDS CLARIFICATION: exact definition of "KYC complete" in Gromo's onboarding funnel not yet confirmed. |
| `iskycvideodone` | boolean | Whether the GP has completed the KYC video step. |
| `kycdetailverifiednew` | varchar(255) | KYC verification status field (newer implementation). ⚠️ NEEDS CLARIFICATION: possible values and meaning not yet confirmed. |
| `enableoptionalkycsupport` | boolean | Whether the optional KYC support feature is enabled for this GP. |
| `showkycdonemodal` | boolean | UI flag — whether to show the KYC completion modal to this GP. Internal app logic flag. |

---

### 🖥️ POS (Point of Sale)

| Column | Data Type | Description |
|---|---|---|
| `posid` | varchar(255) | GP's POS license ID. See Identifiers section above. |
| `posstatus` | varchar(255) | Current status of the GP's POS application. Example value: `"pending"`. ⚠️ NEEDS CLARIFICATION: full list of possible values and their meanings not yet confirmed. |
| `posskip` | boolean | Whether the GP skipped the POS step during onboarding. |

---

### 📣 Acquisition & Attribution

| Column | Data Type | Description |
|---|---|---|
| `leadsource` | varchar(255) | How the GP was acquired at a high level. Example values: `"App"`. |
| `source` | varchar(255) | Marketing source that drove the GP's install. Example values: `"google-play"`, `"WhatsApp"`. |
| `medium` | varchar(255) | Marketing medium. Example values: `"organic"`. |
| `campaign` | varchar(255) | Marketing campaign name attributed to this GP's registration. Example values: `"Direct Playstore"`, `"new pos"`, `"locked_scratch_card"`. |
| `platform` | varchar(255) | Device platform the GP registered on. Example values: `"android"`. |
| `refferedby` | varchar(255) | The `gpuid` of the GP who referred this user. Used for referral chain analysis via self-join. **Note: column name is a typo (one 'r') — this is the source system spelling, do not alter.** NULL if GP was not referred. |

---

### 📊 Activity & Performance Counts

| Column | Data Type | Description |
|---|---|---|
| `disbursedloancount` | integer | Cumulative number of loans disbursed by this GP. |
| `issuedpolicycount` | integer | Cumulative number of insurance policies issued by this GP. |
| `accountopenedcount` | integer | Cumulative number of bank accounts opened by this GP for customers. |
| `selfaccountopenedcount` | integer | Number of bank accounts the GP opened for themselves (self-leads). |
| `salecount` | varchar(255) | Total sales count for this GP. ⚠️ Note: stored as varchar despite being a count — may need casting. |
| `referralearning` | integer | Total earnings accrued by this GP from referrals. ⚠️ NEEDS CLARIFICATION: unit (rupees, paise, or other) not yet confirmed. |
| `numberofmiscellaneousleads` | integer | Count of miscellaneous leads submitted by this GP for customers. |
| `numberofmiscellaneousselfleads` | integer | Count of miscellaneous leads this GP submitted for themselves. |
| `disputevideowatchcount` | integer | Number of dispute-related videos watched by this GP. |
| `loginstreakcount` | integer | GP's current consecutive daily login streak count. |
| `lastaccountleaddate` | varchar(50) | Date of the GP's most recent account-related lead. ⚠️ NEEDS CLARIFICATION: exact format (ISO string, MongoDB JSON, plain date) not yet confirmed from data. |

---

### 🎓 Training & Onboarding

| Column | Data Type | Description |
|---|---|---|
| `istrainingslotbooked` | boolean | Whether the GP has booked a training slot. |
| `isuserattendance` | boolean | Whether the GP attended their assigned training session. |
| `istrainingmsgsentbeforeonehour` | boolean | Whether a reminder message was sent to the GP 1 hour before their training. |
| `joinurl` | varchar(255) | Zoom/webinar URL for the GP to join their training session. |
| `newusertraining_bannerurl` | varchar(255) | Banner image URL displayed for the new user training session. |
| `newusertraining_isaddedreminder` | boolean | Whether a calendar/push reminder was added for the new user training. |
| `newusertraining_istraininglive` | boolean | Whether the new user training is currently live at time of record. |
| `newusertraining_istrainingmissed` | boolean | Whether the GP missed their new user training session. |
| `newusertraining_istrainingslotbooked` | boolean | Whether the GP has booked a slot specifically for the new user training program. |
| `newusertraining_joinurl` | varchar(255) | Join URL specific to the new user training session (may differ from `joinurl`). |
| `newusertraining_numattending` | varchar(255) | Number of attendees registered for the training session. |
| `newusertraining_trainingslottime` | varchar(50) | Scheduled date and time of the new user training slot. Stored as MongoDB JSON string — extract via `JSON_EXTRACT_PATH_TEXT(newusertraining_trainingslottime, '$date')`. |
| `newusertraining_webinarid` | integer | Webinar ID for the new user training session (used to identify the specific Zoom webinar). |
| `newusertraining_willjoin` | boolean | Whether the GP indicated they intend to join the new user training. |

---

### 🌐 GP Profile & Website

| Column | Data Type | Description |
|---|---|---|
| `gpwebsite` | varchar(255) | URL of the GP's personal Gromo sales website. Example: `"sales.gromo.in/gp-website/g/Degs2Z4whetH5jeyzCXST"`. |
| `activewebsite` | boolean | Whether the GP's personal website is currently active. |
| `websiteqrimage` | varchar(255) | URL of the QR code image generated for the GP's website. Hosted on S3. |
| `profilepicture` | varchar(50000) | URL of the GP's profile picture. |
| `profilepicturestatus` | varchar(255) | Status of the GP's profile picture (e.g. approval state). ⚠️ NEEDS CLARIFICATION: possible values not yet confirmed. |
| `visitingcardtemplateid` | integer | ID of the visiting card template selected by the GP. |
| `isvisitingcardcompleted` | boolean | Whether the GP has completed setting up their visiting card. |
| `firstvisitingcardshare` | boolean | Whether the GP has shared their visiting card at least once. |
| `firstchallanlinkshare` | boolean | Whether the GP has shared a challan link for the first time. |
| `firstresourceclicked` | boolean | Whether the GP has clicked on their first resource in the app. |
| `contestlink` | varchar(255) | URL link for a contest the GP is participating in. |
| `contestrank` | varchar(255) | GP's current rank in an active contest. |

---

### ✅ Onboarding Stage & Verification

| Column | Data Type | Description |
|---|---|---|
| `stage` | varchar(255) | GP's current onboarding stage. Example values: `""` (not started), `"basic"`. ⚠️ NEEDS CLARIFICATION: full stage progression (e.g. basic → verified → active) not yet confirmed. |
| `isprofilecompleted` | boolean | Whether the GP's profile is marked as complete. ⚠️ NEEDS CLARIFICATION: exact definition of "complete" within the onboarding funnel not yet confirmed. |
| `basicdetailverifiednew` | varchar(255) | Verification status of the GP's basic details (newer implementation field). ⚠️ NEEDS CLARIFICATION: possible values not yet confirmed. |
| `accountdetailverifiednew` | varchar(255) | Verification status of the GP's account details (newer implementation field). ⚠️ NEEDS CLARIFICATION: possible values not yet confirmed. |
| `useraccountverified` | boolean | Whether the GP's overall account has been verified. |
| `accountverificationattempt` | integer | Number of times the GP attempted account verification. |
| `accounttrainingvideowatch` | varchar(1100) | Tracks which account setup training videos the GP has watched. Likely stored as a JSON array or delimited list. |
| `accountfirstvideowatched` | boolean | Whether the GP has watched the first account-related training video. |
| `newonboarding` | boolean | Whether the GP is enrolled in the newer onboarding flow (as opposed to legacy). |
| `showcoachmarks` | boolean | UI flag — whether to show in-app coach marks (tooltips) to this GP. |
| `istncaccepted` | boolean | Whether the GP has accepted the Terms & Conditions. |
| `isinsuranceenable` | boolean | Whether insurance products are enabled for this GP. |
| `bankkycdisabledtext` | varchar(255) | Text message shown to the GP when bank KYC is disabled for their account. Empty if not applicable. |

---

### 🤝 Partner & CRM

| Column | Data Type | Description |
|---|---|---|
| `partnertype_gptype` | varchar(255) | GP's partner tier/type as assigned by Gromo. Example value: `"Basic"`. |
| `ownercrmid` | varchar(24) | CRM ID of the relationship manager or owner assigned to this GP. |
| `ownername` | varchar(255) | Name of the relationship manager or owner assigned to this GP. |
| `isorganicinfluencer` | boolean | Whether the GP is classified as an organic influencer. |
| `isinfluencer` | boolean | Whether the GP is classified as an influencer (broader flag, distinct from `isorganicinfluencer`). |
| `isagencyuser` | boolean | Whether this GP is an **agency owner** (runs an agency with sub-agents under them). ⚠️ **Not fully reliable alone** — ~428 GPs with `isagencyuser = False` still have agency leads in `lead_info`. To reliably identify agency owners, use two signals: `isagencyuser = True` **OR** the GP's `gpuid` appears in `lead_info` with non-empty `memberid`. |
| `isagencywebsiteenabled` | boolean | Whether the agency website feature is enabled for this GP. |

---

### 📱 App & Device

| Column | Data Type | Description |
|---|---|---|
| `appinstalled` | boolean | Whether the Gromo app is currently installed on the GP's device. |
| `installstatusupdatedat` | bigint | Timestamp of the last app install status update. Stored as Unix epoch milliseconds. Example: `1710009096767` = March 2024. |
| `versioncode` | integer | App version code currently installed on the GP's device. Example: `407`. |
| `platform` | varchar(255) | Device platform. See Acquisition section above. |
| `istruecallerverified` | boolean | Whether the GP's phone number was verified via Truecaller. |
| `otpverified` | boolean | Whether the GP's phone number was verified via OTP at registration. |
| `generateotpflag` | boolean | Whether OTP generation has been flagged/triggered for this GP's session. Internal app flag. |
| `captureuxcam` | boolean | Whether UXCam session recording is enabled for this GP (used for UX research). |
| `preferredproduct` | varchar(50000) | List of financial products the GP prefers to sell. Stored as a JSON array string. Example: `"[]"` (empty), or a list of product names. |

---

### ⚙️ System & Internal Flags

| Column | Data Type | Description |
|---|---|---|
| `__v` | integer | MongoDB document version key. **Ignore in analysis.** |
| `updatedat` | varchar(50) | Timestamp of last record modification. **Ignore in analysis** — does not correspond to a meaningful business event. |
| `isnewuser` | boolean | Whether the GP is considered a new user by the system. |
| `isgprestricted` | boolean | Whether the GP's account has been restricted. |
| `showrestrictedmessage` | boolean | UI flag — whether to display an account restriction message to this GP. |
| `hookdisabled` | boolean | ⚠️ NEEDS CLARIFICATION: meaning and use case not yet confirmed. |
| `whatsappconsent` | boolean | Whether the GP has given consent to receive WhatsApp communications from Gromo. |
| `unsubscribecommunication` | boolean | Whether the GP has unsubscribed from Gromo communications. |
| `showrating` | boolean | UI flag — whether to show the app rating prompt to this GP. |
| `showgchomepagedialog` | boolean | UI flag — whether to show a GC (Gold Coin) homepage dialog to this GP. |
| `gcclaimexpiryday` | integer | ⚠️ NEEDS CLARIFICATION: likely related to Gold Coin reward expiry, stored as days since Unix epoch, but meaning not yet confirmed. |
| `enablesupportforeditbank` | boolean | Whether the in-app support option to edit bank details is enabled for this GP. |
| `enableeditbankdetails` | boolean | Whether the GP is permitted to edit their bank details. |
| `isbankdetailsedited` | boolean | Whether the GP has edited their bank details at least once. |
| `isbankverificationticketsuccess` | boolean | Whether a bank verification support ticket raised for this GP was resolved successfully. |
| `isbankeditrequestinprogress` | boolean | Whether a bank edit request is currently in progress for this GP. |
| `bankdetailseditattempts` | integer | Number of times the GP has attempted to edit their bank details. |
| `bankdetailscheckerattempts` | integer | Number of times the bank details checker process was run for this GP. |
| `perdaysuccessbankeditrequestcount` | integer | Count of successful bank edit requests for this GP today (resets daily). |
| `perdayfaliurebankeditrequestcount` | integer | Count of failed bank edit requests for this GP today (resets daily). **Note: "faliure" is a typo in the source system column name — do not correct in queries.** |
| `iscontactsadded` | boolean | Whether the GP has added contacts from their phone into the app. |

---

### 📅 Dates

| Column | Data Type | Description |
|---|---|---|
| `createdat` | varchar(50) | **GP signup/registration date.** This is the standard column for filtering by when a GP joined. Stored as MongoDB JSON string. Extract with `JSON_EXTRACT_PATH_TEXT(createdat, '$date')` and cast as needed. Example raw: `{"$date":"2026-02-17T21:28:29.513Z"}`. |
| `updatedat` | varchar(50) | Last record modification timestamp. **Ignore in analysis.** See System flags section. |
| `dateofbirth` | varchar(50) | GP's date of birth. MongoDB JSON string format. Extract with `JSON_EXTRACT_PATH_TEXT(dateofbirth, '$date')`. |
| `lastaccountleaddate` | varchar(50) | Date of GP's last account-related lead. ⚠️ NEEDS CLARIFICATION: exact format not yet confirmed. |
| `newusertraining_trainingslottime` | varchar(50) | Scheduled time of new user training slot. MongoDB JSON string format. See Training section. |
| `installstatusupdatedat` | bigint | App install status update timestamp in Unix epoch milliseconds. See App & Device section. |

---

## Join Relationships

| Relationship | Join Condition | Notes |
|---|---|---|
| **Self-join (referral chain)** | `referral.refferedby = referrer.gpuid` | Join the table to itself to traverse referral relationships. Alias one side as the referred GP and the other as the referrer. |
| **→ `overall_gp_lead_info`** | `overall_gp_lead_info.gpuid = gromo_fintech_users.gpuid` | Derived master table containing GP-level summary metrics. ⚠️ NOT YET DOCUMENTED. |
| **→ `overall_lead_info`** | `overall_lead_info.gpuid = gromo_fintech_users.gpuid` | Derived master table containing lead and sales transaction data. ⚠️ NOT YET DOCUMENTED. |
| **→ `sheet1`** | `sheet1.string_value = gromo_fintech_users.gpuid` | One-off ad-hoc import — not a stable table. ⚠️ SKIP — AD-HOC IMPORT. |

---

## Example Queries

### 1. Filter GPs who signed up in a given time period

```sql
-- GPs who registered from 1 Jan 2025 onwards
SELECT
    gpuid,
    firstname || ' ' || lastname                                    AS gp_name,
    phone,
    partnertype_gptype,
    campaign,
    source,
    JSON_EXTRACT_PATH_TEXT(createdat, '$date')::date                AS signup_date
FROM gromo_warehouse.gromo_fintech_users
WHERE
    JSON_EXTRACT_PATH_TEXT(createdat, '$date')::timestamp >= '2025-01-01'
ORDER BY signup_date DESC;
```

---

### 2. Count GPs registered per month, broken down by campaign

```sql
SELECT
    DATE_TRUNC('month', JSON_EXTRACT_PATH_TEXT(createdat, '$date')::timestamp)  AS signup_month,
    campaign,
    COUNT(DISTINCT gpuid)                                                         AS gp_count
FROM gromo_warehouse.gromo_fintech_users
WHERE
    JSON_EXTRACT_PATH_TEXT(createdat, '$date')::timestamp >= '2025-01-01'
GROUP BY 1, 2
ORDER BY 1 DESC, 3 DESC;
```

---

### 3. Referral chain — for each referred GP, show who referred them

```sql
-- Find GPs referred by others, along with their referrer's details
-- Filter to GPs whose referrer joined from Dec 2025 onwards
SELECT
    referred.gpuid                                                              AS referred_gpuid,
    referred.phone                                                              AS referred_phone,
    referred.firstname || ' ' || referred.lastname                             AS referred_name,
    JSON_EXTRACT_PATH_TEXT(referred.createdat, '$date')::date                  AS referred_signup_date,
    referrer.gpuid                                                              AS referrer_gpuid,
    referrer.phone                                                              AS referrer_phone,
    referrer.firstname || ' ' || referrer.lastname                             AS referrer_name,
    JSON_EXTRACT_PATH_TEXT(referrer.createdat, '$date')::date                  AS referrer_signup_date
FROM gromo_warehouse.gromo_fintech_users AS referred
INNER JOIN gromo_warehouse.gromo_fintech_users AS referrer
    ON referred.refferedby = referrer.gpuid
WHERE
    referred.refferedby IS NOT NULL
    AND JSON_EXTRACT_PATH_TEXT(referrer.createdat, '$date')::date >= '2025-12-01'
ORDER BY referred_signup_date DESC;
```

---

### 4. Reliably identify agency owner GPs (two-signal approach)

`isagencyuser` flag alone misses ~428 agency owners. Use both signals:

```sql
SELECT 
    gfu.gpuid,
    gfu.firstname || ' ' || gfu.lastname AS gp_name,
    gfu.phone,
    CASE 
        WHEN gfu.isagencyuser = True THEN 'Yes'
        WHEN li_check.has_agency_leads = 1 THEN 'Yes'
        ELSE 'No'
    END AS is_agency_owner
FROM gromo_warehouse.gromo_fintech_users gfu
LEFT JOIN (
    SELECT gpuid, 1 AS has_agency_leads
    FROM gromo_warehouse.lead_info
    WHERE memberid IS NOT NULL AND memberid != ''
    GROUP BY gpuid
) li_check ON li_check.gpuid = gfu.gpuid;
```

---

### 5. Find which agency a sub-agent belongs to / list all sub-agents of an agency

```sql
-- Find the agency owner for a specific sub-agent (by their member ID)
SELECT DISTINCT gpuid AS agency_owner_gpuid
FROM gromo_warehouse.lead_info
WHERE memberid = 'SUB_AGENT_ID_HERE';

-- List all sub-agents working under a specific agency owner
SELECT DISTINCT memberid AS sub_agent_id
FROM gromo_warehouse.lead_info
WHERE gpuid = 'AGENCY_OWNER_GPUID_HERE'
  AND memberid IS NOT NULL AND memberid != '';
```

---

## Columns Pending Clarification

The following columns have been deferred and should be updated as their meanings are confirmed:

| Column | Status |
|---|---|
| `stage` | ⚠️ Full stage progression values not confirmed |
| `posstatus` | ⚠️ Full list of possible values not confirmed |
| `isprofilecompleted` | ⚠️ Exact definition within onboarding funnel not confirmed |
| `iskycdone` | ⚠️ Exact definition of KYC completion not confirmed |
| `hookdisabled` | ⚠️ Meaning and use case not confirmed |
| `gcclaimexpiryday` | ⚠️ Meaning (likely Gold Coin reward expiry in days-since-epoch) not confirmed |
| `basicdetailverifiednew` | ⚠️ Possible values not confirmed |
| `accountdetailverifiednew` | ⚠️ Possible values not confirmed |
| `kycdetailverifiednew` | ⚠️ Possible values not confirmed |
| `profilepicturestatus` | ⚠️ Possible values not confirmed |
| `referralearning` | ⚠️ Unit (rupees, paise, other) not confirmed |
| `lastaccountleaddate` | ⚠️ Exact storage format not confirmed |

---

---

# Table: kyc_masters

**Full path:** `gromo_warehouse.kyc_masters`

## Overview

| Property | Value |
|---|---|
| **Full name** | `gromo_warehouse.kyc_masters` |
| **Source system** | MySQL (synced to Redshift via Airbyte CDC) |
| **Grain** | One row per KYC verification record |
| **Primary key** | `id` (bigint) |
| **Row count** | ~3.95 million |
| **Approx. update frequency** | Near real-time (CDC sync) |

**What one row represents:**
One KYC verification record for a user. The user can be a GP (`clientname = 'gromo'`), a loan applicant (`clientname = 'loan'`), or from other channels (`gromo_one`, `gromo_agency`). The `clientid` column holds the GPUID for GP records — use this to link to `gromo_fintech_users.gpuid`.

> ⚠️ **KEY INSIGHT — `clientid` IS THE GPUID:** This table does not have a column called `gpuid`. The column `clientid` serves as the GP identifier and matches `gromo_fintech_users.gpuid`. However, only ~921K of ~3.93M unique `clientid` values match GPs — the remaining ~3M are loan applicant KYC records (`clientname = 'loan'`) with their own ID scheme.

---

## Join Relationships

| This table | Join type | Other table | On | Notes |
|---|---|---|---|---|
| `kyc_masters.clientid` | LEFT/INNER JOIN | `gromo_fintech_users.gpuid` | `kyc_masters.clientid = gromo_fintech_users.gpuid` | Only valid for `clientname IN ('gromo', 'gromo_one', 'gromo_agency')` rows |
| `kyc_masters.id` | LEFT/INNER JOIN | `pan_masters.userid` | `pan_masters.userid = kyc_masters.id` | Primary join to get PAN details — 3.87M rows match |

---

## Column Reference

### Identity & Keys

| Column | Data Type | Description |
|---|---|---|
| `id` | bigint | **Primary key.** Unique auto-increment ID for each KYC record. Referenced by `pan_masters.userid`. |
| `clientid` | varchar | **User identifier — equivalent to GPUID for GP records.** Matches `gromo_fintech_users.gpuid` when `clientname = 'gromo'`. For `clientname = 'loan'`, this holds a different ID scheme (loan applicant IDs). |
| `clientname` | varchar | **Source system identifier.** Determines which platform the KYC record belongs to. See value reference below. |

### KYC Verification Status

| Column | Data Type | Description |
|---|---|---|
| `status` | varchar | Overall KYC verification status. Values: `'verified'` (696K), `'pending'` (3.26M). |
| `panstatus` | varchar | PAN card verification status. See value reference below. |
| `bankstatus` | varchar | Bank account verification status. See value reference below. |
| `namematchstatus` | varchar | Name matching verification status. See value reference below. |
| `istncaccepted` | boolean | Whether the user accepted Terms & Conditions during KYC. |

### Timestamps

| Column | Data Type | Description |
|---|---|---|
| `createdat` | timestamp | When the KYC record was created. Proper timestamp — no JSON extraction needed. |
| `updatedat` | timestamp | When the KYC record was last updated. |

### Metadata (Ignore in Analysis)

| Column | Data Type | Description |
|---|---|---|
| `_ab_cdc_cursor` | bigint | Airbyte CDC pipeline cursor — not for analysis. |
| `_ab_cdc_log_pos` | numeric | Airbyte CDC log position — not for analysis. |
| `_ab_cdc_log_file` | varchar | Airbyte CDC log file — not for analysis. |
| `_ab_cdc_deleted_at` | varchar | Airbyte CDC soft-delete timestamp — not for analysis. |
| `_ab_cdc_updated_at` | varchar | Airbyte CDC update timestamp — not for analysis. |
| `_airbyte_raw_id` | varchar | Airbyte raw record ID — not for analysis. |
| `_airbyte_extracted_at` | timestamptz | Airbyte extraction timestamp — not for analysis. |
| `_airbyte_meta` | super | Airbyte metadata JSON — not for analysis. |

---

## Value References

### `clientname` (Source System)

| Value | Count | Meaning |
|---|---|---|
| `loan` | ~2,970,805 | Loan applicant KYC (non-GP) |
| `gromo` | ~920,807 | Standard GP KYC |
| `gromo_one` | ~51,931 | GromoOne channel KYC |
| `gromo_agency` | ~8,445 | Agency GP KYC |

### `panstatus`

| Value | Count | Meaning |
|---|---|---|
| `verified` | ~2,902,877 | PAN successfully verified |
| `not_verified_name` | ~725,340 | PAN verification failed — name mismatch |
| `pending` | ~215,461 | Verification in progress |
| `not_verified_name_dob` | ~61,499 | PAN verification failed — name and DOB mismatch |
| `not_verified_dob` | ~27,115 | PAN verification failed — DOB mismatch |
| `rejected` | ~19,695 | PAN verification rejected |
| `not_verified` | ~1 | Generic not-verified (rare) |

### `bankstatus`

| Value | Count | Meaning |
|---|---|---|
| `not_required` | ~3,031,182 | Bank verification not required for this record |
| `verified` | ~766,695 | Bank account verified |
| `pending` | ~123,977 | Bank verification in progress |
| `not_verified` | ~16,866 | Bank verification failed |
| `rejected` | ~13,268 | Bank verification rejected |

### `namematchstatus`

| Value | Count | Meaning |
|---|---|---|
| `not_required` | ~2,979,250 | Name matching not required |
| `verified` | ~737,349 | Name match verified |
| `pending` | ~205,317 | Name matching in progress |
| `rejected` | ~30,072 | Name match rejected |

---

## Use Case Routing

| Question | Use this table |
|---|---|
| Does a GP have a KYC record? What is its verification status? | ✅ Filter `clientname IN ('gromo', 'gromo_one', 'gromo_agency')`, join on `clientid = gpuid` |
| Get PAN number for a GP (fallback when `gromo_fintech_users.pancard` is empty) | ➡️ Join to `pan_masters` on `pan_masters.userid = kyc_masters.id` |
| KYC verification funnel (pending → verified) | ✅ Group by `status`, `panstatus`, `bankstatus` |
| How many loan applicants completed KYC? | ✅ Filter `clientname = 'loan'` |

---

## Example Queries

### 1. Check KYC status for a specific GP

```sql
SELECT
    k.clientid     AS gpuid,
    k.status       AS kyc_overall_status,
    k.panstatus,
    k.bankstatus,
    k.namematchstatus,
    k.createdat    AS kyc_created
FROM gromo_warehouse.kyc_masters k
WHERE k.clientid = 'A24D2335'
  AND k.clientname IN ('gromo', 'gromo_one', 'gromo_agency');
```

### 2. PAN verification status breakdown for GPs

```sql
SELECT
    panstatus,
    COUNT(*) AS gp_count
FROM gromo_warehouse.kyc_masters
WHERE clientname IN ('gromo', 'gromo_one', 'gromo_agency')
GROUP BY panstatus
ORDER BY gp_count DESC;
```

---

## Known Issues & Gotchas

1. **`clientid` is NOT named `gpuid`** — despite holding GPUID values for GP records. Always use `clientid` in queries.
2. **Only ~921K of ~3.93M clientids are GPUIDs** — the majority (`clientname = 'loan'`) are loan applicant IDs. Always filter by `clientname` when working with GP data.
3. **~26K duplicate `clientid` values exist** (3.95M rows but 3.93M distinct clientids) — a small number of users have more than one KYC record.
4. **Timestamps are proper timestamps** — unlike MongoDB-synced tables, no JSON extraction is needed for `createdat`/`updatedat`.
5. All `_airbyte_*` and `_ab_cdc_*` columns are pipeline metadata — not for analysis.

---

---

# Table: pan_masters

**Full path:** `gromo_warehouse.pan_masters`

## Overview

| Property | Value |
|---|---|
| **Full name** | `gromo_warehouse.pan_masters` |
| **Source system** | MySQL (synced to Redshift via Airbyte CDC) |
| **Grain** | One row per PAN card record |
| **Primary key** | `id` (bigint) |
| **Row count** | ~3.87 million |
| **Approx. update frequency** | Near real-time (CDC sync) |

**What one row represents:**
One PAN card record linked to a `kyc_masters` record via `userid = kyc_masters.id`. Contains the actual PAN number (`pannumber`), name on PAN card, date of birth, and verification status. This is the **primary fallback source for PAN numbers** when `gromo_fintech_users.pancard` is empty.

> ⚠️ **THIS TABLE HAS NO DIRECT GPUID COLUMN.** To resolve a PAN to a GP, you must join through `kyc_masters`: `pan_masters.userid → kyc_masters.id → kyc_masters.clientid` (= GPUID).

---

## Join Relationships

| This table | Join type | Other table | On | Notes |
|---|---|---|---|---|
| `pan_masters.userid` | INNER JOIN | `kyc_masters.id` | `pan_masters.userid = kyc_masters.id` | Primary and only join path — 3.87M rows match |

---

## Column Reference

### Identity & Keys

| Column | Data Type | Description |
|---|---|---|
| `id` | bigint | **Primary key.** Unique auto-increment ID for each PAN record. |
| `userid` | bigint | **FK to `kyc_masters.id`.** Links this PAN record to the parent KYC verification record. |

### PAN Details

| Column | Data Type | Description |
|---|---|---|
| `pannumber` | varchar | **PAN card number.** Standard 10-character Indian PAN format (e.g. `BRBPV7470G`). 100% populated. |
| `nameonpancard` | varchar | Legal name as printed on the PAN card. 100% populated (only 9 rows empty). |
| `dateofbirth` | timestamp | Date of birth associated with PAN verification. 99.7% populated. |

### Verification & Source

| Column | Data Type | Description |
|---|---|---|
| `status` | varchar | PAN verification status. Values mirror `kyc_masters.panstatus`. See value reference below. |
| `source` | varchar | Source system that triggered the PAN record. Values: `'BRANDS'` (3.87M), `'INSURANCE'` (1.2K). |
| `manualentry` | boolean | Whether the PAN was entered manually (vs auto-extracted). |
| `suggesteddata` | varchar | System-suggested PAN data returned on verification mismatch. Often empty. |
| `pandetailsupdatedby` | varchar | Identifier of who/what updated the PAN details. Only 2,243 rows populated (0.1%). |
| `metadata` | varchar | Additional metadata JSON. Often NULL. |

### Timestamps

| Column | Data Type | Description |
|---|---|---|
| `createdat` | timestamp | When the PAN record was created. Proper timestamp. |
| `updatedat` | timestamp | When the PAN record was last updated. |

### Metadata (Ignore in Analysis)

| Column | Data Type | Description |
|---|---|---|
| `_ab_cdc_cursor` | bigint | Airbyte CDC pipeline cursor — not for analysis. |
| `_ab_cdc_log_pos` | numeric | Airbyte CDC log position — not for analysis. |
| `_ab_cdc_log_file` | varchar | Airbyte CDC log file — not for analysis. |
| `_ab_cdc_deleted_at` | varchar | Airbyte CDC soft-delete timestamp — not for analysis. |
| `_ab_cdc_updated_at` | varchar | Airbyte CDC update timestamp — not for analysis. |
| `_airbyte_raw_id` | varchar | Airbyte raw record ID — not for analysis. |
| `_airbyte_extracted_at` | timestamptz | Airbyte extraction timestamp — not for analysis. |
| `_airbyte_meta` | super | Airbyte metadata JSON — not for analysis. |

---

## Value Reference: `status`

| Value | Count | Meaning |
|---|---|---|
| `verified` | ~2,903,004 | PAN successfully verified |
| `not_verified_name` | ~725,359 | PAN verification failed — name mismatch |
| `pending` | ~138,007 | Verification in progress |
| `not_verified_name_dob` | ~61,499 | Verification failed — name and DOB mismatch |
| `not_verified_dob` | ~27,122 | Verification failed — DOB mismatch |
| `rejected` | ~19,698 | PAN verification rejected |
| `not_verified` | ~19 | Generic not-verified (rare) |

---

## Use Case Routing

| Question | Use this table |
|---|---|
| What is a GP's PAN number (when `gromo_fintech_users.pancard` is empty)? | ✅ Join through `kyc_masters`: `pan_masters.userid = kyc_masters.id`, then `kyc_masters.clientid = gpuid` |
| Name on PAN card for a GP (legal name verification) | ✅ `nameonpancard` — join through `kyc_masters` |
| PAN verification status | ✅ `status` column |
| Date of birth from PAN verification | ✅ `dateofbirth` column |
| How many PANs are verified vs pending vs failed? | ✅ Group by `status` |

---

## Example Queries

### 1. End-to-end PAN lookup for a GP (fallback when gromo_fintech_users.pancard is empty)

```sql
-- Given a GPUID, find PAN via kyc_masters → pan_masters
SELECT
    k.clientid                  AS gpuid,
    p.pannumber,
    p.nameonpancard,
    p.status                    AS pan_verification_status,
    p.dateofbirth               AS pan_dob,
    p.source
FROM gromo_warehouse.kyc_masters k
JOIN gromo_warehouse.pan_masters p
    ON p.userid = k.id
WHERE k.clientid = 'A24D2335'
  AND k.clientname IN ('gromo', 'gromo_one', 'gromo_agency');
```

### 2. Bulk fallback PAN lookup — find PANs missing from gromo_fintech_users

```sql
-- Find GPs whose pancard is empty in gromo_fintech_users but available via pan_masters
SELECT
    gfu.gpuid,
    gfu.firstname || ' ' || gfu.lastname   AS gp_name,
    gfu.pancard                             AS gfu_pancard,
    p.pannumber                             AS pan_from_pan_masters,
    p.nameonpancard,
    p.status                                AS pan_verification_status
FROM gromo_warehouse.gromo_fintech_users gfu
JOIN gromo_warehouse.kyc_masters k
    ON k.clientid = gfu.gpuid
    AND k.clientname IN ('gromo', 'gromo_one', 'gromo_agency')
JOIN gromo_warehouse.pan_masters p
    ON p.userid = k.id
WHERE (gfu.pancard IS NULL OR gfu.pancard = '')
  AND p.pannumber IS NOT NULL AND p.pannumber != '';
```

### 3. Combined PAN lookup — prefer gromo_fintech_users, fall back to pan_masters

```sql
-- Priority PAN lookup: gromo_fintech_users.pancard first, then pan_masters.pannumber
SELECT
    gfu.gpuid,
    gfu.firstname || ' ' || gfu.lastname   AS gp_name,
    COALESCE(
        NULLIF(gfu.pancard, ''),
        p.pannumber
    )                                       AS resolved_pan,
    CASE
        WHEN gfu.pancard IS NOT NULL AND gfu.pancard != '' THEN 'gromo_fintech_users'
        WHEN p.pannumber IS NOT NULL AND p.pannumber != ''  THEN 'pan_masters'
        ELSE 'NOT FOUND'
    END                                     AS pan_source
FROM gromo_warehouse.gromo_fintech_users gfu
LEFT JOIN gromo_warehouse.kyc_masters k
    ON k.clientid = gfu.gpuid
    AND k.clientname IN ('gromo', 'gromo_one', 'gromo_agency')
LEFT JOIN gromo_warehouse.pan_masters p
    ON p.userid = k.id;
```

---

## Known Issues & Gotchas

1. **No direct GPUID column** — must join through `kyc_masters` to resolve GP identity.
2. **217 users have multiple PAN records** — use `ROW_NUMBER()` or pick `status = 'verified'` to deduplicate when needed.
3. **`pannumber` is 100% populated** — every row has a PAN. However, not all are `status = 'verified'`. Filter by `status = 'verified'` for highest confidence PANs.
4. **`source` is almost entirely `'BRANDS'`** (99.97%) — the `'INSURANCE'` source accounts for only 1,242 rows.
5. **Timestamps are proper timestamps** — no JSON extraction needed.
6. All `_airbyte_*` and `_ab_cdc_*` columns are pipeline metadata — not for analysis.
