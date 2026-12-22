# REQ-006: Enterich Record to Report — Requirement Specification

| Meta | Value |
| :- | :- |
| **Status** | Baselined |
| **Version** | 1.1 |
| **Date** | 2026-12-22 |
| **Next case key** | D103 |
| **Author** | loxy (drafted with Claude) |

## Intended Use

The operations of the general ledger of the assigned company: the chart of accounts, cost centres, journal entries, the General Ledger and the Trial Balance. The agent reads them and prepares drafts of journal entries (accruals, corrections, reclassifications, bookings from a bank line), which a person reviews and submits.

Out of scope: drafts of journal entries of any voucher type other than Journal Entry; amounts with a third decimal place, as currencies of 3 places (such as KWD) book them; period closing; changing the chart of accounts or cost centres.

Read [REQ-001](req-001-core.md) first: it holds the personas, user stories and terms, and the rules every operation follows.

## User Stories

The personas (REQ-001-P1 the operator, REQ-001-P3 the bookkeeper and others) are [REQ-001's](req-001-core.md#personas).

- REQ-006-P1-1. As the operator, I need the agent to answer questions from the ledger and the trial balance, so that I see balances and movements without building reports.
- REQ-006-P3-1. As the bookkeeper, I need the agent to prepare balanced journal entry drafts with the right accounts, so that I only review and submit.

## Requirement Rules

- SHALL = mandatory · SHOULD = recommended · MAY = optional
- Every SHALL verifiable (test / benchmark / inspection / analysis)
- One requirement = one idea

## URS — Functional

#### REQ-006-URS-F001: Read the ledger

**Description**: The agent SHALL be able to read the accounts and cost centres, the journal entries with their rows, and the General Ledger and Trial Balance of the assigned company.

**Related User Stories**: REQ-006-P1-1, REQ-006-P3-1 | **Refines**: REQ-001-URS-F001 | **Rationale**: Every draft needs exact account and cost centre names.

#### REQ-006-URS-F002: Prepare journal entries

**Description**: The agent SHALL be able to create and change drafts of journal entries of the voucher type Journal Entry, and SHALL NOT change drafts of any other voucher type.

**Related User Stories**: REQ-006-P3-1 | **Refines**: REQ-001-URS-F002 | **Rationale**: The voucher type is a label: the accounts decide the booking, and a booking against a bank account is reconciled the same way whatever its type. Other types carry special meaning (Opening Entry, Inter Company Journal Entry) or are made by ERPNext itself.

## PRS — Functional

#### REQ-006-PRS-F001: Accounts and cost centres

**Description**: Enterich SHALL offer `list_accounts` and `list_cost_centers` as the catalogue below defines them.

**Related URS**: REQ-006-URS-F001

**Definition of Done**:

- D001 `list_accounts` sends ERPNext exactly the catalogued fields, filters and order.
- D002 `list_accounts` returns each record with exactly the catalogued fields.
- D003 `root_type` sends exactly its filter.
- D004 An account's number is searchable.
- D005 An account's name is searchable.
- D006 Another company's account isn't returned.
- D007 A group account is returned only with `include_groups`.
- D008 A disabled account is returned only with `include_disabled`.
- D009 `list_cost_centers` sends ERPNext exactly the catalogued fields, filters and order.
- D010 `list_cost_centers` returns each record with exactly the catalogued fields.
- D011 Another company's cost centre isn't returned.
- D012 A group cost centre is returned only with `include_groups`.
- D013 A disabled cost centre is returned only with `include_disabled`.
- Verification: test.

#### REQ-006-PRS-F002: Journal entry reads

**Description**: Enterich SHALL offer `list_journal_entries` and `get_journal_entry` as the catalogue below defines them.

**Related URS**: REQ-006-URS-F001

**Definition of Done**:

- D014 `list_journal_entries` sends ERPNext exactly the catalogued fields and order, and a filter for each input given.
- D015 `list_journal_entries` returns each record with exactly the catalogued fields.
- D016 `get_journal_entry` returns exactly the catalogued fields, with the entry's rows.
- D017 `voucher_type` accepts exactly ERPNext v16's voucher types (see the catalogue) and refuses any other value.
- Verification: test.

#### REQ-006-PRS-F003: General Ledger

**Description**:

- **Report**: Enterich SHALL offer `report_general_ledger` as the catalogue below defines it, for at most 366 days per call, both dates included.
- **Inputs**: Enterich SHALL check a given `account` (of the assigned company) and `party` as name inputs (REQ-001-PRS-F009) before the report.
- **Summary rows and totals**: Enterich SHALL take ERPNext's opening, total and closing rows by their position, not their label, and SHALL refuse as a faulty answer one whose first row or last two rows aren't such rows (they have no posting date), or that has fewer than three rows; `opening` and `closing` come from ERPNext's rows, `totals` are Enterich's sums of the debit and credit of all entries, with `balance` their debit less their credit (REQ-001's ERPNext calls).
- **Balance**: Enterich SHALL return each row's `balance` only when `account` or `party` is given, the only case in which ERPNext counts the balance before `from_date`.
- **Currency**: Enterich SHALL name in `currency` the currency of the amounts: the account's or party's when ERPNext shows the amounts in it, else the company's.

**Related URS**: REQ-006-URS-F001

**Definition of Done**:

- D018 Report: The report call carries exactly the fixed filters of the ERPNext calls table, and a filter for each input given.
- D019 Report: Each row is returned with exactly the catalogued fields.
- D020 Report: A `party` without `party_type` is refused naming `party_type`, without a call to ERPNext.
- D021 Report: A range of 366 days, both dates included, is answered.
- D022 Report: A range of 367 days, both dates included, is refused before any ERPNext call.
- D023 Balance: With `account` given, the rows' `balance` is ERPNext's.
- D024 Balance: With `party` given, the rows' `balance` is ERPNext's.
- D025 Balance: Without either `account` or `party` given, the rows' `balance` is null.
- D026 Summary rows and totals: Without either `account` or `party` given, `opening` holds the opening entries.
- D027 Summary rows and totals: With `account` given, `opening` and `closing` hold ERPNext's opening and closing rows.
- D028 Summary rows and totals: ERPNext's opening, total and closing rows aren't among the rows, whatever language their labels are in.
- D029 Summary rows and totals: Entries of 0.1 and 0.2 debit and 0.4 credit, on an opening balance of 1,000, give `totals` of 0.3 debit, 0.4 credit and −0.1 `balance`.
- D030 Currency: An account in another currency than the company's returns its amounts with that `currency`.
- D031 Currency: A party whose amounts ERPNext shows in another currency than the company's returns them with that `currency`.
- D032 Currency: When ERPNext shows the amounts in no other currency of the account or party, `currency` is the company's.
- D033 Inputs: An unknown account is refused naming the input, before the report.
- D034 Inputs: Another company's account is refused naming the input, before the report.
- D035 Inputs: An unknown party is refused naming the input, before the report.
- D036 Summary rows and totals: An answer whose first row has a posting date, so isn't a summary row, is refused as a faulty answer.
- D037 Summary rows and totals: An answer whose last row has a posting date, so isn't a summary row, is refused as a faulty answer.
- D038 Summary rows and totals: An answer whose last row but one has a posting date, so isn't a summary row, is refused as a faulty answer.
- D039 Report: The report's columns match ERPNext v16, and the filters of the inputs take effect there.
- D099 Summary rows and totals: An answer of fewer than three rows is refused as a faulty answer.
- D097 Report: The fixed filter `include_default_book_entries` is named as ERPNext v16's report names it (inspection)
- Verification: test and inspection.

#### REQ-006-PRS-F004: Trial Balance

**Description**: Enterich SHALL offer `report_trial_balance` as the catalogue below defines it, finding the fiscal year from the dates itself as ERPNext does: among enabled fiscal years, those assigned to the assigned company first, then those assigned to no company. Enterich SHALL leave ERPNext's total row out of the rows, and SHALL refuse an answer without one as a faulty answer.

**Related URS**: REQ-006-URS-F001

**Definition of Done**:

- D040 The report call carries exactly the fixed filters of the ERPNext calls table.
- D041 Each row is returned with exactly the catalogued fields.
- D042 With `show_zero_values`, the report call asks ERPNext for accounts without values.
- D043 Dates in one fiscal year return its trial balance with `fiscal_year` named.
- D044 Dates in no fiscal year are refused.
- D045 Dates in two fiscal years are refused.
- D046 A disabled fiscal year doesn't count.
- D047 A fiscal year assigned to the company and to others counts.
- D048 A fiscal year assigned only to other companies doesn't count.
- D049 A fiscal year assigned to the company comes before one assigned to no company.
- D050 ERPNext's total row isn't among the rows.
- D051 An answer without ERPNext's total row is refused as a faulty answer.
- D052 `totals` are Enterich's sums over the root accounts' rows, as decimals.
- D053 The report's columns match ERPNext v16, and the filters of the inputs take effect there.
- D098 The fixed filters `with_period_closing_entry_for_opening`, `with_period_closing_entry_for_current_period`, `include_default_book_entries` and `show_net_values` are named as ERPNext v16's report names them (inspection)
- Verification: test and inspection.

#### REQ-006-PRS-F005: Journal entry drafts

**Description**: Enterich SHALL offer `create_draft_journal_entry` and `update_draft_journal_entry` as the catalogue below defines them.

- **Rows**: Enterich SHALL send each row's `debit` and `credit` as `debit_in_account_currency` and `credit_in_account_currency`.
- **Posting date**: Enterich SHALL send `posting_date` on every create (ERPNext sets none itself).
- **Voucher type**: Enterich SHALL refuse an update of a draft whose voucher type isn't Journal Entry, as REQ-001-PRS-F003 refuses a kind its area spec rules out.
- **Currency**: Enterich SHALL refuse an update of a draft with `multi_currency` set: Enterich changes only journal entries in the company's currency.

**Related URS**: REQ-006-URS-F002

**Definition of Done**:

- D054 Rows: A create sends exactly the catalogued fields, its rows with the account-currency fields and never with `debit` or `credit`.
- D055 Rows: An update sends exactly the given fields and `modified`, its rows with the account-currency fields and never with `debit` or `credit`.
- D056 Posting date: A create without `posting_date` sends today in the configured time zone.
- D057 Voucher type: An update of a Bank Entry draft is refused naming `name` and the voucher type Journal Entry, without a write.
- D058 Voucher type: An update of a submitted Bank Entry is refused naming `name` and the voucher type Journal Entry, without a write.
- D059 Voucher type: An update of a Bank Entry draft whose `modified` is stale is refused naming `name` and the voucher type Journal Entry, without a write.
- D060 Voucher type: An update of an Opening Entry draft is refused naming `name` and the voucher type Journal Entry, without a write.
- D061 Voucher type: An update of a submitted Opening Entry is refused naming `name` and the voucher type Journal Entry, without a write.
- D062 Voucher type: An update of an Opening Entry draft whose `modified` is stale is refused naming `name` and the voucher type Journal Entry, without a write.
- D063 Voucher type: An update of another company's journal entry, whatever its voucher type, answers as for a name that doesn't exist (REQ-001-PRS-F009), without a write.
- D064 Currency: An update of a draft with `multi_currency` set is refused naming `name`, without a write.
- D101 A create returns the draft with exactly the catalogued fields.
- Verification: test.

#### REQ-006-PRS-F006: Journal entry rules

**Description**:

- **Rules**: Enterich SHALL refuse, without a write, a journal entry create or update whose resulting draft breaks a rule:

  - each row has exactly one of `debit` and `credit` above 0;
  - the rows' debits and credits are equal: given rows as exact decimals; when an update gives none, the draft's total debit and total credit as ERPNext saved them;
  - `party_type` and `party` come together; `reference_type` and `reference_name` come together;
  - `cheque_no` and `cheque_date` come together (ERPNext refuses a number without a date at every save, a date without a number on submit).

  A rule the given inputs break by themselves is refused before any ERPNext call; one that takes the saved draft, after reading it. On an update, the rule on `cheque_no` and `cheque_date` is always checked after reading the draft. The rules on single rows apply to the given rows; ERPNext checks the saved ones itself.

- **Clearing**: Clearing `cheque_no` SHALL clear `cheque_date` too.

**Related URS**: REQ-006-URS-F002, REQ-001-URS-F006

**Definition of Done**:

- D065 Rules: A create with a row that has both `debit` and `credit` is refused naming the row and the rule, without a call to ERPNext.
- D066 Rules: A create with a row that has neither `debit` nor `credit` is refused naming the row and the rule, without a call to ERPNext.
- D067 Rules: A create with a row whose only amount is 0 is refused naming the row and the rule, without a call to ERPNext.
- D068 Rules: A create whose debits and credits differ by 0.01 is refused naming `accounts` and both sums, without a call to ERPNext.
- D069 Rules: A create with debits of 0.1 and 0.2 and a credit of 0.3 goes through.
- D070 Rules: A create with a row that has `party` without `party_type` is refused naming the row and the rule, without a call to ERPNext.
- D071 Rules: A create with a row that has `party_type` without `party` is refused naming the row and the rule, without a call to ERPNext.
- D072 Rules: A create with a row that has `reference_name` without `reference_type` is refused naming the row and the rule, without a call to ERPNext.
- D073 Rules: A create with a row that has `reference_type` without `reference_name` is refused naming the row and the rule, without a call to ERPNext.
- D074 Rules: A create with `cheque_no` without `cheque_date` is refused naming `cheque_date` and the rule, without a call to ERPNext.
- D075 Rules: A create with `cheque_date` without `cheque_no` is refused naming `cheque_no` and the rule, without a call to ERPNext.
- D076 Rules: An update whose given rows' debits and credits differ is refused naming `accounts` and both sums, without a call to ERPNext.
- D077 Rules: An update giving `cheque_no` to a draft without a `cheque_date` is refused naming `cheque_date` and the rule, without a write.
- D078 Clearing: An update with `cheque_no` set to an empty string sends both `cheque_no` and `cheque_date` cleared.
- D079 Rules: An update giving `cheque_date` to a draft with a `cheque_no` goes through.
- D080 Rules: An update giving `cheque_date` to a draft without a `cheque_no` is refused naming `cheque_no` and the rule, without a write.
- D081 Rules: An update without `accounts` of a draft whose saved totals differ is refused naming `accounts` and both totals, without a write.
- D082 Rules: An update of a draft with a `cheque_date` but no `cheque_no`, giving neither, is refused naming `cheque_no` and the saved date, without a write.
- D096 Rules: An update with an empty `cheque_no` and a `cheque_date` is refused naming `cheque_no` and the rule, without a write.
- D100 Rules: An update giving a row that breaks a rule on single rows is refused naming the row and the rule, without a call to ERPNext.
- Verification: test.

#### REQ-006-PRS-F007: Duplicate match for journal entries

**Description**: For REQ-001-PRS-F005, a journal entry create SHALL match a draft of the assigned company with the same posting date (the given one, or today) and the same rows (account, debit, credit, in any order). In a currency with fewer than 2 decimal places, ERPNext saves rounded amounts, which a repeated create given with decimals doesn't match.

**Related URS**: REQ-006-URS-F002, REQ-001-URS-F007

**Definition of Done**:

- D083 A create matching an existing draft, with its rows in another order, is refused naming it.
- D084 A create goes through where the only journal entry with the same posting date and rows is a submitted one.
- D085 A create goes through where the draft with the same posting date and rows is another company's.
- D086 A create that differs from an existing draft in a row goes through.
- D087 A create that differs from an existing draft in the date goes through.
- D088 A create repeated with amounts of two decimal places is refused naming the first draft.
- D089 A create with an amount of three decimal places is refused as input, naming the row's `debit` or `credit`.
- D090 A create giving an account in another letter case matches the draft's rows of the stored account (REQ-001-PRS-F027).
- D091 A create giving an account without its accents matches the draft's rows of the stored account (REQ-001-PRS-F027).
- D102 The duplicate check sends ERPNext exactly the catalogued call.
- Verification: test.

#### REQ-006-PRS-F008: Totals ERPNext rounded

**Description**: A journal entry create or update result SHOULD carry a warning, added to the draft (REQ-001-PRS-F015), when ERPNext saved total debit and total credit that differ: it rounds each row to the currency's precision, which in some currencies has fewer than the 2 decimal places a row may have, and checks the balance only on submit.

**Related URS**: REQ-006-URS-F002, REQ-001-URS-F009

**Definition of Done**:

- D092 In a currency without decimal places, a create with rows of 10.4 and 5.4 against 15.8, balanced as given, saved by ERPNext as 15 against 16 (each row rounded to whole units), returns a warning naming both totals, added to the draft.
- D093 An update to such rows returns the warning too, added to the draft.
- D094 A create saved with equal totals returns no such warning.
- D095 An update saved with equal totals returns no such warning.
- Verification: test.

## Operation Catalogue

REQ-001's [Operation Conventions](req-001-core.md#operation-conventions) apply.

### Reads

| Operation | Inputs | Returns per record |
| :- | :- | :- |
| `list_accounts` | `search` (ID, account name, account number), `root_type` (Asset, Liability, Equity, Income, Expense), `include_groups`, `include_disabled`, `limit`, `offset` | `name`, `account_number`, `account_name`, `root_type`, `account_type`, `parent_account`, `is_group`, `disabled` |
| `list_cost_centers` | `search` (ID, cost centre name, number), `include_groups`, `include_disabled`, `limit`, `offset` | `name`, `cost_center_number`, `cost_center_name`, `parent_cost_center`, `is_group`, `disabled` |
| `list_journal_entries` | `state` (draft, submitted, cancelled), `voucher_type` (one of ERPNext v16's voucher types, below), `from_date`, `to_date`, `limit`, `offset` | `name`, `voucher_type`, `posting_date`, `total_debit`, `total_credit`, *`user_remark`*, `docstatus`, `owner`, `modified` |
| `get_journal_entry` | **`name`** | as above, plus *`cheque_no`*, `cheque_date`, `accounts` \[`account`, `account_currency`, `party_type`, `party`, `debit_in_account_currency`, `credit_in_account_currency`, `cost_center`, `reference_type`, `reference_name`, *`user_remark`*\], `url`, `truncated` |
| `report_general_ledger` | **`from_date`**, **`to_date`** (at most 366 days, both included), `account`, `party_type` (Customer, Supplier), `party`, `voucher_no`, `limit`, `offset` | `opening`, rows \[`posting_date`, `account`, `debit`, `credit`, `balance`, `voucher_type`, `voucher_no`, `party_type`, `party`, *`against`*, *`remarks`*\], `totals`, `closing`, `currency`; `opening`, `totals` and `closing` each {`debit`, `credit`, `balance`}; `currency` the amounts' currency, the company's unless ERPNext switched to the account's or party's |
| `report_trial_balance` | **`from_date`**, **`to_date`** (within one fiscal year), `show_zero_values` (default false), `limit`, `offset` | `fiscal_year`, rows \[`account`, `account_name` (number and name, as ERPNext shows it), `parent_account`, `is_group`, `opening_debit`, `opening_credit`, `debit`, `credit`, `closing_debit`, `closing_credit`\], `totals` {`opening_debit`, `opening_credit`, `debit`, `credit`, `closing_debit`, `closing_credit`} |

`party` requires `party_type`. Party names are not in report rows; `get_customer` and `get_supplier` give them. A year of a busy ledger without `account` can exceed the answer limit (REQ-002-PRS-NF011); the operation's description says to narrow it by account.

ERPNext v16's voucher types: Journal Entry, Inter Company Journal Entry, Bank Entry, Cash Entry, Credit Card Entry, Debit Note, Credit Note, Contra Entry, Excise Entry, Write Off Entry, Opening Entry, Depreciation Entry, Asset Disposal, Periodic Accounting Entry, Exchange Rate Revaluation, Exchange Gain Or Loss, Deferred Revenue, Deferred Expense.

### Drafts

| Operation | Inputs | Sent to ERPNext |
| :- | :- | :- |
| `create_draft_journal_entry` | `posting_date` (default today, sent either way); `cheque_no`, `cheque_date` (the bank's reference and its date, which help match the entry to the bank statement); `user_remark`; **`accounts`** (2–20) \[**`account`**, `debit`, `credit`, `party_type` (Customer, Supplier), `party`, `cost_center`, `reference_type` (Sales Invoice, Purchase Invoice), `reference_name`, `user_remark`\]; `allow_duplicate` | the given fields, with each row's `debit` and `credit` sent as `debit_in_account_currency` and `credit_in_account_currency`; `voucher_type` Journal Entry; `multi_currency` 0; `company`; `docstatus` 0 |
| `update_draft_journal_entry` | **`name`**, **`modified`**; at least one of `posting_date`, `cheque_no`, `cheque_date`, `user_remark`, `accounts` | the given fields, rows mapped as for create; `modified` |

- Clearable on update: `user_remark`, `cheque_no` (with `cheque_date`).
- Accounts are in the company's currency: Enterich sends `multi_currency` 0, and ERPNext refuses an account in another currency. A row with a receivable or payable account needs `party_type` and `party`; ERPNext saves a party on an account of another type but refuses it on submit, as the create's description says. A row with a reference carries the invoice's party and its receivable or payable account.
- Results add: `posting_date`, `total_debit`, `total_credit`, `row_count`; no `currency`, because a journal entry has none of its own, and no `status`, which ERPNext v16 doesn't give a journal entry (`docstatus` says it).
- Further voucher types can be added later as a minor change ([ADR-004](../arc42/adr/ADR-004-releases-and-image.md)).

### ERPNext calls

| Operations | DocType or report | Fixed filters | Order |
| :- | :- | :- | :- |
| `list_accounts` | Account | `company` | `name` |
| `list_cost_centers` | Cost Center | `company` | `name` |
| journal entries | Journal Entry | `company` | `posting_date` desc, `name` desc |
| `report_general_ledger` | the given `account` and `party` (`frappe.client.get`), then General Ledger | `company`, `from_date`, `to_date`, `account` and `party` as one-item lists when given, `include_default_book_entries` 1, `show_remarks` 1; no `categorize_by` | ERPNext's |
| `report_trial_balance` | Fiscal Year with `companies.company` (one row per company row, at most 1,000), to find the year | `disabled` 0, `year_start_date` ≤ `from_date`, `year_end_date` ≥ `from_date` | `year_start_date` desc |
| `report_trial_balance` | Trial Balance | `company`, `fiscal_year`, `from_date`, `to_date`, `show_zero_values`, `with_period_closing_entry_for_opening` 1, `with_period_closing_entry_for_current_period` 1, `include_default_book_entries` 1, `show_net_values` 1, `show_group_accounts` 1 | ERPNext's |
| duplicate check | Journal Entry, with `name`, `accounts.account`, `accounts.debit_in_account_currency` and `accounts.credit_in_account_currency` (one row per account row) in one call | `company`, `docstatus` 0, `posting_date` | `name` |

### Rights

| Operations | ERPNext rights of the agent user |
| :- | :- |
| `list_accounts` | Account: read |
| `list_cost_centers` | Cost Center: read |
| `list_journal_entries`, `get_journal_entry` | Journal Entry: read |
| `report_general_ledger` | GL Entry: read, report; Account: read (the `account` given); Customer, Supplier: read (the one of the `party` given); the role added to the General Ledger report |
| `report_trial_balance` | GL Entry: read, report; Fiscal Year: read; the role added to the Trial Balance report |
| `create_draft_journal_entry`, `update_draft_journal_entry` | Journal Entry: read, create, write only if creator |

The accounts, cost centres, parties and invoices a journal entry's rows link to need no right: ERPNext checks a link without the user's permissions.

Enterich's comment on a draft, with its warnings, needs no further right (REQ-001-PRS-F015).

## Acceptance Criteria Summary

- Accounts, cost centres, journal entries, the General Ledger and the Trial Balance are readable as catalogued, for the assigned company only.
- Journal entry drafts are balanced as given, with at most 2 decimal places, of type Journal Entry, and carry exactly the catalogued fields; one that ERPNext's rounding to a currency with fewer decimal places leaves unbalanced carries a warning; drafts of other types are never changed.
- A repeated journal entry create is refused as a possible duplicate unless the agent allows it.

## Assumptions

Checked against ERPNext v16.52 source:

- `debit` and `credit` on Journal Entry Account are read-only; the account-currency fields are the ones written.
- ERPNext refuses a reference date without a reference number, for every voucher type, and a Bank Entry without both.
- Bank reconciliation offers every submitted journal entry booked against the bank account and not yet cleared, whatever its voucher type (Opening Entry excepted).
- The voucher types listed in the catalogue are ERPNext v16's options.
- `posting_date` is mandatory and has no default on the server (the form sets today); a journal entry has no `set_posting_time`, so its posting date stays as saved.
- ERPNext checks the balance (`validate_total_debit_and_credit`) and the reference fields for a Bank Entry (`validate_cheque_info`) only on submit, so a draft saves unbalanced; at every save, `create_remarks` refuses a reference number without a date. Each row is rounded to the currency's precision before the totals are summed.
- With `multi_currency` 0, an account in another currency than the company's is refused (`validate_multi_currency`); in the company's currency, the account-currency amounts are the company-currency ones.
- A receivable or payable account needs a party, of a party type with the same account type (`validate_party`). A reference to a sales or purchase invoice must name a submitted invoice whose customer or supplier and receivable or payable account are the row's, and the rows' amounts on its paying side may not exceed its outstanding amount (`validate_reference_doc`, `validate_invoices`). A party on an account of another type than Receivable, Payable or Equity is refused only on submit, by the GL entry (`validate_account_party_type`). A `reference_type` without `reference_name` is dropped at save. Under perpetual inventory, a stock account can only be booked by stock transactions (`validate_stock_accounts`).
- A journal entry has no payment schedule; REQ-001-PRS-F017 doesn't apply.
- Reports answer in the request's language, which Enterich sets to English ([REQ-002-PRS-NF006](req-002-service.md#req-002-prs-nf006-one-erpnext-credential)): the General Ledger's and Trial Balance's summary labels, the General Ledger's `party_type` and remarks are translated.
- The General Ledger without `categorize_by` returns one opening row, the entries, a total row and a closing row; the summary rows have no posting date and a quoted, translated label as `account`. `balance` is a running balance from the opening row. Only with `account` or `party` does it read entries before `from_date` into the opening; otherwise the opening holds only opening entries. Entries marked as opening (`is_opening`, as an Opening Entry or an opening invoice) count in the opening row, not among the entries, unless `show_opening_entries` is set, which would also list those dated after `to_date`. With an account or a single party in another currency than the company's, the amounts, opening and closing are in that currency, named in each row's `presentation_currency` (`set_account_currency`, `convert_to_presentation_currency`); otherwise `presentation_currency` is the company's currency (`get_columns`). An unknown account or party is refused without naming the input, and another company's account passes ERPNext's check with an empty ledger. `account` and `party` are lists; a group account includes its children. Without `include_default_book_entries`, entries of the company's default finance book are left out; without `show_remarks`, remarks are.
- The Trial Balance requires `fiscal_year` and moves dates outside it to its bounds with a message, without refusing. Without the desk's defaults (`with_period_closing_entry_for_opening`, `with_period_closing_entry_for_current_period`, `include_default_book_entries`, `show_net_values`, `show_group_accounts`, all 1) it leaves out period closing entries and group accounts and doesn't net opening and closing. Its rows end with an empty row (with `show_zero_values`) and a total row; the group flag is `is_group_account`, and `account_name` is "number - name".
- ERPNext finds a fiscal year among enabled ones, those assigned to the company first, then those assigned to none (`get_fiscal_years`).

Checked on a real ERPNext v16 site by the end-to-end test:

- The rights in the Rights section suffice, and each is needed (REQ-002-PRS-NF013).

## Open Questions

None at the moment.
