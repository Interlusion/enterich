# REQ-004: Enterich Order to Cash — Requirement Specification

| Meta | Value |
| :- | :- |
| **Status** | Baselined |
| **Version** | 1.0 |
| **Date** | 2026-12-22 |
| **Next case key** | D053 |
| **Author** | loxy (drafted with Claude) |

## Intended Use

The operations of the selling side of the assigned company: customers, sales invoices, sales tax templates and open receivables. The agent reads them and prepares drafts of sales invoices, and of returns (credit notes) against them, which a person reviews and submits.

Out of scope: quotations, sales orders and delivery notes; credit notes without returned items, such as a price reduction after the fact; returns not against an invoice, returns that update stock, returns of POS invoices, and returns of part of an invoice with a fixed discount or charge; payments: payment entries belong to bank and cash (REQ-007), payments booked as journal entries to record to report (REQ-006).

Read [REQ-001](req-001-core.md) first: it holds the personas, user stories and terms, and the rules every operation follows.

## User Stories

The personas (REQ-001-P1 the operator, REQ-001-P3 the bookkeeper and others) are [REQ-001's](req-001-core.md#personas).

- REQ-004-P1-1. As the operator, I need the agent to tell me which customers owe what and since when, so that I can follow up without searching lists.
- REQ-004-P3-1. As the bookkeeper, I need the agent to prepare sales invoice drafts with the right customer, items and taxes, so that I only review and submit.
- REQ-004-P3-2. As the bookkeeper, I need the agent to prepare a credit note for items a customer returned, against the invoice they were billed on, so that I only review and submit.

## Requirement Rules

- SHALL = mandatory · SHOULD = recommended · MAY = optional
- Every SHALL verifiable (test / benchmark / inspection / analysis)
- One requirement = one idea

## URS — Functional

#### REQ-004-URS-F001: Read the selling side

**Description**: The agent SHALL be able to read customers with their addresses, sales invoices with their rows, the sales tax templates and the Accounts Receivable report of the assigned company.

**Related User Stories**: REQ-004-P1-1, REQ-004-P3-1 | **Refines**: REQ-001-URS-F001 | **Rationale**: Receivables answer "who owes what", and a draft needs exact customer and template names.

#### REQ-004-URS-F002: Prepare sales invoices

**Description**: The agent SHALL be able to create and change drafts of sales invoices.

**Related User Stories**: REQ-004-P3-1 | **Refines**: REQ-001-URS-F002 | **Rationale**: Typing invoices is the work the agent saves.

#### REQ-004-URS-F003: Prepare credit notes

**Description**: The agent SHALL be able to create and change drafts of returns (credit notes) against submitted sales invoices of the assigned company, for all or some of their items.

**Related User Stories**: REQ-004-P3-2 | **Refines**: REQ-001-URS-F002 | **Rationale**: A credit note must match the invoice's rates and taxes; taking them from the invoice is the work the agent saves.

## PRS — Functional

#### REQ-004-PRS-F001: Customer operations

**Description**: Enterich SHALL offer `list_customers` and `get_customer` as the catalogue below defines them; `get_customer` SHALL return the customer's addresses.

**Related URS**: REQ-004-URS-F001

**Definition of Done**:

- D001 `list_customers` sends ERPNext exactly the catalogued fields, filters and order.
- D002 `list_customers` returns each record with exactly the catalogued fields.
- D003 A disabled customer is returned only with `include_disabled`.
- D004 `get_customer` returns exactly the catalogued fields, with the customer's addresses.
- D005 `get_customer` returns the addresses linked to the customer, and no other party's addresses.
- Verification: test.

#### REQ-004-PRS-F002: Sales invoice reads

**Description**: Enterich SHALL offer `list_sales_invoices` and `get_sales_invoice` as the catalogue below defines them, with the invoice states of REQ-001's Operation Conventions.

**Related URS**: REQ-004-URS-F001

**Definition of Done**:

- D006 `list_sales_invoices` sends ERPNext exactly the catalogued fields and order, and a filter for each input given.
- D007 `list_sales_invoices` returns each record with exactly the catalogued fields.
- D008 `get_sales_invoice` returns exactly the catalogued fields, with the invoice's rows, taxes and tax summary.
- D009 `state` accepts exactly draft, unpaid, overdue, paid, return and cancelled.
- D010 `overdue` uses today in the configured time zone.
- Verification: test.

#### REQ-004-PRS-F003: Sales tax templates

**Description**: Enterich SHALL offer `list_sales_tax_templates` as the catalogue below defines it.

**Related URS**: REQ-004-URS-F001

**Definition of Done**:

- D011 `list_sales_tax_templates` sends ERPNext exactly the catalogued fields, filters and order.
- D012 `list_sales_tax_templates` returns each record with exactly the catalogued fields.
- D013 A disabled template is returned only with `include_disabled`.
- D014 Only sales templates are returned, never purchase templates.
- Verification: test.

#### REQ-004-PRS-F004: Receivables

**Description**: Enterich SHALL offer `report_accounts_receivable` as the catalogue below defines it, with `total_outstanding` over all rows, not only the returned page.

**Related URS**: REQ-004-URS-F001

**Definition of Done**:

- D015 The report call carries exactly the fixed filters of the ERPNext calls table, and those of the inputs given.
- D016 Without `as_of_date`, the report is as of today in the configured time zone.
- D017 Each row is returned with exactly the catalogued fields.
- D018 `total_outstanding` equals the sum over all rows when `limit` returns fewer.
- D019 An `as_of_date` in the past is the date of the report, from which ERPNext ages the rows.
- D020 ERPNext's total row is not among the rows.
- D021 Report filters and columns match ERPNext v16.
- Verification: test and inspection.

#### REQ-004-PRS-F005: Sales invoice drafts

**Description**: Enterich SHALL offer `create_draft_sales_invoice` and `update_draft_sales_invoice` as the catalogue below defines them.

- **Posting date**: Enterich SHALL send `set_posting_time` 1 whenever it sends a `posting_date`.
- **Rate**: Enterich SHALL send no `rate` for a row given without one, so that ERPNext prices it.

**Related URS**: REQ-004-URS-F002

**Definition of Done**:

- D022 Posting date: A create with every input given sends exactly the catalogued body, `set_posting_time` 1 included.
- D023 Posting date: A create with only the required inputs sends them and no `posting_date` or `set_posting_time`.
- D024 Posting date: An update with every input but `taxes_and_charges` given sends exactly the catalogued body, `set_posting_time` 1 included.
- D025 Posting date: An update that sets `posting_date` on a draft created without one keeps it.
- D026 Rate: A create sends a row given without `rate` without one.
- D027 Rate: An update sends a row given without `rate` without one.
- D028 Rate: With a row given without `rate`, the result shows the rate ERPNext set.
- D048 An update giving `taxes_and_charges` sends the template and its rows.
- D049 An update with an empty `taxes_and_charges` sends it empty and no tax rows.
- D050 A create returns the draft with exactly the catalogued fields.
- Verification: test.

#### REQ-004-PRS-F006: Duplicate match for sales invoices

**Description**: For REQ-001-PRS-F005, a sales invoice create SHALL match a draft of the assigned company with:

- the same customer;
- the same posting date (the given one, or today); and
- the same item rows: each row's item code and quantity, in any order, each row counted on its own, so an item on two rows doesn't match the item on one, leaving out free-item rows a pricing rule added.

Submitted invoices aren't matched: the duplicate this catches is a create repeated after a lost answer, or entered twice, before a person reviewed the first draft (REQ-001-URS-F007).

**Related URS**: REQ-004-URS-F002, REQ-001-URS-F007

**Definition of Done**:

- D029 A create matching an existing draft is refused naming it.
- D030 A create whose rows are an existing draft's in another order is refused naming it.
- D031 A create goes through where the only invoice with the same customer, date and items is a submitted one.
- D032 A create goes through where the draft with the same customer, date and items is another company's.
- D033 A create that differs from an existing draft in the customer goes through.
- D034 A create that differs from an existing draft in a quantity goes through.
- D035 A create that differs from an existing draft in an item goes through.
- D036 A create that differs from an existing draft in the date goes through.
- D037 A create matches a draft that has an added free-item row as well.
- D038 A create with an item on two rows of 1 matches a draft with those two rows.
- D039 A create with an item on two rows of 1 doesn't match a draft with a single row of 1.
- D040 A create whose item codes differ from a draft's only in letter case matches it (REQ-001-PRS-F027).
- D051 The duplicate check sends ERPNext exactly the catalogued call.
- Verification: test.

#### REQ-004-PRS-F007: Sales return drafts

**Description**: Enterich SHALL offer `create_draft_sales_return` and `update_draft_sales_return` as the catalogue below defines them, following REQ-001-PRS-F023, REQ-001-PRS-F024, REQ-001-PRS-F025 and REQ-001-PRS-F026, and SHALL refuse, as an invoice of a kind REQ-001-PRS-F024 lets this spec rule out, a return against a POS invoice.

**Related URS**: REQ-004-URS-F003

**Definition of Done**:

- D041 A create with every input given sends exactly the catalogued body.
- D042 An update giving `items` sends exactly those rows of ERPNext's return and `modified`.
- D043 An update giving `posting_date` and `remarks` sends them, `set_posting_time` 1 and `modified`, and no rows.
- D044 A return against a POS invoice is refused naming `return_against`, without a write.
- D052 A create returns the draft with exactly the catalogued fields.
- Verification: test.

#### REQ-004-PRS-F008: Duplicate match for sales returns

**Description**: For REQ-001-PRS-F005, a sales return create SHALL match a draft return of the assigned company against the same invoice.

**Related URS**: REQ-004-URS-F003, REQ-001-URS-F007

**Definition of Done**:

- D045 A create against an invoice with a draft return is refused naming it.
- D046 A create against an invoice whose only return is a submitted one, with items left to return, goes through.
- D047 A create against an invoice whose only other return is a cancelled one goes through.
- Verification: test.

## Operation Catalogue

REQ-001's [Operation Conventions](req-001-core.md#operation-conventions) apply.

### Reads

| Operation | Inputs | Returns per record |
| :- | :- | :- |
| `list_customers` | `search` (ID, customer name), `include_disabled`, `limit`, `offset` | `name`, *`customer_name`*, `customer_type`, `customer_group`, *`tax_id`*, `default_currency`, `disabled` |
| `get_customer` | **`name`** | as above, plus `payment_terms`, `addresses` \[`name`, `address_type`, `is_primary_address`, *`address_line1`*, *`address_line2`*, *`city`*, *`pincode`*, `country`\] |
| `list_sales_invoices` | `customer`, `state` (draft, unpaid, overdue, paid, return, cancelled), `from_date`, `to_date` (posting date), `limit`, `offset` | `name`, `customer`, *`customer_name`*, `posting_date`, `due_date`, `currency`, `net_total`, `grand_total`, `outstanding_amount`, `status`, `docstatus`, `is_return`, `owner`, `modified` |
| `get_sales_invoice` | **`name`** | as above, plus `taxes_and_charges`, `total_taxes_and_charges`, `return_against`, *`remarks`*, `items` \[`item_code`, *`item_name`*, *`description`*, `qty`, `uom`, `rate`, `amount`, `income_account`, `item_tax_template`, `cost_center`\], `taxes` \[`charge_type`, `account_head`, `rate`, `tax_amount`, `description`\], `tax_summary` \[`account_head`, `rate`, `taxable_amount`, `tax_amount`\] ([REQ-001-PRS-F022](req-001-core.md#req-001-prs-f022-tax-summary)), `url`, `truncated` |
| `list_sales_tax_templates` | `include_disabled`, `limit`, `offset` | `name`, `title`, `is_default`, `tax_category`, `disabled` |
| `report_accounts_receivable` | `as_of_date` (default today), `customer`, `ageing_based_on` (due_date, posting_date; default due_date), `limit`, `offset` | rows \[`party`, `voucher_type`, `voucher_no`, `posting_date`, `due_date`, `invoiced`, `paid`, `credit_note`, `outstanding`, `currency`, `age`, `ageing` {`range0` (not yet due) to `range5`, as ERPNext's default ranges 30, 60, 90, 120 days}\]; `total_outstanding` over all rows |

Customer names are not in report rows; `get_customer` gives them.

### Drafts

| Operation | Inputs | Sent to ERPNext |
| :- | :- | :- |
| `create_draft_sales_invoice` | **`customer`**; `posting_date` (default today), `due_date` (default from payment terms); **`items`** (1–20) \[**`item_code`**, **`qty`**, `rate`, `uom`, `income_account`, `cost_center`\]; `taxes_and_charges`; `remarks`; `allow_duplicate` | the given fields; `set_posting_time` 1 when `posting_date` is given; `payment_terms_template` "" when `due_date` is given (REQ-001-PRS-F017); `taxes` from the template; `company`; `docstatus` 0 |
| `update_draft_sales_invoice` | **`name`**, **`modified`**; at least one of `posting_date`, `due_date`, `items`, `taxes_and_charges`, `remarks` | the given fields; `set_posting_time` 1 when `posting_date` is given; `payment_terms_template`, `payment_schedule` and `due_date` as REQ-001-PRS-F017 says; `taxes` when `taxes_and_charges` is given (none when it is cleared, though ERPNext may add rows from item tax templates: [REQ-001-PRS-F020](req-001-core.md#req-001-prs-f020-tax-rows-from-item-tax-templates)); `modified` |

- Clearable on update: `remarks`, `taxes_and_charges` (with its rows).
- The customer isn't changed by an update: ERPNext would keep the first customer's address, payment terms, price list and receivable account. A draft for another customer is a new draft.
- A row without `rate` gets the rate ERPNext sets from the price list and its pricing rules, as in the form. Enterich sends no `ignore_pricing_rule` with a sales invoice draft, so a site's pricing rules apply to every row (a return carries ERPNext's `ignore_pricing_rule` 1, so its rows keep the invoice's rates); REQ-001-PRS-F016 warns where they replaced a given rate.
- Results add: `customer`, `posting_date`, `due_date`, `currency`, `net_total`, `total_taxes_and_charges`, `grand_total`, `taxes` \[`account_head`, `rate`, `tax_amount`\], `tax_summary` \[`account_head`, `rate`, `taxable_amount`, `tax_amount`\] ([REQ-001-PRS-F022](req-001-core.md#req-001-prs-f022-tax-summary)), `items` \[`item_code`, `qty`, `rate`, `amount`, `is_free_item`\].

| Operation | Inputs | Sent to ERPNext |
| :- | :- | :- |
| `create_draft_sales_return` | **`return_against`**; `items` (1–20) \[**`item_code`**, **`qty`**\]; `posting_date` (default today, sent either way); `remarks`; `allow_duplicate` | ERPNext's return of `return_against` (`make_sales_return`), without `name`, `owner` and the fields starting with `__`, in its rows too; with `items`, only the rows of the given items, at the given quantities; `posting_date`, `set_posting_time` 1, and the invoice's `posting_time` when `posting_date` is the invoice's; `remarks` when given; `company`; `docstatus` 0 |
| `update_draft_sales_return` | **`name`**, **`modified`**; at least one of `items`, `posting_date`, `remarks` | `items` as for create, from ERPNext's return of the draft's `return_against`; `posting_date` with `set_posting_time` 1, and `posting_time` as for create; `remarks`; `modified` |

- REQ-001's [Returns](req-001-core.md#returns) conventions apply, and REQ-001-PRS-F023, REQ-001-PRS-F024, REQ-001-PRS-F025 and REQ-001-PRS-F026; ERPNext's return of a sales invoice is `make_sales_return`.
- Clearable on update: `remarks`.

### ERPNext calls

| Operations | DocType or report | Fixed filters | Order |
| :- | :- | :- | :- |
| customers | Customer; Address through its Dynamic Link to the customer | — | `name` |
| sales invoices | Sales Invoice | `company` | `posting_date` desc, `name` desc |
| `list_sales_tax_templates` | Sales Taxes and Charges Template | `company` | `name` |
| `report_accounts_receivable` | Accounts Receivable | `company`, `report_date`, `party_type` Customer, `party` (a list holding `customer`, when given), `ageing_based_on` (`Due Date` or `Posting Date`), `age_as_on` `Report Date`, `range` `30, 60, 90, 120` | ERPNext's |
| duplicate check | Sales Invoice, with `name`, `items.item_code`, `items.qty` and `items.is_free_item` (one row per item) in one call | `company`, `docstatus` 0, `customer`, `posting_date` | `name` |
| sales returns | the invoice with `frappe.client.get`; its return with `erpnext.accounts.doctype.sales_invoice.sales_invoice.make_sales_return` (`source_name`) | — | — |
| duplicate check of a sales return | Sales Invoice | `company`, `docstatus` 0, `is_return` 1, `return_against` | `name` |

### Rights

| Operations | ERPNext rights of the agent user |
| :- | :- |
| `list_customers`, `get_customer` | Customer, Address: read |
| `list_sales_invoices`, `get_sales_invoice` | Sales Invoice: read |
| `list_sales_tax_templates` | Sales Taxes and Charges Template: read |
| `report_accounts_receivable` | Sales Invoice: read, report; Journal Entry: read (the report lists them for due dates; with select only, they arrive without); the role added to the Accounts Receivable report |
| `create_draft_sales_invoice`, `update_draft_sales_invoice` | Sales Invoice: read, create, write only if creator; Address, Item, Sales Taxes and Charges Template: read (ERPNext or Enterich reads them while saving); Account, Customer: select (ERPNext lists the accounts and checks the customer for the party's details) |
| `create_draft_sales_return`, `update_draft_sales_return` | Sales Invoice: read, create, write only if creator; Address, Item: read (ERPNext reads them while saving); Account, Customer: select (ERPNext lists the accounts and checks the customer for the party's details) |

The DocTypes a draft only links to, such as its company, currency, units, price list, payment terms, project or cost centres, need no right: ERPNext checks a link without the user's permissions.

A return update giving `items` needs create on Sales Invoice too: ERPNext maps the return of the invoice as a new document (`get_mapped_doc`).

Enterich's comment on a draft, with its warnings, needs no further right (REQ-001-PRS-F015).

## Acceptance Criteria Summary

- Customers are readable as catalogued; sales invoices, sales tax templates and receivables too, of the assigned company only.
- Sales invoice drafts are created and updated with exactly the catalogued fields; a posting date given is kept.
- Credit notes are drafted from the invoice's own return, for all or some of its items, never above what is left to return, and never crediting a fixed discount or charge in full for part of an invoice.
- A repeated sales invoice create is refused as a possible duplicate unless the agent allows it.

## Assumptions

Checked against ERPNext v16.52 source:

- An invoice saved with `set_posting_time` 0 gets today, in the site's time zone (System Settings), as posting date at every save.
- Saving through `/api/resource` runs `set_missing_values`: customer name, currency, price list, accounts and the customer's payment terms template are filled in. POST and PUT answer with the saved document under `data`.
- A row saved without a rate, or at 0, gets the price list rate with the pricing rules applied. A given rate is kept unless a pricing rule matches the row; then its name goes into the row's `pricing_rules` and the rate is set anew at every save: a price rule's rate, or for a product rule the price list rate where the item has one. Product pricing rules append free-item rows (`is_free_item`).
- The customer's address, contact, payment terms, price list and accounts are filled in on save only where the draft has none (`update_if_missing`); a customer address of another customer is refused (`validate_party_address_and_contact`).
- ERPNext looks up prices and pricing rules without a permission check, and creates or changes an Item Price from a draft only for a user with write on Item Price; the agent user has none.
- A due date before the posting date, or later than the payment terms allow, is refused on save unless the user is a credit controller.
- ERPNext adds a template's tax rows on save only when Accounts Settings say so (`add_taxes_from_taxes_and_charges_template`); Enterich therefore sends them itself.
- A PUT carrying `modified` is refused with `TimestampMismatchError` when the stored draft has another; rows given in a PUT replace the stored ones.
- Without `age_as_on`, Accounts Receivable ages from today whatever the report date; without `range`, it uses 30, 60, 90, 120. It appends a total row as a list, and a prepared report answers with `prepared_report` set, with an earlier run's rows or none. It reads Sales Invoice and Journal Entry through permission-checked lists, Payment Ledger Entry without a permission check.
- A list call can filter Address by its Dynamic Link rows, and can return Sales Invoice Item fields, one row per item.
- `make_sales_return` maps a submitted sales invoice to an unsaved return (`make_return_doc`), and refuses one that isn't submitted: `is_return` 1, `return_against`, `ignore_pricing_rule` 1, `update_outstanding_for_self` 1; each row at the invoice's rate, its quantity less what submitted returns took back, negative, linked to its invoice row (`sales_invoice_item`); the invoice's taxes. It needs read on the invoice and create on Sales Invoice (`get_mapped_doc`).
- `make_return_doc` negates the invoice's whole `discount_amount` and the amount of every tax row of charge type Actual, whatever is returned; with `additional_discount_percentage`, the totals count the discount anew from the return's total. Tax withholding rows are of charge type Actual.
- The return's quantity left is the invoice row's less the returned, in floating point without rounding (0.3 less 0.1 is 0.19999999999999998); `validate_return` rounds both to the field's precision before comparing.
- A return's `posting_time` isn't copied from the invoice (`no_copy`): it gets the time of the mapping.
- On save, a return is refused when its customer isn't the invoice's, its posting date and time are before the invoice's, a row's rate is above the invoice's, a row returns more than is left (submitted returns counted, drafts not), or no row has a negative quantity (`validate_return`). Frappe sets a new document's `owner` to the session user, whatever the body says.

Checked on a real ERPNext v16 site by hand (2026-11-03):

- `make_sales_return` for a submitted invoice of two items at 50 and 19 % VAT returned the whole invoice at −119; with the row cut to one item and the fields starting with `__`, `name` and `owner` left out, it saved as a draft return at −59.5. ERPNext emptied the payment schedule the return took from the invoice. For an invoice that doesn't exist, it fails with a `TypeError` rather than an answer naming it.

Checked on a real ERPNext v16 site by hand (2026-11-04):

- A submitted invoice of two rows at 2 × 50, with a fixed discount of 10 and a charge of type Actual of 20, returned at one item of one row saved at a net total of −40 and a grand total of −60: the whole discount and charge credited, not a share. Its return carried the time of the mapping as posting time, earlier in the day than the invoice's.

Checked on a real ERPNext v16 site by the end-to-end test:

- The rights in the Rights section suffice, and each is needed (REQ-002-PRS-NF013).

## Open Questions

None at the moment.
