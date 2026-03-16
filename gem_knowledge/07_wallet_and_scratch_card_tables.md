# Wallet & Scratch Card Tables

**Database:** `gromo_warehouse` | **Engine:** Amazon Redshift
**Source:** MySQL (replicated via Airbyte CDC)
**Last Updated:** March 2026

---

## Overview — The Scratch Card & Wallet System

There are four core tables that together describe how scratch cards are issued, unlocked, and converted into real money:

```
┌─────────────────────────┐        ┌─────────────────────────┐
│   locked_scratch_cards  │        │   user_scratch_cards    │
│                         │        │                         │
│  When GroMo issues a    │──────▶ │  When a GP unlocks      │
│  scratch card to a GP,  │        │  (scratches) the card,  │
│  it is stored here in   │        │  a row is created here. │
│  a LOCKED state.        │        │  Contains scfor,        │
│                         │        │  campaign, card value.  │
└─────────────────────────┘        └────────────┬────────────┘
                                                │
                                   Unlocking triggers a credit
                                   in the SC wallet
                                                │
                                                ▼
┌─────────────────────────────────────────────────────────────┐
│            wallet_scratch_card_transactions                 │
│                                                             │
│  Records every credit (IN) and debit (OUT) in a GP's       │
│  scratch card wallet. Credits come from unlocked cards.     │
│  Debits happen when the GP transfers to bank or amount      │
│  expires. This is the financial ledger for SC money.        │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│                    wallet_transactions                      │
│                                                             │
│  SEPARATE table. Records credits and debits for normal      │
│  brand payouts (KPI earnings, GC payouts etc.) — NOT        │
│  scratch card money. If a GP does a normal payout, it is    │
│  here. If a GP uses scratch card money, it is in            │
│  wallet_scratch_card_transactions above.                    │
└─────────────────────────────────────────────────────────────┘
```

**In plain terms:**
- A GP earns a scratch card → `locked_scratch_cards` (locked)
- GP scratches / unlocks the card → `user_scratch_cards` (unlocked)
- The card value enters the GP's SC wallet → `wallet_scratch_card_transactions` (IN row)
- GP transfers SC wallet balance to bank → `wallet_scratch_card_transactions` (OUT row)
- GP earns a brand payout (e.g. KPI commission) → `wallet_transactions` (separate flow entirely)

---

## Table Index

