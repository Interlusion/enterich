# REQ-005: Enterich Procure to Pay — Requirement Specification

| Meta | Value |
| :- | :- |
| **Status** | Baselined |
| **Version** | 1.1 |
| **Date** | 2026-12-22 |
| **Next case key** | D096 |
| **Author** | loxy (drafted with Claude) |

## Intended Use

The operations of the buying side of the assigned company: suppliers, purchase invoices, purchase tax templates and open payables. The agent reads them and prepares drafts of purchase invoices, typically from an incoming supplier invoice, and of returns (debit notes) against them, which a person reviews and submits.

Out of scope: purchase orders and receipts; stock (drafts never update stock); debit notes without returned items, such as a price reduction after the fact; returns not against an invoice, returns of invoices that updated stock, were paid on entry or are on hold, and returns of part of an invoice with a fixed discount or charge; payments: payment entries belong to bank and cash (REQ-007), payments booked as journal entries to record to report (REQ-006).

Read [REQ-001](req-001-core.md) first: it holds the personas, user stories and terms, and the rules every operation follows.

## User Stories

The personas (REQ-001-P1 the operator, REQ-001-P3 the bookkeeper and others) are [REQ-001's](req-001-core.md#personas).

- REQ-005-P1-1. As the operator, I need the agent to tell me which supplier invoices are open and when they fall due, so that I pay on time.
- REQ-005-P3-1. As the bookkeeper, I need the agent to turn an incoming supplier invoice into a purchase invoice draft, and to notice when that invoice is already recorded, so that I only review and submit.
- REQ-005-P3-2. As the bookkeeper, I need the agent to turn a supplier's credit note for returned items into a debit note against the purchase invoice they were billed on, so that I only review and submit.

## Requirement Rules

- SHALL = mandatory · SHOULD = recommended · MAY = optional
- Every SHALL verifiable (test / benchmark / inspection / analysis)
- One requirement = one idea

## URS — Functional

#### REQ-005-URS-F001: Read the buying side

**Description**: The agent SHALL be able to read suppliers with their addresses, purchase invoices with their rows, the purchase tax templates and the Accounts Payable report of the assigned company.

**Related User Stories**: REQ-005-P1-1, REQ-005-P3-1 | **Refines**: REQ-001-URS-F001 | **Rationale**: Payables answer "what is due", and a draft needs exact supplier and template names.

#### REQ-005-URS-F002: Prepare purchase invoices

**Description**: The agent SHALL be able to create and change drafts of purchase invoices, and a supplier invoice already recorded SHALL NOT be recorded again unnoticed.

**Related User Stories**: REQ-005-P3-1 | **Refines**: REQ-001-URS-F002, REQ-001-URS-F007 | **Rationale**: The same supplier invoice arriving twice (by mail and by portal) is a common way to pay twice.

#### REQ-005-URS-F003: Prepare debit notes

**Description**: The agent SHALL be able to create and change drafts of returns (debit notes) against submitted purchase invoices of the assigned company, for all or some of their items.

**Related User Stories**: REQ-005-P3-2 | **Refines**: REQ-001-URS-F002 | **Rationale**: A debit note must match the invoice's rates and taxes; taking them from the invoice is the work the agent saves.

## PRS — Functional

#### REQ-005-PRS-F001: Supplier operations

**Description**: Enterich SHALL offer `list_suppliers` and `get_supplier` as the catalogue below defines them; `get_supplier` SHALL return the supplier's addresses.

**Related URS**: REQ-005-URS-F001

**Definition of Done**:

- D001 `list_suppliers` sends ERPNext exactly the catalogued fields, filters and order.
- D002 `list_suppliers` returns each record with exactly the catalogued fields.
- D003 A disabled supplier is returned only with `include_disabled`.
- D004 `get_supplier` returns exactly the catalogued fields, with the supplier's addresses.
- D005 `get_supplier` returns the addresses linked to the supplier, and no other party's addresses.
- Verification: test.

#### REQ-005-PRS-F002: Purchase invoice reads

**Description**: Enterich SHALL offer `list_purchase_invoices` and `get_purchase_invoice` as the catalogue below defines them, with the invoice states of REQ-001's Operation Conventions.

**Related URS**: REQ-005-URS-F001

**Definition of Done**:

- D006 `list_purchase_invoices` sends ERPNext exactly the catalogued fields and order, and a filter for each input given.
- D007 `list_purchase_invoices` returns each record with exactly the catalogued fields.
- D008 `get_purchase_invoice` returns exactly the catalogued fields, with the invoice's rows, taxes and tax summary.
- D009 `state` accepts exactly draft, unpaid, overdue, paid, return and cancelled.
- D010 `overdue` uses today in the configured time zone.
- Verification: test.

#### REQ-005-PRS-F003: Purchase tax templates

**Description**: Enterich SHALL offer `list_purchase_tax_templates` as the catalogue below defines it.

**Related URS**: REQ-005-URS-F001

**Definition of Done**:

- D011 `list_purchase_tax_templates` sends ERPNext exactly the catalogued fields, filters and order.
- D012 `list_purchase_tax_templates` returns each record with exactly the catalogued fields.
- D013 A disabled template is returned only with `include_disabled`.
- D014 Only purchase templates are returned, never sales templates.
- Verification: test.

#### REQ-005-PRS-F004: Payables

**Description**: Enterich SHALL offer `report_accounts_payable` as the catalogue below defines it, with `total_outstanding` over all rows, not only the returned page.

**Related URS**: REQ-005-URS-F001

**Definition of Done**:

- D015 The report call carries exactly the fixed filters of the ERPNext calls table, and those of the inputs given.
- D016 Without `as_of_date`, the report is as of today in the configured time zone.
- D017 Each row is returned with exactly the catalogued fields.
- D018 `total_outstanding` equals the sum over all rows when `limit` returns fewer.
- D019 Report filters and columns match ERPNext v16.
- D091 ERPNext's total row isn't among the rows.
- Verification: test and inspection.

#### REQ-005-PRS-F005: Purchase invoice drafts

**Description**: Enterich SHALL offer `create_draft_purchase_invoice` and `update_draft_purchase_invoice` as the catalogue below defines them.

- **Posting date**: Enterich SHALL send `set_posting_time` 1 whenever it sends a `posting_date`.
- **Stock**: Enterich SHALL send `update_stock` 0 on every create.
- **Withholding**: Enterich SHALL send `apply_tds` 1 on a create for a supplier with a tax withholding category or group.

**Related URS**: REQ-005-URS-F002

**Definition of Done**:

- D020 Posting date: An update that sets `posting_date` on a draft created without one keeps it.
- D021 Posting date: A create with every input given sends exactly the catalogued body, `set_posting_time` 1 included.
- D022 Posting date: A create with only the required inputs sends them and no `posting_date` or `set_posting_time`.
- D023 Posting date: An update with every input but `taxes_and_charges` given sends exactly the catalogued body, `set_posting_time` 1 included.
- D024 Stock: A create with every input given carries `update_stock` 0.
- D025 Stock: A create with only the required inputs carries `update_stock` 0.
- D026 Withholding: A create for a supplier with a tax withholding category sends `apply_tds` 1.
- D027 Withholding: A create for a supplier with a tax withholding group sends `apply_tds` 1.
- D028 Withholding: A create for a supplier with neither sends no `apply_tds`.
- D078 An update giving `taxes_and_charges` sends the template and its rows.
- D079 An update with an empty `taxes_and_charges` sends it empty and no tax rows.
- D080 An update with an empty `bill_no` sends it empty.
- D081 A create returns the draft with exactly the catalogued fields.
- Verification: test.

#### REQ-005-PRS-F006: Duplicate match for purchase invoices

**Description**:

- **Create**: For REQ-001-PRS-F005, a purchase invoice create SHALL match:
  - when `bill_no` is given, a draft or submitted purchase invoice of the assigned company with the same supplier and `bill_no`, returns included;
  - otherwise, a draft of the assigned company with the same supplier, the same posting date (the given one, or today) and the same item rows, matched as REQ-004-PRS-F006 matches them.
- **Update**: An update that gives a `bill_no` SHOULD carry a warning, added to the draft, when another draft or submitted purchase invoice of the assigned company has the same supplier and `bill_no`, returns included.

**Related URS**: REQ-005-URS-F002, REQ-001-URS-F007

**Definition of Done**:

- D029 Create: A create with a supplier and `bill_no` already on a submitted invoice is refused naming the invoice.
- D030 Create: A create with a supplier and `bill_no` already on a draft invoice is refused naming the draft.
- D031 Create: A create with a supplier and `bill_no` already on a return is refused naming the return.
- D032 Create: A create with a `bill_no` that is on an invoice of another supplier goes through.
- D033 Create: A create with a supplier and `bill_no` that are on another company's invoice goes through.
- D034 Create: A create with a new `bill_no` and the supplier, date and items of a draft goes through.
- D035 Create: A create with a supplier and `bill_no` that are only on a cancelled invoice goes through.
- D036 Create: Without `bill_no`, a create matching a draft is refused naming it.
- D037 Create: Without `bill_no`, a create whose rows are a draft's in another order is refused naming it.
- D038 Create: Without `bill_no`, a create matches a draft that has an added free-item row as well.
- D039 Create: Without `bill_no`, a create goes through where the only invoice with the same supplier, date and items is a submitted one.
- D040 Create: Without `bill_no`, a create goes through where the draft with the same supplier, date and items is another company's.
- D041 Create: Without `bill_no`, a create that differs from a draft in a quantity goes through.
- D042 Create: Without `bill_no`, a create that differs from a draft in an item goes through.
- D043 Create: Without `bill_no`, a create that differs from a draft in the date goes through.
- D044 Update: An update giving a `bill_no` already on a submitted invoice of the supplier saves with a warning naming the invoice, added to the draft.
- D045 Update: An update giving a `bill_no` already on another draft of the supplier saves with a warning naming that draft, added to the draft.
- D046 Update: An update giving a `bill_no` that is only on a cancelled invoice saves without such a warning.
- D047 Update: An update giving the draft's own `bill_no` saves without such a warning.
- D082 Create: The duplicate check, with `bill_no` and without, sends ERPNext exactly the catalogued call.
- D083 Create: Without `bill_no`, a create that differs from a draft in the supplier goes through.
- D084 Update: An update giving a `bill_no` already on a return of the supplier saves with a warning naming the return.
- D092 Update: An update giving a `bill_no` that is on an invoice of another supplier saves without such a warning.
- D093 Update: An update giving a `bill_no` that is on another company's invoice of the supplier saves without such a warning.
- Verification: test.

#### REQ-005-PRS-F007: Expense accounts ERPNext set

**Description**: A purchase invoice create or update result, other than a return's, SHOULD carry a warning for each item row whose given `expense_account` ERPNext saved as another (for a stock item under perpetual inventory, Stock Received But Not Billed). Accounts are compared as REQ-001-PRS-F027 says. Rows are matched as REQ-001-PRS-F016 matches them, and count towards its 20 named rows.

**Related URS**: REQ-005-URS-F002, REQ-001-URS-F009

**Definition of Done**:

- D048 A row given an expense account that ERPNext replaces returns a warning naming the row, the item and both accounts.
- D049 The warning for a row given an expense account that ERPNext replaces is added to the draft.
- D050 An update whose rows have an expense account that ERPNext replaces returns the warning too, added to the draft.
- D051 With 15 rows that each have this warning and REQ-001-PRS-F016's rate warning, all 30 warnings are returned: a row counts once towards the 20.
- D052 A purchase return whose rows' expense accounts ERPNext replaces returns no such warning.
- D053 A row without an expense account returns no warning.
- D054 A row whose expense account ERPNext keeps returns no warning.
- D055 A row whose expense account ERPNext keeps in another case (REQ-001-PRS-F027) returns no warning.
- Verification: test.

#### REQ-005-PRS-F008: Purchase return drafts

**Description**:

- **Operations**: Enterich SHALL offer `create_draft_purchase_return` and `update_draft_purchase_return` as the catalogue below defines them, following REQ-001-PRS-F023, REQ-001-PRS-F024, REQ-001-PRS-F025 and REQ-001-PRS-F026.
- **Credit note number**: Enterich SHALL send a given `bill_no` in place of the invoice's, and a given `bill_date`, which ERPNext's return leaves empty; without `bill_no`, a create keeps the invoice's, as ERPNext's return copies it.
- **Refusal**: Enterich SHALL refuse, as invoices of a kind REQ-001-PRS-F024 lets this spec rule out, a return against an invoice paid on entry or on hold.
- **Rows**: Enterich SHALL send each row with its received quantity equal to its quantity and no rejected quantity.

**Related URS**: REQ-005-URS-F003

**Definition of Done**:

- D056 Operations: A create with every input given sends exactly the catalogued body.
- D057 Operations: An update giving `items` sends exactly those rows of ERPNext's return and `modified`.
- D058 Operations: An update giving `posting_date` and `remarks` sends them, `set_posting_time` 1 and `modified`, and no rows.
- D059 Credit note number: A create with `bill_no` and `bill_date` sends them, the `bill_no` instead of the invoice's.
- D060 Credit note number: A create without `bill_no` sends the invoice's.
- D061 Credit note number: An update giving `bill_no` and `bill_date` sends them and `modified`, and no rows.
- D062 Credit note number: An update with an empty `bill_no` sends it empty, and no rows.
- D063 Refusal: A return against a paid-on-entry purchase invoice is refused naming `return_against`, without a write.
- D064 Refusal: A return against an on-hold purchase invoice is refused naming `return_against`, without a write.
- D065 Rows: An item invoiced at 2 and returned at 1 is sent with `qty`, `received_qty` and `stock_qty` −1 and `rejected_qty` 0.
- D090 Operations: A create returns the draft with exactly the catalogued fields.
- Verification: test.

#### REQ-005-PRS-F009: Duplicate match for purchase returns

**Description**:

- **Create**: For REQ-001-PRS-F005, a purchase return create SHALL match a draft return of the assigned company against the same invoice, and, when `bill_no` is given, a draft or submitted purchase invoice of the assigned company with the same supplier and `bill_no`, returns included.
- **Update**: An update that gives a `bill_no` SHOULD carry a warning, added to the draft, when another draft or submitted purchase invoice of the assigned company has the same supplier and `bill_no`, returns included.

**Related URS**: REQ-005-URS-F003, REQ-001-URS-F007

**Definition of Done**:

- D066 Create: A create against an invoice with a draft return is refused naming it.
- D067 Create: A create against an invoice whose only return is a submitted one, with items left to return, goes through.
- D068 Create: A create against an invoice whose only return is a cancelled one goes through.
- D069 Create: A create with a `bill_no` already on a draft purchase invoice of the supplier is refused naming it.
- D070 Create: A create with a `bill_no` already on a submitted purchase invoice of the supplier is refused naming it.
- D071 Create: A create with a `bill_no` already on another return of the supplier is refused naming it.
- D072 Create: With `allow_duplicate`, a create with a `bill_no` already on a draft purchase invoice of the supplier goes through with a warning naming it.
- D073 Create: With `allow_duplicate`, a create with a `bill_no` already on a submitted purchase invoice of the supplier goes through with a warning naming it.
- D074 Create: A create matching both a draft return and a `bill_no` is refused naming both.
- D075 Update: An update giving a `bill_no` already on a draft purchase invoice of the supplier saves with a warning naming it, added to the draft.
- D076 Update: An update giving a `bill_no` already on a submitted purchase invoice of the supplier saves with a warning naming it, added to the draft.
- D077 Update: An update giving the draft's own `bill_no` saves without such a warning.
- D085 Create: A create with a `bill_no` that is only on a cancelled purchase invoice of the supplier goes through.
- D086 Create: A create with a `bill_no` that is on an invoice of another supplier goes through.
- D087 Create: A create with a `bill_no` that is on another company's invoice of the supplier goes through.
- D088 Update: An update giving a `bill_no` that is only on a cancelled purchase invoice saves without such a warning.
- D089 Update: An update giving a `bill_no` already on another return of the supplier saves with a warning naming it.
- D094 Update: An update giving a `bill_no` that is on an invoice of another supplier saves without such a warning.
- D095 Update: An update giving a `bill_no` that is on another company's invoice of the supplier saves without such a warning.
- Verification: test.

## Operation Catalogue

REQ-001's [Operation Conventions](req-001-core.md#operation-conventions) apply.

### Reads

| Operation | Inputs | Returns per record |
| :- | :- | :- |
| `list_suppliers` | `search` (ID, supplier name), `include_disabled`, `limit`, `offset` | `name`, *`supplier_name`*, `supplier_type`, `supplier_group`, *`tax_id`*, `default_currency`, `disabled` |
| `get_supplier` | **`name`** | as above, plus `payment_terms`, `addresses` \[`name`, `address_type`, `is_primary_address`, *`address_line1`*, *`address_line2`*, *`city`*, *`pincode`*, `country`\] |
| `list_purchase_invoices` | `supplier`, `state` (draft, unpaid, overdue, paid, return, cancelled), `from_date`, `to_date` (posting date), `limit`, `offset` | `name`, `supplier`, *`supplier_name`*, *`bill_no`*, `bill_date`, `posting_date`, `due_date`, `currency`, `net_total`, `grand_total`, `outstanding_amount`, `status`, `docstatus`, `is_return`, `owner`, `modified` |
| `get_purchase_invoice` | **`name`** | as above, plus `taxes_and_charges`, `total_taxes_and_charges`, `return_against`, *`remarks`*, `items` \[`item_code`, *`item_name`*, *`description`*, `qty`, `uom`, `rate`, `amount`, `expense_account`, `item_tax_template`, `cost_center`\], `taxes` \[`charge_type`, `account_head`, `add_deduct_tax`, `category`, `rate`, `tax_amount`, `description`\], `tax_summary` \[`account_head`, `rate`, `taxable_amount`, `tax_amount`\] ([REQ-001-PRS-F022](req-001-core.md#req-001-prs-f022-tax-summary)), `url`, `truncated` |
| `list_purchase_tax_templates` | `include_disabled`, `limit`, `offset` | `name`, `title`, `is_default`, `tax_category`, `disabled` |
| `report_accounts_payable` | `as_of_date` (default today), `supplier`, `ageing_based_on` (due_date, posting_date; default due_date), `limit`, `offset` | rows \[`party`, `voucher_type`, `voucher_no`, *`bill_no`*, `bill_date`, `posting_date`, `due_date`, `invoiced`, `paid`, `credit_note`, `outstanding`, `currency`, `age`, `ageing` {`range0` (not yet due) to `range5`, as ERPNext's default ranges 30, 60, 90, 120 days}\]; `total_outstanding` over all rows |

Supplier names are not in report rows; `get_supplier` gives them. `bill_no` and `bill_date` are the supplier's invoice number and date, as ERPNext's report shows them; debit notes are under `credit_note`, ERPNext's field name for both sides.

### Drafts

| Operation | Inputs | Sent to ERPNext |
| :- | :- | :- |
| `create_draft_purchase_invoice` | **`supplier`**; `bill_no`, `bill_date`; `posting_date` (default today), `due_date` (default from payment terms, counted from `bill_date` when given); **`items`** (1–20) \[**`item_code`**, **`qty`**, **`rate`**, `uom`, `expense_account`, `cost_center`\]; `taxes_and_charges`; `remarks`; `allow_duplicate` | the given fields; `set_posting_time` 1 when `posting_date` is given; `payment_terms_template` "" when `due_date` is given (REQ-001-PRS-F017); `taxes` from the template; `update_stock` 0; `apply_tds` 1 when the supplier has a tax withholding category or group, as the form sets it for a new invoice; `company`; `docstatus` 0 |
| `update_draft_purchase_invoice` | **`name`**, **`modified`**; at least one of `bill_no`, `bill_date`, `posting_date`, `due_date`, `items`, `taxes_and_charges`, `remarks` | the given fields; `set_posting_time` 1 when `posting_date` is given; `payment_terms_template`, `payment_schedule` and `due_date` as REQ-001-PRS-F017 says; `taxes` when `taxes_and_charges` is given (none when it is cleared, though ERPNext may add rows from item tax templates: [REQ-001-PRS-F020](req-001-core.md#req-001-prs-f020-tax-rows-from-item-tax-templates)); `modified` |

- `bill_no` is the supplier's invoice number as printed: a string of 1–140 characters without leading or trailing whitespace, not a name. Clearable on update: `remarks`, `bill_no`, `taxes_and_charges` (with its rows).
- The supplier isn't changed by an update: ERPNext would keep the first supplier's address, payment terms, price list and payable account. A draft for another supplier is a new draft.
- Rates come from the supplier's bill, so `rate` is required. Enterich never sends `ignore_pricing_rule`; REQ-001-PRS-F016 warns where a buying pricing rule replaced a given rate.
- Results add: `supplier`, `posting_date`, `due_date`, `currency`, `net_total`, `total_taxes_and_charges`, `grand_total`, `taxes` \[`account_head`, `rate`, `tax_amount`, `add_deduct_tax`, `category`\], `tax_summary` \[`account_head`, `rate`, `taxable_amount`, `tax_amount`\] ([REQ-001-PRS-F022](req-001-core.md#req-001-prs-f022-tax-summary)), `items` \[`item_code`, `qty`, `rate`, `amount`, `expense_account`, `is_free_item`\].

| Operation | Inputs | Sent to ERPNext |
| :- | :- | :- |
| `create_draft_purchase_return` | **`return_against`**; `items` (1–20) \[**`item_code`**, **`qty`**\]; `bill_no`, `bill_date`; `posting_date` (default today, sent either way); `remarks`; `allow_duplicate` | ERPNext's return of `return_against` (`make_debit_note`), without `name`, `owner` and the fields starting with `__`, in its rows too; with `items`, only the rows of the given items, at the given quantities; in each row `received_qty` equal to `qty` and `rejected_qty` 0; `bill_no`, `bill_date` and `remarks` when given; `posting_date`, `set_posting_time` 1, and the invoice's `posting_time` when `posting_date` is the invoice's; `company`; `docstatus` 0 |
| `update_draft_purchase_return` | **`name`**, **`modified`**; at least one of `items`, `bill_no`, `bill_date`, `posting_date`, `remarks` | `items` as for create, from ERPNext's return of the draft's `return_against`; `bill_no`, `bill_date`, `remarks`; `posting_date` with `set_posting_time` 1, and `posting_time` as for create; `modified` |

- REQ-001's [Returns](req-001-core.md#returns) conventions apply, and REQ-001-PRS-F023, REQ-001-PRS-F024, REQ-001-PRS-F025 and REQ-001-PRS-F026; ERPNext's return of a purchase invoice is `make_debit_note`. A tax withholding row is of charge type Actual, a fixed charge, so an invoice with one is returned only whole.
- `bill_no` and `bill_date` are the number and date of the supplier's credit note, as for a purchase invoice. ERPNext's return copies the invoice's `bill_no`, which then names the invoice, not the credit note; give the credit note's.
- Clearable on update: `remarks`, `bill_no`.
- Results add, besides what REQ-001's Returns say, *`bill_no`* and `bill_date`.

### ERPNext calls

| Operations | DocType or report | Fixed filters | Order |
| :- | :- | :- | :- |
| suppliers | Supplier; Address through its Dynamic Link to the supplier | — | `name` |
| purchase invoices | Purchase Invoice | `company` | `posting_date` desc, `name` desc |
| `list_purchase_tax_templates` | Purchase Taxes and Charges Template | `company` | `name` |
| `report_accounts_payable` | Accounts Payable | `company`, `report_date`, `party_type` Supplier, `party` (a list holding `supplier`, when given), `ageing_based_on` (`Due Date` or `Posting Date`), `age_as_on` `Report Date`, `range` `30, 60, 90, 120` | ERPNext's |
| duplicate check with `bill_no`, also of a purchase return | Purchase Invoice | `company`, `docstatus` 0 or 1, `supplier`, `bill_no`; on update also `name` other than the draft | `name` |
| withholding on create | Supplier, its `tax_withholding_category` and `tax_withholding_group` | — | — |
| duplicate check without `bill_no` | Purchase Invoice, with `name`, `items.item_code`, `items.qty` and `items.is_free_item` (one row per item) in one call | `company`, `docstatus` 0, `supplier`, `posting_date` | `name` |
| purchase returns | the invoice with `frappe.client.get`; its return with `erpnext.accounts.doctype.purchase_invoice.purchase_invoice.make_debit_note` (`source_name`) | — | — |
| duplicate check of a purchase return | Purchase Invoice | `company`, `docstatus` 0, `is_return` 1, `return_against` | `name` |

### Rights

| Operations | ERPNext rights of the agent user |
| :- | :- |
| `list_suppliers`, `get_supplier` | Supplier, Address: read |
| `list_purchase_invoices`, `get_purchase_invoice` | Purchase Invoice: read |
| `list_purchase_tax_templates` | Purchase Taxes and Charges Template: read |
| `report_accounts_payable` | Purchase Invoice: read, report; Journal Entry: read (the report lists them for due dates; with select only, they arrive without); the role added to the Accounts Payable report |
| `create_draft_purchase_invoice`, `update_draft_purchase_invoice` | Purchase Invoice: read, create, write only if creator; Supplier, Address, Item, Purchase Taxes and Charges Template: read (ERPNext or Enterich reads them while saving); Account: select (ERPNext lists the accounts) |
| `create_draft_purchase_return`, `update_draft_purchase_return` | Purchase Invoice: read, create, write only if creator; Supplier, Address, Item: read (ERPNext reads them while saving); Account: select (ERPNext lists the accounts) |

The DocTypes a draft only links to, such as its company, currency, units, price list, payment terms, project or cost centres, need no right: ERPNext checks a link without the user's permissions.

A return update giving `items` needs create on Purchase Invoice too: ERPNext maps the return of the invoice as a new document (`get_mapped_doc`).

Enterich's comment on a draft, with its warnings, needs no further right (REQ-001-PRS-F015).

## Acceptance Criteria Summary

- Suppliers, purchase invoices, purchase tax templates and payables are readable as catalogued, for the assigned company only.
- Purchase invoice drafts are created and updated with exactly the catalogued fields, never updating stock.
- Debit notes are drafted from the invoice's own return, for all or some of its items, never above what is left to return, and never crediting a fixed discount or charge in full for part of an invoice.
- A supplier invoice number already recorded for the supplier is refused as a possible duplicate unless the agent allows it.

## Assumptions

Checked against ERPNext v16.52 source:

- An invoice saved with `set_posting_time` 0 gets today, in the site's time zone (System Settings), as posting date at every save.
- A given rate is kept unless a pricing rule for buying matches the row; then its name goes into the row's `pricing_rules` and the rate is set anew at every save: a price rule's rate, or for a product rule the price list rate where the item has one. Product pricing rules append free-item rows (`is_free_item`).
- The supplier's address, contact, payment terms, price list and accounts are filled in on save only where the draft has none; a supplier address of another supplier is refused.
- Without a due date, ERPNext counts one from `bill_date` when given, else from the posting date, by the supplier's payment terms template, else its supplier group's, else the company's; it never sets one before the posting date. A due date before `bill_date` is refused, and so is one later than the payment terms counted from `bill_date` allow; for a bill older than its terms, the due date ERPNext counts itself (never before the posting date) is such a date, so the agent gives the due date from the bill (`validate_due_date_with_template`).
- Under perpetual inventory, a stock item's `expense_account` is replaced on save by the company's Stock Received But Not Billed account unless the invoice updates stock (`set_expense_account`); the desk only shows a message.
- Buying Settings can require a purchase order for every row (`po_required`), or a purchase receipt for every row with a stock or asset item (`pr_required`, for invoices that don't update stock); ERPNext then refuses drafts without one, unless the supplier is allowed them (configuration guide).
- ERPNext refuses a `bill_no` already on a draft or submitted invoice of the same supplier in the same fiscal year only when Accounts Settings say so (`check_supplier_invoice_uniqueness`, off by default); Enterich's duplicate check therefore stays, over every year. Where the setting is on, ERPNext refuses even with `allow_duplicate`. Both compare `bill_no` in the database, so case follows its collation.
- ERPNext computes tax withholding only for an invoice with `apply_tds` set. A REST save leaves it at 0, and the form sets it only for a new invoice or a changed supplier, from the supplier's tax withholding category or group (`purchase_invoice.js`, `TaxWithholdingController`); Enterich therefore sends it on create. The withholding rows are among the result's `taxes`.
- Accounts Payable runs Accounts Receivable's code with the account type Payable: the same filters and columns, plus `bill_no` and `bill_date`, and debit notes in the `credit_note` column. Its rows are read through permission-checked lists of Purchase Invoice and Journal Entry.
- `make_debit_note` maps a submitted purchase invoice to an unsaved return as `make_sales_return` does a sales invoice (REQ-004's Assumptions), linking each row to its invoice row (`purchase_invoice_item`); it also copies the invoice's `bill_no`, its posting date, and its `on_hold` and `release_date`, which ERPNext refuses on save once the release date has passed. Each row's `received_qty` and `rejected_qty` are what is left of the invoice row's, whatever quantity is returned. The check for unique supplier invoice numbers doesn't run for a return.

Checked on a real ERPNext v16 site by hand (2026-11-03):

- `make_debit_note` for a submitted purchase invoice returned its row at −1, linked to the invoice row, with the invoice's `bill_no`, its posting date and no `bill_date`.

Checked on a real ERPNext v16 site by the end-to-end test:

- The rights in the Rights section suffice, and each is needed (REQ-002-PRS-NF013).

## Open Questions

None at the moment.
