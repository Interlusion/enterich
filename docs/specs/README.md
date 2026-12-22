# Requirement Specifications

REQ-001 holds the core: the personas, stories and terms, and what every operation shares. REQ-002 holds the service around the operations. Each further spec holds the operations of one accounting area. Every spec has an intended use, user stories, its requirement rules, user requirements (URS, what is needed), product requirements (PRS, what is built, each with a Definition of Done), acceptance criteria, assumptions and open questions (kept when empty), and always shows the current state. Personas and shared terms live in REQ-001; an area spec defines only the terms its own requirements depend on.

| Spec | Area | Status |
| :- | :- | :- |
| [REQ-001](req-001-core.md) | Core: personas, stories and terms, the rules every operation follows, and those operations of several areas share | Baselined |
| [REQ-002](req-002-service.md) | Service: access and token check, protocol, configuration, logging, limits, health | Baselined |
| [REQ-003](req-003-master-data.md) | Master data: items | Baselined |
| [REQ-004](req-004-order-to-cash.md) | Order to cash: customers, sales invoices, receivables | Baselined |
| [REQ-005](req-005-procure-to-pay.md) | Procure to pay: suppliers, purchase invoices, payables | Baselined |
| [REQ-006](req-006-record-to-report.md) | Record to report: accounts, cost centres, journal entries, ledger, trial balance | Baselined |
| [REQ-007](req-007-bank-and-cash.md) | Bank and cash: bank accounts, bank transactions, payments | Baselined |

Why the specs are cut this way: [ADR-007](../arc42/adr/ADR-007-specs-by-accounting-area.md).

## Reading and writing

- **For any operation, read REQ-001 and the operation's area spec.** [REQ-001's Requirement Rules](req-001-core.md#requirement-rules) say how the area specs relate to it.
- **For access, protocol, configuration, logging, health and the limits on requests and on the wait for ERPNext, read REQ-002,** with REQ-001's terms. What the operations' configuration chooses (the operations offered, the drafts per hour) and the limits on their results are REQ-001's.
- **A rule that operations of more than one area share lives in REQ-001**, naming the operations it applies to (the invoice drafts of REQ-004 and REQ-005, say); an area spec holds only its own operations' rules.
- **An operation belongs to the area of its main DocType or report**: the one it lists, reads, creates or updates. Records it only touches on the way (the addresses in `get_customer`) don't count.
- **The map below decides.** For a DocType or report not yet in it: if one area uses it, that area; if several do, the area in whose work people create and change those records, when that is one area (Address, kept on customers and suppliers alike, is two); otherwise master data. Add the new entry to the map first.

| Area | Main DocTypes and reports |
| :- | :- |
| REQ-003 Master data | Item |
| REQ-004 Order to cash | Customer, Sales Invoice, Sales Taxes and Charges Template, Accounts Receivable |
| REQ-005 Procure to pay | Supplier, Purchase Invoice, Purchase Taxes and Charges Template, Accounts Payable |
| REQ-006 Record to report | Account, Cost Center, Journal Entry, General Ledger, Trial Balance |
| REQ-007 Bank and cash | Bank Account, Bank Transaction, Payment Entry |

## IDs

Requirement, user story and persona IDs always carry the spec's ID: `REQ-004-PRS-F005`, `REQ-001-P1-2`, `REQ-001-P1`, never a bare `PRS-F005`, and each is cited by name, never as a range, so that a search finds every mention. This holds in the specs, the other docs, code comments, tests and commit messages.

The cases of a Definition of Done have keys: `D001` in the spec itself, `REQ-004-D001` everywhere else in this repository. A new case takes the header's `Next case key`, which then moves up one; a reworded case keeps its key, and a dropped case's key is never given again. The spec names no test: each test names the cases it proves, those for which it would fail if the case broke, in a comment above it (`# REQ-004-D001`), and a case no test can prove is marked "(inspection)" at its end. A case over a set ("for each create operation") is proven only by tests that together cover every member. A spec whose header has no `Next case key` has no keys yet; it gets them all in one change.

The project code is **ENTR**. Outside this repository, IDs carry it: `ENTR-REQ-004-PRS-F005`, `ENTR-REQ-004-D001` for a case, or `ENTR-REQ-004` for a whole spec. The code never changes, since other repositories cite it.

## Changes

A **substantive change** adds, removes or rewords a requirement, or changes a term so that a requirement covers other cases; a typo, a link, formatting, a case's key or clearer wording keeps the meaning and isn't one. A spec's `Date` is the date of its last change.

- **Draft:** a spec is Draft until the maintainer baselines it, and edited in place.
- **Baselined, until Enterich's 1.0.0:** still edited in place; a substantive change raises the spec's `Version`, and its commit says why.
- **From Enterich's 1.0.0 on:** a substantive change is folded into the body, and a sibling `req-NNN-name.history.md` records the dated reason, most recent first; the `Version` goes up with each entry. A change that keeps the meaning is made in the body only.

From baseline on, requirement IDs are never renumbered or reused: a removed requirement's ID stays retired, as tests, code comments, commit messages and other repositories cite it.

Deployments keep their own requirements elsewhere and trace them to these IDs. A change a deployment needs arrives here as a change to these specs, never as a deployment fact.