| Table | Description | Status |
|---|---|---|
| [locked_scratch_cards](#table-locked_scratch_cards) | Scratch cards issued to GPs in locked state | ✅ Documented |
| [user_scratch_cards](#table-user_scratch_cards) | Unlocked/scratched cards — one row per card a GP has scratched | ✅ Documented |
| [wallet_scratch_card_transactions](#table-wallet_scratch_card_transactions) | Financial ledger for SC wallet — every credit and debit | ✅ Documented |
| [wallet_transactions](#table-wallet_transactions) | Financial ledger for brand payout wallet — normal GP payouts | ✅ Documented |

---

## Cross-References to Other Groups

| Related Table | Group | Join Condition |
|---|---|---|
| `gromo_fintech_users` | Users & Customers | `gpuid = gpuid` (for GP PAN card in TDS reports) |
| `overall_gp_info` | (Not yet documented) | `gpuid = gpuid` (for GP name, state, tier) |
| `wallet_master` | (Not yet documented) | `source_wallet_id = wallet_unique_id` (required to resolve GP from wallet transactions) |

---

---

# Table: locked_scratch_cards

**Full path:** `gromo_warehouse.locked_scratch_cards`
**Source system:** MySQL (replicated via Airbyte CDC)
**Grain:** One row per scratch card issued to a GP, in its locked (unclaimed) state.

## What this table is

This table is the **first step in the scratch card lifecycle**. When GroMo issues a scratch card reward to a GP — for booking a policy, completing training, a referral incentive, etc. — a row is created here in a locked state. The card stays locked until the GP opens the app and scratches it, at which point a corresponding row is created in `user_scratch_cards`.

This table tells you **what was issued and to whom**. To see whether the GP actually scratched it, join to `user_scratch_cards`. To see the financial movement after scratching, join through to `wallet_scratch_card_transactions`.

**Important: `active` is counter-intuitive:**
- `active = true` → card is still **LOCKED** (not yet scratched by GP)
- `active = false` → card has been **UNLOCKED/scratched** by GP

## Card lifecycle

```
GroMo issues reward to GP
        → Row created here (active = true = LOCKED)

GP scratches the card in app
        → active flips to false (UNLOCKED)
        → Row created in user_scratch_cards
        → Credit created in wallet_scratch_card_transactions

Card expires without being scratched
        → active remains true, expirydate has passed
```

## Active/Expired status logic

When querying card status, combine `active` and `expirydate`:

```sql
CASE
  WHEN active = false THEN 'Unlocked'
  WHEN active = true  THEN 'Locked'
END AS scratched_status,

CASE
  WHEN active = false
    AND date(TIMESTAMP 'epoch' + expirydate/1000 * INTERVAL '1 second'
             + INTERVAL '5 hours 30 minutes') >= current_date THEN 'Active'
  WHEN active = false
    AND date(TIMESTAMP 'epoch' + expirydate/1000 * INTERVAL '1 second'
             + INTERVAL '5 hours 30 minutes') < current_date  THEN 'Expired'
END AS active_status
```

---

## Column Reference

### Identity & GP

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `id` | bigint | YES | **Primary key.** Unique per locked scratch card. Referenced by `user_scratch_cards.lockedscratchcardid` as the join key. |
| `gpuid` | varchar | YES | **Direct GP identifier.** Same `gpuid` used across `overall_gp_info`, `user_scratch_cards`, and all GP tables. No join needed to resolve GP. |

### Card State

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `active` | boolean | YES | **Counter-intuitive flag.** `true` = card is still LOCKED (not yet scratched by GP). `false` = card has been UNLOCKED/scratched. Always apply this interpretation — the naming is misleading. |
| `amount` | bigint | YES | Face value of the scratch card in INR. This is the reward amount the GP receives when they scratch the card. |

### Card Classification

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `scfor` | varchar | YES | Purpose/reason the card was issued. Used for reward categorization in reports. Examples: `'BOOK_FIRST_POLICY'`, `'REFERRAL_LIFETIME_KPI_1_XXXXX'`, `'Spin Wheel Reward'`. Same field as in `user_scratch_cards`. |
| `type` | varchar | YES | Card type label. Examples: `'First Policy Reward'`, `'Policy Reward'`. Used in CASE logic (e.g. `type = 'GroMo Event Pass'`). |
| `producttype` | varchar | YES | Product type associated with the card reward. Empty string in early sample data — more populated in recent records. |
| `productname` | varchar | YES | ⚠️ NEEDS CLARIFICATION: Empty string in all observed sample rows. Possibly the product name associated with the reward. |
| `app_vertical` | varchar | YES | App vertical the card belongs to. Always `'BRAND'` in observed sample data. |
| `eventid` | varchar | YES | ⚠️ NEEDS CLARIFICATION: Event identifier associated with the card issuance. Empty string in all observed sample rows. |

### Display Content

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `title` | varchar | YES | Short display title shown to GP on the locked card. Examples: `'Get extra'`, `'Book policy & get'`, `'Book a policy'`. |
| `description` | varchar | YES | Full description shown to GP before they scratch. Example: `'Book your first policy and get additional ₹100 immediately.'` |
| `unlock_description` | varchar | YES | Congratulations message shown to GP after they scratch the card. Example: `'Congratulations! You won a reward for booking your 1st policy. Scratch below to claim.'` |
| `cta_text` | varchar | YES | Call-to-action button text. Examples: `'Book First Policy'`, `'Book A Policy'`. |
| `cta_type` | varchar | YES | Call-to-action type identifier. Example: `'create_lead'`. |
| `validfortext` | varchar | YES | ⚠️ NEEDS CLARIFICATION: Empty string in all observed sample rows. Likely display text for the card's validity period. |

### Dates

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `createdat` | timestamp | YES | **Primary date column for filtering.** Timestamp when the card was issued. Stored in UTC — add `INTERVAL '5 hours 30 minutes'` for IST. |
| `updatedat` | timestamp | YES | Last update timestamp in the source system. |
| `startdate` | bigint | YES | Card validity start date. Stored as **epoch milliseconds**. Convert: `TIMESTAMP 'epoch' + startdate / 1000 * INTERVAL '1 second' + INTERVAL '5 hours 30 minutes'`. Null in many observed rows. |
| `expirydate` | bigint | YES | Card expiry date. Stored as **epoch milliseconds**. Convert: `TIMESTAMP 'epoch' + expirydate / 1000 * INTERVAL '1 second' + INTERVAL '5 hours 30 minutes'`. |
| `extendedexpirydate` | bigint | YES | Extended expiry date if the card's validity was extended after issuance. Stored as epoch milliseconds. Null in most observed rows. |

### Card Chain / Replacement

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `previousscratchcardid` | bigint | YES | ⚠️ NEEDS CLARIFICATION: References the `id` of a prior locked card. Suggests card replacement or upgrade. Not used in any observed query. |
| `scratchcardid` | bigint | YES | ⚠️ DEPRECATED: Null in all observed rows. Not referenced in any query. Likely a legacy column. |

### Airbyte / CDC System Columns

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `_ab_cdc_cursor` | bigint | YES | Airbyte CDC internal cursor. Do not use in business logic. |
| `_ab_cdc_log_pos` | numeric | YES | MySQL binlog position. Do not use in business logic. |
| `_ab_cdc_log_file` | varchar | YES | MySQL binlog file name. Do not use in business logic. |
| `_ab_cdc_deleted_at` | varchar | YES | Airbyte CDC soft delete marker. Empty string when not deleted. |
| `_ab_cdc_updated_at` | varchar | YES | Airbyte CDC update timestamp. |
| `_airbyte_raw_id` | varchar(36) | NO | Airbyte internal UUID. Not null. Do not use in business logic. |
| `_airbyte_extracted_at` | timestamptz | NO | Timestamp when Airbyte extracted this row. Not null. |
| `_airbyte_meta` | super | NO | Airbyte metadata JSON. |

---

## Join Relationships

| Joined Table | Join Condition | Purpose | Documented? |
|---|---|---|---|
| `user_scratch_cards` | `usc.lockedscratchcardid = lsc.id AND usc.gpuid = lsc.gpuid` | Get unlock details | ✅ Documented |
| `wallet_scratch_card_transactions` | indirect via `user_scratch_cards.id = SPLIT_PART(wsc.scratchcard_id, '_', 2)` | Get financial movement | ✅ Documented |
| `overall_gp_info` | `lsc.gpuid = gi.gpuid` | Get GP name, state, tier | ⚠️ NOT YET DOCUMENTED |

---

## Known Data Quirks

1. **`active` naming is inverted** — `active = true` means LOCKED, `active = false` means UNLOCKED.
2. **`expirydate` and `startdate` are epoch milliseconds, not seconds** — always divide by 1000.
3. **`createdat` is UTC** — add `INTERVAL '5 hours 30 minutes'` for IST.
4. **`scratchcardid` is fully deprecated** — null across all rows.

---

## Example Queries

### 1. All locked (unscratched) cards for a specific GP

```sql
SELECT
    lsc.id, lsc.gpuid, lsc.scfor, lsc.type, lsc.amount,
    lsc.createdat + INTERVAL '5 hours 30 minutes' AS issued_at_ist,
    date(TIMESTAMP 'epoch' + lsc.expirydate / 1000 * INTERVAL '1 second'
         + INTERVAL '5 hours 30 minutes') AS expiry_date_ist,
    CASE WHEN lsc.active = true  THEN 'Locked'
         WHEN lsc.active = false THEN 'Unlocked' END AS card_status
FROM gromo_warehouse.locked_scratch_cards lsc
WHERE lsc.gpuid = 'T4JK7734'
ORDER BY lsc.createdat DESC;
```

### 2. Total value of cards issued by month and scfor category

```sql
SELECT
    DATE_TRUNC('month', lsc.createdat + INTERVAL '5 hours 30 minutes') AS issued_month,
    lsc.scfor,
    COUNT(*) AS cards_issued, SUM(lsc.amount) AS total_value,
    SUM(CASE WHEN lsc.active = false THEN 1 ELSE 0 END) AS cards_scratched,
    SUM(CASE WHEN lsc.active = true  THEN 1 ELSE 0 END) AS cards_still_locked
FROM gromo_warehouse.locked_scratch_cards lsc
WHERE lsc.createdat >= '2024-01-01' AND lsc.createdat < '2025-01-01'
GROUP BY 1, 2
ORDER BY 1, total_value DESC;
```

### 3. Full scratch card picture — locked card joined to unlock details and wallet transaction

```sql
SELECT
    lsc.id AS locked_sc_id, lsc.gpuid, lsc.scfor, lsc.type,
    lsc.amount AS locked_sc_amount,
    lsc.createdat + INTERVAL '5 hours 30 minutes' AS issued_at_ist,
    date(TIMESTAMP 'epoch' + lsc.expirydate / 1000 * INTERVAL '1 second'
         + INTERVAL '5 hours 30 minutes') AS expiry_date_ist,
    CASE WHEN lsc.active = true THEN 'Locked' WHEN lsc.active = false THEN 'Unlocked' END AS card_status,
    usc.id AS unlocked_sc_id,
    usc.createdat + INTERVAL '5 hours 30 minutes' AS scratched_at_ist,
    wsc.transaction_amount AS wallet_credited_amount,
    wsc.outstanding_amount AS wallet_outstanding_amount,
    wsc.isfullysettled AS fully_transferred_to_bank,
    gi.gp_full_name, gi.gp_resinding_state
FROM gromo_warehouse.locked_scratch_cards lsc
LEFT JOIN gromo_warehouse.user_scratch_cards usc
    ON usc.lockedscratchcardid = lsc.id AND usc.gpuid = lsc.gpuid
LEFT JOIN gromo_warehouse.wallet_scratch_card_transactions wsc
    ON usc.id::varchar = SPLIT_PART(wsc.scratchcard_id, '_', 2)
    AND wsc.transaction_direction = 'in'
LEFT JOIN gromo_warehouse.overall_gp_info gi ON lsc.gpuid = gi.gpuid
WHERE lsc.createdat >= '2024-01-01' AND lsc.createdat < '2025-01-01'
ORDER BY lsc.createdat DESC;
```

---

---

# Table: user_scratch_cards

**Full path:** `gromo_warehouse.user_scratch_cards`
**Source system:** MySQL (replicated via Airbyte CDC)
**Grain:** One row per scratch card that has been unlocked and made available to a GP.

## What this table is

This table is the **second step in the scratch card lifecycle**. When a locked card (from `locked_scratch_cards`) is unlocked and made available to a GP, a row is created here. The card then sits in this table in either a scratched or unscratched state.

This table is the **bridge** between the card issuance system and the financial system:
- It connects back to `locked_scratch_cards` via `lockedscratchcardid`
- It connects forward to `wallet_scratch_card_transactions` via `id`

**Important:** Not all rows have a `lockedscratchcardid` — CHAPTER and Course Completion card types appear to have been created directly without a corresponding locked card.

### `scratched` field — volume breakdown

| Value | Count | Meaning |
|---|---|---|
| `'true'` | 3,663,863 | GP has revealed/scratched the card |
| `'false'` | 402,113 | Card is available but GP has not scratched it yet |
| `''` | 1 | Data anomaly — ignore |

**Always filter `scratched = 'true'`** when you only want cards that have been claimed and credited to the GP's wallet.

### `scfor` category mapping

`scfor` is the primary field for categorizing scratch cards. The full mapping used in production reports:

| scfor pattern | Mapped category |
|---|---|
| `REFERRAL_FIRST_LEAD_%` | Referral First Lead |
| `REFERRAL_FIRST_SALE_BY_%` | Referral First Sale |
| `REFERRAL_SECOND/THIRD/FOURTH/FIFTH_SALE_BY_%` | Referral Second/Third/Fourth/Fifth Sale |
| `REFERRAL_ACCOUNT_ACTIVATION_BY_%`, `REFERRAL_LIFETIME%` | Referral Incentive |
| Contains month name (January–December) | Monthly Brand Sale |
| `%Protect%` | Gromo Protect |
| `%Income express%` | Income Express |
| `%More%` | Gromo More |
| `Spin%` | Spin The Wheel |
| `%SALE_REWARD%` | Do Sale Reward |
| `DO_THIRD_SALE` | Do Sale Reward |
| `GroMo Event Pass` | Event Pass Reward |
| `%Course Comp%` | Course Completion Reward |
| `%Winner%` | Contest Winner Reward |
| `%Dispute reward%` | Dispute Reward |
| `%Training comp%` | Training Completion |
| `Wallet Expiry Refund` | Wallet Expiry Refund |
| `REFERRAL_BOOKED_FIRST_POLICY%` | Referral First Policy Booked |
| `reactivation_offer` | Reactivation Offer |
| `₹200 IPL Bonus` | ₹200 IPL Bonus |
| All others | Others |

---

## Column Reference

### Identity & GP

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `id` | bigint | YES | **Primary key.** Unique per unlocked card. Referenced by `wallet_scratch_card_transactions` as `SPLIT_PART(scratchcard_id, '_', 2)`. |
| `gpuid` | varchar | YES | **Direct GP identifier.** Same `gpuid` used across all GP tables. |

### Card Classification

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `scfor` | varchar | YES | **Primary categorization field.** Purpose/reason the card was issued. Same field exists in `locked_scratch_cards`. |
| `campaign` | varchar | YES | Campaign name associated with the card. Often mirrors `scfor`. Empty string for CHAPTER rows. |
| `app_vertical` | varchar | YES | App vertical. Always `'BRAND'` in observed data. |

### Card State

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `scratched` | boolean | YES | Whether the GP has revealed/scratched the card. `true` = scratched and claimed. `false` = unlocked but not yet scratched. |
| `scratchcardvalue` | bigint | YES | Value revealed when card is scratched. **Represents INR for policy and referral reward cards**. For `scfor = 'CHAPTER'` and Course Completion cards, represents points/XP — NOT rupees. Always filter by `scfor` before using this as a monetary amount. |
| `scratchamounttext` | varchar | YES | UI display string shown to GP when scratching the card. Not used in business logic. |

### Event / Lead Reference

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `eventid` | varchar | YES | For policy and referral reward cards: the **lead ID** that triggered the reward. For Course Completion cards: possibly course or module ID. Empty string for CHAPTER rows. |
| `chapterid` | bigint | YES | Populated only for `scfor = 'CHAPTER'` rows (values 1, 2, 3). Null for all other card types. |

### Card Chain

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `lockedscratchcardid` | bigint | YES | Foreign key to `locked_scratch_cards.id`. **Null for CHAPTER and Course Completion rows.** |

### Dates

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `createdat` | timestamp | YES | **Primary date column.** Stored in **UTC** — add `+ INTERVAL '5 hours 30 minutes'` for IST. |
| `updatedat` | timestamp | YES | Last update timestamp. Do not use for business filtering. |

### Airbyte / CDC System Columns

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `_ab_cdc_cursor` | bigint | YES | Do not use in business logic. |
| `_ab_cdc_log_pos` | numeric | YES | Do not use in business logic. |
| `_ab_cdc_log_file` | varchar | YES | Do not use in business logic. |
| `_ab_cdc_deleted_at` | varchar | YES | Empty string when not deleted. |
| `_ab_cdc_updated_at` | varchar | YES | CDC update timestamp. |
| `_airbyte_raw_id` | varchar(36) | NO | Not null. Do not use in business logic. |
| `_airbyte_extracted_at` | timestamptz | NO | Not null. |
| `_airbyte_meta` | super | NO | Airbyte metadata JSON. |

---

## Join Relationships

| Joined Table | Join Condition | Purpose | Documented? |
|---|---|---|---|
| `locked_scratch_cards` | `usc.lockedscratchcardid = lsc.id AND usc.gpuid = lsc.gpuid` | Get locked card metadata. NULL for CHAPTER/Course Completion rows | ✅ |
| `wallet_scratch_card_transactions` | `usc.id = SPLIT_PART(wsc.scratchcard_id, '_', 2)` | Get financial movement after card was scratched | ✅ |
| `overall_gp_info` | `usc.gpuid = gi.gpuid` | Get GP name, state, tier | ⚠️ NOT YET DOCUMENTED |

---

## Known Data Quirks

1. **`scratchcardvalue` is NOT always INR** — for CHAPTER and Course Completion cards it represents points/XP (values 0–5).
2. **`lockedscratchcardid` is null for CHAPTER and Course Completion cards.**
3. **`scratched = false` rows exist (402K)** — always filter `scratched = 'true'` when you want only claimed cards.
4. **`createdat` is UTC** — always add `+ INTERVAL '5 hours 30 minutes'` for IST.
5. **Two join methods to `wallet_scratch_card_transactions`** — `SPLIT_PART(scratchcard_id, '_', 2)` and `substring(scratchcard_id, 11, 100)`. Both are equivalent. Prefer `SPLIT_PART`.

---

## Example Queries

### 1. All scratched cards for a specific GP with IST date

```sql
SELECT
    usc.id AS unlocked_sc_id, usc.gpuid, usc.scfor, usc.campaign,
    usc.scratchcardvalue, usc.scratched, usc.eventid AS lead_id,
    usc.createdat + INTERVAL '5 hours 30 minutes' AS unlocked_at_ist,
    usc.lockedscratchcardid
FROM gromo_warehouse.user_scratch_cards usc
WHERE usc.gpuid = 'T4JK7734' AND usc.scratched = 'true'
ORDER BY usc.createdat DESC;
```

### 2. Total scratch card value by scfor category for a month (reward cards only)

```sql
SELECT
    usc.scfor, usc.campaign,
    COUNT(*) AS cards_unlocked,
    SUM(CASE WHEN usc.scratched = 'true' THEN 1 ELSE 0 END) AS cards_scratched,
    SUM(CASE WHEN usc.scratched = 'true' THEN usc.scratchcardvalue ELSE 0 END) AS total_value_inr
FROM gromo_warehouse.user_scratch_cards usc
WHERE usc.createdat >= '2024-01-01' AND usc.createdat < '2024-02-01'
  AND usc.scfor NOT IN ('CHAPTER') AND usc.campaign NOT IN ('Course Completion')
GROUP BY 1, 2
ORDER BY total_value_inr DESC;
```

### 3. Full scratch card picture — unlocked card joined to locked card and wallet transaction

```sql
SELECT
    usc.id AS unlocked_sc_id, usc.gpuid, usc.scfor,
    usc.scratchcardvalue AS revealed_value, usc.scratched,
    usc.createdat + INTERVAL '5 hours 30 minutes' AS unlocked_at_ist,
    lsc.id AS locked_sc_id, lsc.amount AS locked_sc_amount,
    date(TIMESTAMP 'epoch' + lsc.expirydate / 1000 * INTERVAL '1 second'
         + INTERVAL '5 hours 30 minutes') AS locked_sc_expiry,
    wsc.transaction_amount AS wallet_credited_amount,
    wsc.outstanding_amount AS wallet_outstanding,
    wsc.isfullysettled AS fully_transferred,
    gi.gp_full_name, gi.gp_resinding_state
FROM gromo_warehouse.user_scratch_cards usc
LEFT JOIN gromo_warehouse.locked_scratch_cards lsc
    ON usc.lockedscratchcardid = lsc.id AND usc.gpuid = lsc.gpuid
LEFT JOIN gromo_warehouse.wallet_scratch_card_transactions wsc
    ON usc.id::varchar = SPLIT_PART(wsc.scratchcard_id, '_', 2)
    AND wsc.transaction_direction = 'in'
LEFT JOIN gromo_warehouse.overall_gp_info gi ON usc.gpuid = gi.gpuid
WHERE usc.scratched = 'true'
  AND usc.createdat >= '2024-01-01' AND usc.createdat < '2025-01-01'
ORDER BY usc.createdat DESC;
```

---

---

# Table: wallet_scratch_card_transactions

**Full path:** `gromo_warehouse.wallet_scratch_card_transactions`
**Source system:** MySQL (replicated via Airbyte CDC)
**Grain:** One row per wallet event (a single credit or debit movement) in a GP's scratch card wallet.

## What this table is

This table is the **financial ledger for a GP's scratch card (SC) wallet** — it records every credit and debit of scratch card money specifically.

It is **not** the same as `wallet_transactions`. The two tables cover different money pools:
- `wallet_scratch_card_transactions` — SC wallet only. Money that originated from a GP unlocking a scratch card.
- `wallet_transactions` — Brand payout wallet. Normal earnings like KPI commissions, GC payouts etc. Completely separate flow.

Credits (`in`) are created when a GP scratches/unlocks a card (sourced from `user_scratch_cards`) or earns a level bonus. Debits (`out`) are created when the GP transfers SC wallet funds to their bank account, when the amount expires unused, or when a transfer is reversed.

It does **not** contain GP identity directly — you must join to `wallet_master` on `source_wallet_id = wallet_unique_id` to resolve `gpuid`.

### Lifecycle of a scratch card in this table

```
[GP scratches card]
      -> IN row (transaction_type = 'scratchCard', scratchcard_type = 'CARD_SCRATCHED')
            outstanding_amount = transaction_amount  (nothing transferred yet)
            isfullysettled = 0

[GP transfers to bank]
      -> OUT row (transaction_type = 'transfer' or 'reward debit')
            IN row outstanding_amount decreases as amount is settled
            isfullysettled = 1 when fully settled

[Amount expires unused]
      -> OUT row (transaction_type = 'expired', scratchcard_type = 'expired')
            destination_wallet_id = 'BR_GROMO_0_0'
```

### Transaction type reference

| transaction_direction | transaction_type | scratchcard_type | Meaning | Volume (approx) |
|---|---|---|---|---|
| in | scratchCard | CARD_SCRATCHED | GP scratched a card — amount credited to SC wallet | 3.4M |
| in | levelBonus | _(empty)_ | Level-up bonus credited | 52K |
| in | scratchCard | adjustment | Negative balance adjustment credit | 27K |
| out | reward debit | PENNY_DROP | Bank transfer triggered via penny drop bank verification | 1M |
| out | expired | expired | Amount expired unused (~3 months after credit) | 845K |
| out | transfer | _(empty / transfer)_ | Direct bank transfer to GP | 381K |
| out | transfer | reversal | Transfer reversal | 64K |

---

## Column Reference

### Identity and Status

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `id` | bigint | YES | **Primary key.** Unique per row. |
| `status` | varchar | YES | Row status. Always `active` in observed data. Filter to `status = 'active'` in all queries. |
| `version` | bigint | YES | Mostly `0`, occasionally higher. Likely an optimistic locking version counter. |
| `currency` | varchar | YES | Always `INR` in observed data. |

### Wallet Identifiers

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `source_wallet_id` | varchar | YES | **GP's scratch card wallet ID.** Format: `SC_XXXXXXXX_5_NNNNNN`. Join to `wallet_master` on `wallet_unique_id` to get `gpuid`. |
| `destination_wallet_id` | varchar | YES | Destination of the funds. `SC_GROMO_0_0` = credited from GroMo platform (IN rows). `bank` = transferred to GP bank account. `BR_GROMO_0_0` = expired amount absorbed by platform. |

### Scratch Card Identifiers

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `scratchcard_id` | varchar | YES | ID of the scratch card. Format: `SCRATCHED_NNNNNN` for IN rows. Empty string for most OUT rows. To join to `user_scratch_cards`, use: `SPLIT_PART(scratchcard_id, '_', 2)` = `user_scratch_cards.id`. |
| `scratchcard_type` | varchar | YES | Type of scratch card or movement type. Values: `CARD_SCRATCHED`, `PENNY_DROP`, `expired`, `reversal`, `transfer`, `adjustment`, or empty string. |
| `scratchcard_description` | varchar | YES | Human-readable description. Examples: `"Amount credit from scratch card"`, `"Unused amount expired after 3+ months"`. |
| `scratchcard_expirydate` | timestamp | YES | Empty in all observed data. Use `expiry_applicable_date` instead. |

### Transaction Classification

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `transaction_direction` | varchar | YES | `in` = credit into GP's SC wallet. `out` = debit from GP's SC wallet. **Primary filter for separating credits from debits.** |
| `transaction_type` | varchar | YES | Nature of the transaction event. Values: `scratchCard`, `levelBonus`, `reward debit`, `expired`, `transfer`. |
| `transaction_unique_id` | varchar | YES | Composite unique transaction ID. |

### Amounts

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `transaction_amount` | numeric(38,9) | YES | **Gross amount** in INR before deductions. |
| `tds_amount` | numeric(38,9) | YES | TDS deducted. `final_amount = transaction_amount - tds_amount`. |
| `gst_amount` | numeric(38,9) | YES | GST amount. Always `0` in observed data. |
| `final_amount` | numeric(38,9) | YES | **Net amount** after TDS. |
| `outstanding_amount` | numeric(38,9) | YES | Portion not yet settled. Tracked per row, not at wallet level. |
| `expiry_amount` | numeric(38,9) | YES | Amount that has expired or is flagged for expiry. |
| `opening_balance` | numeric(38,9) | YES | SC wallet balance before this transaction. |
| `running_balance` | numeric(38,9) | YES | SC wallet balance after this transaction. |

### Settlement Status

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `isfullysettled` | bigint | YES | `1` = fully settled. `0` = partially or not yet settled. |

### Linked Transaction

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `linked_transaction_id` | varchar | YES | Cashfree or internal payment transaction ID. |
| `linked_transaction_status` | varchar | YES | Values: `success`, `SUCCESS` (inconsistent casing). Always use `lower()`. |
| `linked_transaction_reason` | varchar | YES | Key values: `expired`, `transferred`, `reversed for -`. |
| `linked_transaction_details` | varchar | YES | JSON array of settlement breakdown. |
| `third_party_transaction_id` | varchar | YES | External payment provider reference ID. |

### Dates

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `transaction_date` | timestamp | YES | **Primary date column.** Stored in **IST**. |
| `expiry_applicable_date` | timestamp | YES | Date when SC amount will expire if not transferred. |
| `created_at` | timestamp | YES | Row creation timestamp. Do not use for time filtering. |
| `updated_at` | timestamp | YES | Last update timestamp. |
| `metadata` | varchar | YES | JSON string with additional transaction context. |

### Airbyte / CDC System Columns

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `_ab_cdc_cursor` | bigint | YES | Do not use in business logic. |
| `_ab_cdc_log_pos` | numeric | YES | Do not use in business logic. |
| `_ab_cdc_log_file` | varchar | YES | Do not use in business logic. |
| `_ab_cdc_deleted_at` | varchar | YES | Empty string when not deleted. |
| `_ab_cdc_updated_at` | varchar | YES | CDC update timestamp. |
| `_airbyte_raw_id` | varchar(36) | NO | Not null. Do not use in business logic. |
| `_airbyte_extracted_at` | timestamptz | NO | Not null. |
| `_airbyte_meta` | super | NO | Airbyte metadata JSON. |

---

## Join Relationships

| Joined Table | Join Condition | Purpose | Documented? |
|---|---|---|---|
| `wallet_master` | `wsc.source_wallet_id = wm.wallet_unique_id` | Resolve `gpuid` from wallet ID | Not yet documented |
| `user_scratch_cards` | `usc.id = SPLIT_PART(wsc.scratchcard_id, '_', 2)` | Get `scfor`, campaign. IN rows only. | Documented above |
| `locked_scratch_cards` | via `user_scratch_cards.lockedscratchcardid = lsc.id` | Get locked card metadata | Documented above |
| `gromo_fintech_users` | `gpuid = gpuid` (after resolving via wallet_master) | Get GP PAN card | Documented in Users group |

---

## Known Data Quirks

1. **`linked_transaction_status` casing is inconsistent** — use `lower(linked_transaction_status)`.
2. **`scratchcard_id` is empty on OUT rows** — do not use as join key without filtering to `transaction_direction = 'in'`.
3. **`transaction_date` vs `created_at`** — for pre-April 2022 records, `created_at` is the Airbyte load date. Always use `transaction_date`.
4. **`outstanding_amount` is row-level, not wallet-level.**
5. **`scratchcard_expirydate` is deprecated** — use `expiry_applicable_date`.
6. **`third_party_transaction_id` may have a leading space** in older rows.

---

## Example Queries

### 1. All scratch card credits for a specific GP in a date range

```sql
SELECT
    wsc.id, wsc.transaction_date, wsc.transaction_amount,
    wsc.tds_amount, wsc.final_amount, wsc.outstanding_amount,
    wsc.isfullysettled, wsc.scratchcard_type, wsc.transaction_type,
    wsc.scratchcard_description, wm.gpuid
FROM gromo_warehouse.wallet_scratch_card_transactions wsc
INNER JOIN (
    SELECT DISTINCT wallet_unique_id, gpuid 
    FROM gromo_warehouse.wallet_master
) wm ON wsc.source_wallet_id = wm.wallet_unique_id
WHERE wm.gpuid = 'G12345'
  AND wsc.transaction_direction = 'in'
  AND wsc.status = 'active'
  AND wsc.transaction_date >= '2024-01-01'
  AND wsc.transaction_date <  '2024-02-01'
ORDER BY wsc.transaction_date;
```

### 2. Total amounts by GP for a month

```sql
SELECT
    wm.gpuid,
    SUM(CASE WHEN wsc.transaction_direction = 'in'  THEN wsc.transaction_amount ELSE 0 END) AS total_credited,
    SUM(CASE WHEN wsc.transaction_direction = 'out' 
             AND lower(wsc.linked_transaction_status) IN ('success','pending')
             THEN wsc.transaction_amount ELSE 0 END) AS total_transferred,
    SUM(CASE WHEN wsc.transaction_direction = 'in'  THEN wsc.outstanding_amount ELSE 0 END) AS total_outstanding,
    SUM(CASE WHEN wsc.transaction_direction = 'in'  THEN wsc.tds_amount ELSE 0 END) AS total_tds
FROM gromo_warehouse.wallet_scratch_card_transactions wsc
INNER JOIN (
    SELECT DISTINCT wallet_unique_id, gpuid 
    FROM gromo_warehouse.wallet_master
) wm ON wsc.source_wallet_id = wm.wallet_unique_id
WHERE wsc.status = 'active'
  AND wsc.transaction_date >= '2024-07-01'
  AND wsc.transaction_date <  '2024-08-01'
GROUP BY wm.gpuid
ORDER BY total_credited DESC;
```

---

---

# Table: wallet_transactions

**Full path:** `gromo_warehouse.wallet_transactions`
**Source system:** MySQL (replicated via Airbyte CDC)
**Grain:** One row per wallet event (a single credit or debit movement) in a GP's brand payout wallet.

## What this table is

This table is the **financial ledger for a GP's brand payout (BR) wallet** — it records every credit and debit of brand commission money. This is the money a GP earns when a customer they referred completes a KPI milestone (e.g. opens a savings account, gets a loan disbursed, activates a demat account).

**This is NOT the same as `wallet_scratch_card_transactions`.** The two tables cover different money pools:

| | `wallet_transactions` | `wallet_scratch_card_transactions` |
|---|---|---|
| Money type | Brand KPI commissions, GC payouts | Scratch card rewards |
| Wallet prefix | `BR_XXXXXXXX_5_NNNNNN` | `SC_XXXXXXXX_5_NNNNNN` |
| GP identifier | Via `wallet_master` join | Via `wallet_master` join |
| Key classification column | `event_description` | `scratchcard_type` |

**In the TDS report**, both tables are unioned together and labeled: `wallet_transactions` rows get type `'Brands'`, `wallet_scratch_card_transactions` rows get type `'SC'`.

---

## How to categorize transactions

The `event_description` column is the primary field:

```sql
CASE 
  WHEN event_description LIKE '%GC%'  THEN 'PAYOUT-GC'
  WHEN event_description LIKE '%KPI%' THEN 'PAYOUT-BRAND'
  ELSE 'Others'
END AS transaction_category
```

For OUT rows, the `linked_transaction_reason` field drives the category in the TDS report:

| linked_transaction_reason pattern | Category |
|---|---|
| `like '%transfer%'` or null/empty | Bank_Transfer |
| `like '%expired%'` | Expired_Amount |
| `like '%reverse%'` | Reversal |
| `like '%income%express%'` | Income_Express_Membership |
| `like '%gromo%protect%'` | Gromo_Protect_Membership |
| `like '%opms_order%'` + metadata contains `'coins'` | Coins_Purchase |
| `like '%annual%membership%'` | Annual_Fee |
| `like '%gromo%more%'` | Gromo_More_Membership |

---

## Column Reference

### Identity

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `id` | bigint | YES | **Primary key.** |
| `status` | varchar | YES | Always `'active'`. Filter to `status = 'active'`. |
| `version` | bigint | YES | Always `0`. Do not use. |
| `currency` | varchar | YES | Always `'INR'`. |

### Wallet Identifiers

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `source_wallet_id` | varchar | YES | **GP's brand wallet ID.** Format: `BR_XXXXXXXX_5_NNNNNN`. Join to `wallet_master` to get `gpuid`. |
| `destination_wallet_id` | varchar | YES | Always `'BR_GROMO_0_0'` for IN rows. |
| `transaction_unique_id` | varchar | YES | Composite unique transaction ID. |

### Event / Lead Classification

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `event_id` | varchar | YES | The lead ID that triggered this payout. Format varies by product prefix. |
| `event_type` | varchar | YES | Human-readable product name. Examples: `'Kotak 811 Savings Account'`, `'HDFC Sky Demat Account'`. |
| `event_description` | varchar | YES | **Primary classification column.** KPI milestone code. Examples: `'KPI_1'`, `'KPI_2'`, `'GC_1'`. |
| `transaction_type` | varchar | YES | Equals `event_description` in observed data. |

### Amounts

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `transaction_amount` | numeric(38,9) | YES | **Gross amount** in INR. |
| `tds_amount` | numeric(38,9) | YES | TDS deducted. Always `0` for IN rows. |
| `gst_amount` | numeric(38,9) | YES | Always `0`. |
| `final_amount` | numeric(38,9) | YES | **Net amount** after TDS. |
| `expiry_amount` | numeric(38,9) | YES | Amount expired or pending expiry. |
| `outstanding_amount` | numeric(38,9) | YES | Portion not yet settled. |
| `opening_balance` | numeric(38,9) | YES | Brand wallet balance before this transaction. |
| `running_balance` | numeric(38,9) | YES | Always `0` in observed data. |

### Settlement Status

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `isfullysettled` | bigint | YES | `1` = fully settled. `0` = not yet settled. |

### Linked Transaction

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `linked_transaction_id` | varchar | YES | Cashfree or internal payment transaction ID. |
| `linked_transaction_status` | varchar | YES | Inconsistent casing (`'success'`/`'SUCCESS'`). Always use `lower()`. |
| `linked_transaction_reason` | varchar | YES | Drives OUT transaction categorization in TDS reports. |
| `linked_transaction_details` | varchar | YES | JSON array of settlement breakdown. |
| `third_party_transaction_id` | varchar | YES | External payment provider reference. |

### Dates

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `transaction_date` | timestamp | YES | **Primary date column.** Stored in **IST**. |
| `expiry_applicable_date` | timestamp | YES | Expiry date (~3 months after `transaction_date`). |
| `created_at` | timestamp | YES | Matches `transaction_date` for normal records. |
| `updated_at` | timestamp | YES | Last update timestamp. |
| `metadata` | varchar | YES | JSON string with payout context including gpuid and leadId. |

### Airbyte / CDC System Columns

| Column | Data Type | Nullable | Description |
|---|---|---|---|
| `_ab_cdc_cursor` | bigint | YES | Do not use. |
| `_ab_cdc_log_pos` | numeric | YES | Do not use. |
| `_ab_cdc_log_file` | varchar | YES | Do not use. |
| `_ab_cdc_deleted_at` | varchar | YES | Empty string when not deleted. |
| `_ab_cdc_updated_at` | varchar | YES | CDC update timestamp. |
| `_airbyte_raw_id` | varchar(36) | NO | Not null. Do not use. |
| `_airbyte_extracted_at` | timestamptz | NO | Not null. |
| `_airbyte_meta` | super | NO | Airbyte metadata JSON. |

---

## Join Relationships

| Joined Table | Join Condition | Purpose |
|---|---|---|
| `wallet_master` | `wt.source_wallet_id = wm.wallet_unique_id` | **Required to get gpuid.** |
| `overall_gp_info` | `gpuid = gpuid` (after resolving via wallet_master) | Get GP name, email, state, tier |
| `gromo_fintech_users` | `gpuid = gpuid` (after resolving via wallet_master) | Get GP PAN card for TDS reporting |
| `wallet_scratch_card_transactions` | UNIONed (not joined) | Combined in TDS report for full wallet picture |

---

## Known Data Quirks

1. **`linked_transaction_status` casing is inconsistent** — always use `lower()`.
2. **`running_balance` is always `0`** — balance may be tracked elsewhere.
3. **`linked_transaction_details` can have mixed BR + SC entries.**
4. **Filter out internal wallet `I1OJ5690`** — use `substring(source_wallet_id, 4, 8) not in ('I1OJ5690')`.
5. **`transaction_date` is IST.**

---

## Example Queries

### 1. All brand payout credits for a specific GP

```sql
SELECT
    wt.id, wt.transaction_date, wt.event_id, wt.event_type,
    wt.event_description, wt.transaction_amount, wt.tds_amount,
    wt.final_amount, wt.outstanding_amount, wt.isfullysettled,
    wt.expiry_applicable_date, wm.gpuid
FROM gromo_warehouse.wallet_transactions wt
INNER JOIN (
    SELECT DISTINCT wallet_unique_id, gpuid
    FROM gromo_warehouse.wallet_master
) wm ON wt.source_wallet_id = wm.wallet_unique_id
WHERE wm.gpuid = 'BUR56381'
  AND wt.transaction_direction = 'in'
  AND wt.status = 'active'
  AND wt.transaction_date >= '2024-01-01'
  AND wt.transaction_date <  '2024-04-01'
ORDER BY wt.transaction_date;
```

### 2. Total brand payouts by GP and KPI type for a month

```sql
SELECT
    wm.gpuid,
    CASE
        WHEN wt.event_description LIKE '%GC%'  THEN 'PAYOUT-GC'
        WHEN wt.event_description LIKE '%KPI%' THEN 'PAYOUT-BRAND'
        ELSE 'Others'
    END AS payout_category,
    wt.event_description,
    COUNT(*) AS transactions,
    SUM(wt.transaction_amount) AS total_gross,
    SUM(wt.tds_amount) AS total_tds,
    SUM(wt.final_amount) AS total_net,
    SUM(wt.outstanding_amount) AS total_outstanding
FROM gromo_warehouse.wallet_transactions wt
INNER JOIN (
    SELECT DISTINCT wallet_unique_id, gpuid
    FROM gromo_warehouse.wallet_master
) wm ON wt.source_wallet_id = wm.wallet_unique_id
WHERE wt.transaction_direction = 'in'
  AND wt.status = 'active'
  AND substring(wt.source_wallet_id, 4, 8) NOT IN ('I1OJ5690')
  AND wt.transaction_date >= '2024-07-01'
  AND wt.transaction_date <  '2024-08-01'
GROUP BY 1, 2, 3
ORDER BY total_gross DESC;
```

### 3. Full payout detail with GP info — for TDS reporting

```sql
SELECT
    CONVERT_TIMEZONE('UTC', 'Asia/Kolkata', wt.transaction_date) AS transaction_date_ist,
    wt.transaction_direction,
    CASE
        WHEN wt.event_description LIKE '%GC%'  THEN 'PAYOUT-GC'
        WHEN wt.event_description LIKE '%KPI%' THEN 'PAYOUT-BRAND'
        ELSE 'Others'
    END AS transaction_category,
    wt.linked_transaction_id AS cashfree_payment_transaction_id,
    wt.transaction_unique_id AS wallet_transaction_id,
    wt.event_id AS lead_id,
    wt.event_type AS product_name,
    wt.transaction_amount, wt.outstanding_amount,
    wt.tds_amount, wt.final_amount, wt.expiry_applicable_date,
    wm.gpuid, gi.gp_full_name, gi.gp_email,
    gi.gp_resinding_state, gf.pancard
FROM gromo_warehouse.wallet_transactions wt
INNER JOIN (
    SELECT DISTINCT wallet_unique_id, gpuid
    FROM gromo_warehouse.wallet_master
) wm ON wt.source_wallet_id = wm.wallet_unique_id
LEFT JOIN gromo_warehouse.overall_gp_info gi ON wm.gpuid = gi.gpuid
LEFT JOIN gromo_warehouse.gromo_fintech_users gf ON wm.gpuid = gf.gpuid
WHERE wt.transaction_direction = 'in'
  AND wt.status = 'active'
  AND lower(wt.linked_transaction_status) IN ('success', 'pending')
  AND substring(wt.source_wallet_id, 4, 8) NOT IN ('I1OJ5690')
  AND wt.transaction_date >= '2024-01-01'
  AND wt.transaction_date <  '2025-01-01'
ORDER BY wt.transaction_date;
```
