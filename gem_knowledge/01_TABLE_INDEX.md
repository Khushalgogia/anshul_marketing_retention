# Table Documentation Index

Use this file to find which documentation file contains the detailed schema for a specific table.

---

## File → Table Mapping

### `04_credit_bureau_tables.md`
**Domain:** Equifax credit bureau data — bureau pulls, credit accounts, and enquiries.

| Table | Description |
|---|---|
| `user_credit_details` | One row per bureau pull per user — the central spine of all credit data |
| `account_details` | Individual credit accounts (loans, cards) within a bureau pull |
| `enquiry_history` | Credit enquiries made by lenders within a bureau pull |

**Key join:** All three share `ucd_id` → `user_credit_details.id`

---

### `05_users_and_customers_tables.md`
**Domain:** Core identity and profile tables for both user types on the platform.

| Table | Description |
|---|---|
| `customers` | End users / borrowers who apply for financial products |
| `gromo_fintech_users` | GromoPro Partners (GPs) / agents who sell products |
| `kyc_masters` | Central KYC verification record for GPs and loan applicants |
| `pan_masters` | PAN card details linked to `kyc_masters` — fallback PAN lookup |

**Key join:** `customers.customeruuid` and `gromo_fintech_users.gpuid` are the universal identity keys used across all other tables. `kyc_masters.clientid` = GPUID → `kyc_masters.id` → `pan_masters.userid` for PAN lookup.

---

### `06_leads_sales_and_products_tables.md`
**Domain:** Lead lifecycle — from OTP verification through conversion to GP payouts.

| Table | Description |
|---|---|
| `temp_lead` | Upstream temp leads created at OTP verification stage |
| `lead_info` | Full lead applications and conversions (a sale = `dateofsale` is populated) |
| `lead_payout_info` | KPI payout events per lead (one lead can have multiple KPI payouts) |
| `products` | Dimension/lookup table mapping `productid` → product name and category |
| `loan_lead_data` | Lender API responses per lead — eligibility checks and loan offers from lending partners |

**Key join chain:** `temp_lead.mapping_lead_id → lead_info.leadid`, `lead_info._id → lead_payout_info.leadid`, `lead_info.productid → products._id`, `loan_lead_data.lead_id → CAST(temp_lead.id AS VARCHAR)`

---

### `07_wallet_and_scratch_card_tables.md`
**Domain:** Financial wallet system — scratch card rewards and brand commission payouts.

| Table | Description |
|---|---|
| `locked_scratch_cards` | Scratch cards issued to GPs in locked (unclaimed) state |
| `user_scratch_cards` | Unlocked/scratched cards available to GPs |
| `wallet_scratch_card_transactions` | Financial ledger for scratch card wallet (credits & debits) |
| `wallet_transactions` | Financial ledger for brand payout wallet (KPI commissions, GC payouts) |

**Key join:** Both wallet tables require `wallet_master` to resolve `gpuid` from `source_wallet_id`.

---

## Quick Lookup: Table → File

| Table Name | File |
|---|---|
| `account_details` | `04_credit_bureau_tables.md` |
| `customers` | `05_users_and_customers_tables.md` |
| `enquiry_history` | `04_credit_bureau_tables.md` |
| `gromo_fintech_users` | `05_users_and_customers_tables.md` |
| `kyc_masters` | `05_users_and_customers_tables.md` |
| `lead_info` | `06_leads_sales_and_products_tables.md` |
| `lead_payout_info` | `06_leads_sales_and_products_tables.md` |
| `loan_lead_data` | `06_leads_sales_and_products_tables.md` |
| `locked_scratch_cards` | `07_wallet_and_scratch_card_tables.md` |
| `pan_masters` | `05_users_and_customers_tables.md` |
| `products` | `06_leads_sales_and_products_tables.md` |
| `temp_lead` | `06_leads_sales_and_products_tables.md` |
| `user_credit_details` | `04_credit_bureau_tables.md` |
| `user_scratch_cards` | `07_wallet_and_scratch_card_tables.md` |
| `wallet_scratch_card_transactions` | `07_wallet_and_scratch_card_tables.md` |
| `wallet_transactions` | `07_wallet_and_scratch_card_tables.md` |
