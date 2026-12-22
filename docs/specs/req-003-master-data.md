# REQ-003: Enterich Master Data — Requirement Specification

| Meta | Value |
| :- | :- |
| **Status** | Baselined |
| **Version** | 1.0 |
| **Date** | 2026-12-22 |
| **Next case key** | D011 |
| **Author** | loxy (drafted with Claude) |

## Intended Use

The operations on master data that serve several accounting areas and are maintained by none of them. The master data here is items. Sales and purchase drafts need exact item codes, and the item's accounts, cost centres and tax templates for the assigned company help the agent fill them in. Read only.

Out of scope: creating or changing items; prices and price lists; stock.

Read [REQ-001](req-001-core.md) first: it holds the personas, user stories and terms, and the rules every operation follows.

## User Stories

The personas (REQ-001-P1 the operator, REQ-001-P3 the bookkeeper and others) are [REQ-001's](req-001-core.md#personas).

- REQ-003-P1-1. As the operator, I need the agent to find the right item and its accounts and tax templates for my company, so that the drafts it prepares use exact codes.

## Requirement Rules

- SHALL = mandatory · SHOULD = recommended · MAY = optional
- Every SHALL verifiable (test / benchmark / inspection / analysis)
- One requirement = one idea

## URS — Functional

#### REQ-003-URS-F001: Read items

**Description**: The agent SHALL be able to find items by code or name and read an item with its defaults and item tax templates for the assigned company.

**Related User Stories**: REQ-003-P1-1 | **Refines**: REQ-001-URS-F001 | **Rationale**: An item's defaults for the company are what a draft row needs.

## PRS — Functional

#### REQ-003-PRS-F001: Item operations

**Description**: Enterich SHALL offer `list_items` and `get_item` as the catalogue below defines them, and `get_item` SHALL return only the assigned company's Item Default row, and only the Item Tax rows whose item tax template is the assigned company's.

**Related URS**: REQ-003-URS-F001

**Definition of Done**:

- D001 `list_items` sends ERPNext exactly the catalogued fields, filters and order.
- D002 `list_items` returns each record with exactly the catalogued fields.
- D003 `list_items` with a `search` returns the items whose item code contains it.
- D004 `list_items` with a `search` returns the items whose item name contains it.
- D005 `list_items` returns a disabled item only with `include_disabled`.
- D006 `get_item` makes exactly the catalogued calls to ERPNext.
- D007 `get_item` returns exactly the catalogued fields.
- D008 An item with Item Default rows for two companies returns only the assigned company's accounts and cost centres.
- D009 An item without an Item Default row for the assigned company returns its accounts and cost centres empty.
- D010 An item with Item Tax rows for templates of two companies returns only those of the assigned company's templates.
- Verification: test.

## Operation Catalogue

REQ-001's [Operation Conventions](req-001-core.md#operation-conventions) apply.

| Operation | Inputs | Returns per record |
| :- | :- | :- |
| `list_items` | `search` (item code, item name), `include_disabled`, `limit`, `offset` | `item_code`, *`item_name`*, `item_group`, `stock_uom`, `is_stock_item`, `disabled` |
| `get_item` | **`item_code`** | as above, plus *`description`*, and for the assigned company `item_tax_templates` \[`item_tax_template`, `tax_category`, `valid_from`\], `income_account`, `expense_account`, `selling_cost_center`, `buying_cost_center` |

### ERPNext calls

| Operations | DocType | Fixed filters | Order |
| :- | :- | :- | :- |
| `list_items`, `get_item` | Item, with its Item Default row for the assigned company and its Item Tax rows | — | `name` |
| `get_item`, for an item with Item Tax rows | Item Tax Template, with `name` and `company`, at most 1,000 | `company` | `name` |

### Rights

| Operations | ERPNext rights of the agent user |
| :- | :- |
| `list_items` | Item: read |
| `get_item` | Item, Item Tax Template: read |

## Acceptance Criteria Summary

- `list_items` and `get_item` work against a fake ERPNext as catalogued.
- An item's defaults and item tax templates are those of the assigned company only.
- Item names and descriptions arrive only under `outside_text`.

## Assumptions

Checked against ERPNext v16.52 source:

- Item Default rows hold an item's defaults per company (`company`, `income_account`, `expense_account`, `selling_cost_center`, `buying_cost_center`).
- An Item Tax Template belongs to one company (`company`). An item's Item Tax rows may name templates of several companies; on a draft's row ERPNext sets only one of the draft's company (`_get_item_tax_template`).

Checked on a real ERPNext v16 site by the end-to-end test:

- The rights in the Rights section suffice, and each is needed (REQ-002-PRS-NF013).

## Open Questions

None at the moment.
