# Changelog

All notable changes to Enterich are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and Enterich uses [Semantic Versioning](https://semver.org/) as defined in [ADR-004](docs/arc42/adr/ADR-004-releases-and-image.md). Besides Added, Changed, Deprecated, Removed, Fixed and Security, a release lists **Rights** when the ERPNext agent user needs different rights, and **Configuration** when environment variables change.

## [Unreleased]

### Changed

- An `ENTERICH_HOST` that can't be resolved, such as `127.0.0.l` with an l for the last 1, stops Enterich with a problem naming `ENTERICH_HOST`. Before, Enterich logged its `start` line and then exited with the server's message, which didn't name the variable (REQ-002-PRS-NF005).

### Fixed

- Enterich starts on a platform that sets `WEB_CONCURRENCY` above 1. Before, it exited right after its `start` line (REQ-002-PRS-NF005).
- A create or update stays a success when Enterich fails unexpectedly while it adds the draft's comment or writes the result: the agent gets the draft with a warning naming the failure, and the log an `error` line. Before, the agent was told the operation failed, though the draft was saved (REQ-001-PRS-F015).
- A fetch of the signing keys ends after 15 seconds and counts as failed, with a `jwks` line whose `reason` is `too slow`. Before, an authorization server answering a little at a time could hold it open far longer, and requests that needed the keys waited (REQ-002-PRS-NF011).
- A General Ledger request that gives an `account` in another letter case, or with accents left out or added, such as `1210 - example bank - ex`, is sent with the stored account name, and a `party` the same. Before, ERPNext found the account by its exact name and refused the request with "Account … does not exists", though Enterich had just found it (REQ-001-PRS-F027).

## [0.7.0] - 2026-11-21

### Changed

- **Tool descriptions:** `create_draft_sales_invoice` and `create_draft_purchase_invoice` say that a draft without `posting_date` has no fixed date: ERPNext gives it the day of each save, so an update on a later day moves it and the due date. Before, they said it defaulted to today. `get_item` says its accounts and cost centres are the item's own defaults, and an empty one means the item group's or the company's apply. `create_draft_payment_entry` says a payment without `references` is an advance without a warning.
- **Inputs (breaking):** `create_draft_journal_entry` and `update_draft_journal_entry` take a row's `debit` and `credit` with at most 2 decimal places, not 3. ERPNext rounds each row to the currency's precision, so rows balanced to the third place were saved unbalanced, and every later update without rows was refused. A repeated create matches the amounts as given, no longer within 0.005 (REQ-006-PRS-F007, REQ-006-PRS-F008).

### Fixed

- An `ENTERICH_ISSUER` the metadata cannot publish, such as `https://999.0.0.1/realms/x`, stops Enterich with a problem naming `ENTERICH_ISSUER`, even when `ENTERICH_RESOURCE_URL` is wrong too. Before, the problem named `ENTERICH_RESOURCE_URL`, which was fine, and neither URL was checked against the metadata while the other broke a URL rule (REQ-002-PRS-NF005).
- A token that names a JWKS key without `alg` of another type than its algorithm, such as an RS256 token with the `kid` of an EC key, is refused with a 401 and a `rejection` line whose reason is `algorithm not the key's`. Before, it got a 500 with an `error` line, and the client wasn't told to get a new token (REQ-002-PRS-NF001).
- A draft's comment that ERPNext answers too late, or whose answer is lost or unreadable, is reported as possibly missing: ERPNext may have stored it. Before, the warning said it couldn't be added, unless the operation's deadline ended the call (REQ-001-PRS-F015).
- A purchase return create against an invoice with a draft return, whose `bill_no` is already on a purchase invoice of the supplier, is refused naming both matches. Before, the refusal named only the draft return, and the agent learnt that the credit note was already booked only from the warnings of a debit note created with `allow_duplicate` (REQ-005-PRS-F009, REQ-001-PRS-F005).
- A create whose duplicate check reaches its limit of 1,000 rows, of sales or purchase invoice drafts with the same party and date or of journal entry drafts of the same date, warns that a duplicate among further drafts may have gone unnoticed, in its result and the draft's comment, and no longer takes the last draft read, which the limit may have cut off, for a duplicate. Before, the check stopped there without a word, and could refuse a create as a duplicate of a draft with more rows (REQ-001-PRS-F005).
- A journal entry create that gives an account in another letter case than ERPNext stores it, or without its accents, is refused as a duplicate of a draft with the same rows. Before, it went through as a second draft, without a warning (REQ-006-PRS-F007, REQ-001-PRS-F027).
- A name given with its accents left out or added, such as `Muller GmbH` for `Müller GmbH`, is taken as the stored one, as ERPNext's database compares names without regard to accents as well as letter case. Before, a payment entry for `Muller GmbH` was refused as for another party than its invoices (REQ-001-PRS-F027).
- A partial return that gives an item code in another letter case than the invoice's, such as `sku-1` for `SKU-1`, returns that item, and one item given twice in two cases is refused as given twice. Before, it was refused as not on the invoice (REQ-001-PRS-F023, REQ-001-PRS-F024).
- A payment entry draft whose invoice in `references` or whose `party` is given in another letter case than ERPNext stores it takes the payment, and the reference is sent with the invoice's stored name. Before, the agent was told the invoice doesn't exist, or that it was another party's, although ERPNext finds names case-insensitively, and could book the payment as an advance without the reference (REQ-007-PRS-F005).
- A failed JWKS fetch logs why: the `jwks` line's `reason` says `status <code>`, `too large`, `no keys` or `no usable signing keys`. Before, all four said `_JwksError`, and an operator facing the 503s couldn't tell a wrong JWKS URL from a key set Enterich can't use (REQ-002-PRS-NF008).
- A JWKS key whose members PyJWT can't read, such as an `alg` given as a list, is skipped like any key Enterich can't use, and a JWKS body nested too deep to parse counts as a failed fetch, with a `jwks` line whose `reason` is `RecursionError`. Before, either one ended the fetch without a `jwks` line, the usable keys in the same set went unused, and the request got a 500 instead of a 503 (REQ-002-PRS-NF008).
- An update of a draft of a kind Enterich doesn't change, such as a Bank Entry journal entry or an internal transfer, is refused naming `name` and the kind it changes. Before, the agent was told the name doesn't exist or isn't permitted, although it could read the draft, and took it for a missing right (REQ-001-PRS-F003).
- A refusal reaches the agent with the message ERPNext raised it with, the last of its messages, not a notice ERPNext sent before it. Before, a purchase draft of a stock item without an expense account was reported with "Expense Head changed…", and the agent never saw why ERPNext refused it, such as a supplier's `bill_no` given twice or a missing field. A message ERPNext sends as a list now reaches the agent with its items; before, the refusal came without a reason (REQ-001-PRS-F008).
- A create or update whose result would exceed 100,000 characters returns the draft without its tables, naming them in `truncated` and in a warning, and the draft gets its "Enterich:" comment. Before, the draft was written but the agent was told the operation was refused, the draft had no comment, and the log recorded a refusal (REQ-001-PRS-NF003).
- A create or update that fails after ERPNext saved the draft, while Enterich builds its result or once the operation's 60 seconds run out, returns the draft's name, `modified` and URL with a warning naming the failure, and the draft gets its comment. Before, the agent was told the operation was refused, though the draft existed (REQ-001-PRS-F015).
- A create or update that fails after ERPNext saved the draft keeps the duplicate warnings Enterich knew before the write, such as "Possible duplicate of SINV-0001" after `allow_duplicate`, ahead of the failure, in the result and in the draft's comment. Before, only the failure warning was left (REQ-001-PRS-F015).
- A repeated create of a sales or purchase invoice draft that gives an item code in another case than the stored one, such as `sku-1` for `SKU-1`, is refused naming `allow_duplicate`. Before, the item codes were compared exactly with those ERPNext saved in the stored case, and a retry left a second draft (REQ-001-PRS-F005).
- `get_item` returns only the item tax templates of the assigned company. Before, it returned every template an item names, other companies' too (REQ-003-PRS-F001).
- **Configuration guide:** Disable Prepared Report Automation is set with `bench execute`. The guide named the System Console, which runs code only where server scripts are enabled, and they aren't by default.

### Rights

- **Item Tax Template:** read, for `get_item`, which reads the company of an item's templates. Without it, `get_item` of an item with item tax templates is refused (REQ-003).

## [0.6.0] - 2026-11-16

### Security

- **Configuration guide:** Frappe's built-in MCP endpoint is turned off with Enable MCP in System Settings (`enable_mcp`). The guide named the site config key `disable_mcp_server`, which Frappe 16.54 ignores, so a site set up by the guide kept the endpoint and its generic tools open to the agent user's API key.
- opentelemetry-api, which the MCP SDK depends on, is 1.45.2: before, a crafted `traceparent` header took quadratic time to parse (GHSA-mf5v-w3w3-f6cg).

### Fixed

- Creates sent at once no longer get past `ENTERICH_MAX_DRAFTS_PER_HOUR`: within one Enterich process, a create holds a lock per DocType from its count to its insert. Before, parallel creates all passed the count before any of them inserted (REQ-001-PRS-F019).
- A return draft never carries `amended_from`, even where ERPNext's mapping of the invoice copies it (as a Property Setter or an app could make it do). Before, Enterich sent the mapping's `amended_from` on, so only ERPNext's stock `no_copy` kept a create from amending a cancelled invoice (REQ-001-PRS-F006).
- A token whose `azp` or `client_id` is present but not a string is refused as naming the wrong client. Before, such a claim counted as absent, so a token with a numeric `azp` and the configured `client_id` was accepted (REQ-002-PRS-NF001).

### Configuration

- A blank `ENTERICH_TOOLS` (empty, or only commas) stops Enterich at start. Before, it started with no tool offered; unset, all operations are offered as before (REQ-001-PRS-F011).

## [0.5.0] - 2026-11-11

### Added

- **Tax summary in invoice results:** `get_sales_invoice`, `get_purchase_invoice` and the results of the invoice and return drafts carry `tax_summary`: per tax row, each rate the items were taxed at, with the amount taxed (`taxable_amount`) and the tax, in the invoice's currency and after any discount, added up from ERPNext's tax per item row and tax row. With rates per item, as in the German setup, a tax row's `rate` stays 0 %; the summary shows the rates used, such as 7 % on 100 and 19 % on 20 on one bill, and an item a row taxes at 0 % (REQ-001-PRS-F022).

### Changed

- **Long texts cut in lists and reports too:** every list and report cuts each text field of its records to 500 characters, as a get does, and names the fields it cut in a new `truncated` (`records.<field>`, usually empty). A bank's or a party's long text can no longer fill most of a result (REQ-001-PRS-NF003).

## [0.4.0] - 2026-11-06

### Added

- **Payment entry drafts:** `create_draft_payment_entry` and `update_draft_payment_entry` draft a payment received from a customer or made to a supplier through one of the company's bank accounts, allocated to the party's open invoices. Enterich refuses an allocation to an invoice that isn't the party's, submitted and open, or above what is outstanding or paid, and a bank reference (`reference_no`) already recorded for the party unless the agent allows it. A part not allocated, which ERPNext books as an advance, and a bank account in another currency than the party's account are named in `warnings`. Cash accounts, internal transfers, refunds and deductions such as a discount aren't drafted. The limit of drafts per hour counts payment entries on their own.
- **Return drafts:** `create_draft_sales_return` and `update_draft_sales_return` draft a credit note against a submitted sales invoice, `create_draft_purchase_return` and `update_draft_purchase_return` a debit note against a submitted purchase invoice, with the supplier's credit note number as `bill_no`. ERPNext's own return of the invoice gives the party, rates, accounts and taxes; the agent returns everything not yet returned or chosen items and quantities, never more than is left. A second draft return against the same invoice, or a credit note number already recorded for the supplier, is refused unless the agent allows it. An invoice with a fixed discount or charge (such as freight) is returned only whole, as ERPNext's return credits those amounts in full. Returns of POS invoices, of invoices that updated stock, were paid on entry or are on hold, and credit notes without returned items aren't drafted. Returns count towards the limit of drafts per hour with their invoices.
- **`add_deduct_tax` and `category` in purchase tax rows:** the tax rows of the purchase invoice and return drafts say whether a row is added or deducted and whether its tax goes into the total or into the items' valuation; `get_purchase_invoice`'s rows add `category` (REQ-005).

### Changed

- **Each write leaves its origin on the draft:** every create and update adds one comment starting with "Enterich:" that names the operation and a call ID, for an update also the inputs it was given, followed by any warnings. Before, a draft got a comment only with warnings. The `operation` log line carries the same `call`, and the client's JSON-RPC `request_id`, so the comment leads to the log line and its session; an `error` line carries the `call` too (REQ-001-PRS-F015, REQ-002-PRS-NF008).
- `update_draft_sales_invoice` and `update_draft_purchase_invoice` refuse a return draft, naming the return's update operation: their rows would break the return's link to the invoice.

### Fixed

- **ERPNext answers in English on every site:** Enterich sends `Accept-Language: en` on each call. For a request with an API key, ERPNext takes the language from the request or System Settings, not from the agent user, so a site with another system language answered in it: messages, the General Ledger's `party_type` and other translated report values, and the texts ERPNext writes on a draft, such as a journal entry's "Reference #… dated …" remark, which are now English. The site needs the Language English enabled, as it is by default (REQ-002-PRS-NF006).
- **VAT rates in tax rows:** the descriptions of the invoice gets and of the invoice and return drafts say that a tax row's `rate` is the rate saved on it: an item with an item tax template is taxed at that template's rate on the rows whose accounts it lists, or not by such a row, so the tax is in `tax_amount`; on purchase invoices, a row with `add_deduct_tax` Deduct is subtracted, and the tax of a row with `category` Valuation isn't in the total (REQ-001 Results).
- **Tax rows ERPNext adds by itself:** a draft saved without tax rows gets, from ERPNext, a row at rate 0 for every account of its items' item tax templates (Accounts Settings `add_taxes_from_item_tax_template`, on by default), with the setup wizard's German templates input VAT among them. The result now warns of such rows, with the tax they carry, on every create and update while they remain, and the update descriptions no longer say that clearing a template leaves no rows (REQ-001-PRS-F020).
- **A Tax Rule's template without its rows:** through the API, ERPNext sets a matching Tax Rule's template on a draft without adding its rows, so the draft names a template but carries no tax. The result now warns, naming the template (REQ-001-PRS-F021). The create descriptions of invoice drafts say to give a tax template, since ERPNext's API adds no rows from a default template or a Tax Rule, unlike its desk.
- **No zero-tax warning for reverse charge:** the warning that a given tax template brought no tax comes only when every tax row is 0, not when Add and Deduct rows cancel out (REQ-001-PRS-F012).

### Rights

- **Payment Entry:** read, create and write only if creator for the new operations, with select on Account, read on Bank Account, and read on Customer and Sales Invoice for a customer's payment, Supplier and Purchase Invoice for a supplier's (REQ-007). Write only if creator goes on Payment Entry too, in the second role of the configuration guide.
- **Returns:** the return operations need the rights of the invoice drafts on Sales Invoice or Purchase Invoice (read, create, write only if creator), with read on Address and Item, select on Account, and select on Customer for a credit note or read on Supplier for a debit note (REQ-004, REQ-005). No tax template right is needed.
- Fewer rights: the sales and purchase drafts need only select on Account, not read.

## [0.3.0] - 2026-11-03

### Added

- **A limit of drafts per hour:** with `ENTERICH_MAX_DRAFTS_PER_HOUR` set, `create_draft_sales_invoice`, `create_draft_purchase_invoice` and `create_draft_journal_entry` count the documents of their type the agent user created in the assigned company in the last hour, and refuse a create at the limit without writing, saying that the operator sets it. A misled or looping agent then can't bury the reviewers in drafts. Documents a person created don't count. Unset, nothing changes.

### Changed

- **Updates only on the agent's own drafts:** `update_draft_sales_invoice`, `update_draft_purchase_invoice` and `update_draft_journal_entry` change only drafts the agent user created, and refuse a draft another user created without writing to it, so that an agent misled by outside text can't rewrite a draft a person prepared. A draft of the agent's that a person then edited can still be updated, with its new `modified`. Enterich asks ERPNext once, at the first update, which user its key belongs to (`frappe.auth.get_logged_user`); no right is needed for that.

### Rights

- **Write only if creator** on Sales Invoice, Purchase Invoice and Journal Entry: take write from the agent's role and give the agent user a second role holding only write with Only If Creator on these DocTypes (configuration guide). ERPNext then refuses the agent user's key a change to, or a discard of, a draft a person created, as Enterich does. Enterich works with the old rights too.

### Configuration

- `ENTERICH_MAX_DRAFTS_PER_HOUR`, optional: the most drafts of each type the agent user may create in an hour, from 1 to 1000. Unset, there is no limit. It counts the hour in `ENTERICH_TIMEZONE`, so set that to the site's time zone, as the configuration guide already asks.

## [0.2.1] - 2026-11-01

### Fixed

- **The MCP Registry:** v0.2.0's release didn't publish Enterich's entry, because the release workflow didn't pass the registry's key to the job that publishes it. 0.2.1 is the first version in the MCP Registry, as `dev.interlusion/enterich`. Enterich itself is unchanged from 0.2.0.

## [0.2.0] - 2026-11-01

### Added

- **The MCP Registry:** each release publishes Enterich's entry, `dev.interlusion/enterich`, from `server.json`. The image carries the label `io.modelcontextprotocol.server.name` with that name, which the registry checks. Enterich runs as a service behind an authorization server; the entry is for finding it, not for a client to start it.

### Changed

- A list in which ERPNext held back fields Enterich asked for is refused, naming the DocType and the read right the agent user lacks. Before, with only select on a DocType or a field above the agent's permission level, Enterich returned such fields as null or false (`list_items` said `is_stock_item: false` for a stock item), and a duplicate check missed duplicates.

### Fixed

- `report_general_ledger`'s description said `currency` names only an account's or party's currency, and REQ-006 that it is null otherwise. ERPNext always names the amounts' currency, so Enterich returns the company's currency there, as it did from the start; both now say so.

### Rights

- Fewer rights: the drafts need none on what they only link to (company, currency, units, price list, payment terms, project, cost centres, and a journal entry's accounts, parties and invoices), a sales draft needs only select on Customer, Trial Balance needs no read on Account, and General Ledger needs read on Account only for the `account` given. ERPNext's roles All and Desk User add their own rights to every desk user (configuration guide).
- No hidden fields: don't raise the permission level of a field Enterich returns above the agent's role, and don't mask it. A list without the field is refused, but a get returns it as empty, and a masked value as a placeholder such as `XXXXXXXX` (configuration guide).

## [0.1.0] - 2026-10-30

The first release.

### Added

- **An MCP server for ERPNext** over stateless Streamable HTTP, with 31 tools in five accounting areas, each with a fixed purpose and input schema. The README lists them; `enterich-X.Y.Z-tools.json` with each release holds their full contract.
- **Access by OAuth:** access tokens from an external authorization server, checked by Enterich itself against the server's keys (issuer, audience, client, subject), and protected resource metadata for MCP clients. The Keycloak guide shows a setup.
- **One ERPNext user:** Enterich calls ERPNext's REST API with the API key of a dedicated agent user and nothing else. Whatever Enterich does, that user's role is the upper limit.
- **Master data:** items.
- **Order to cash:** customers, sales invoices, sales tax templates and Accounts Receivable; draft sales invoices, created and updated.
- **Procure to pay:** suppliers, purchase invoices, purchase tax templates and Accounts Payable; draft purchase invoices, created and updated. A supplier's invoice number already recorded is refused.
- **Record to report:** accounts, cost centres, journal entries, General Ledger and Trial Balance; draft journal entries, created and updated, refused unless they balance.
- **Bank and cash:** bank accounts, bank transactions (unreconciled by default) and payment entries.
- **Drafts only:** the agent can create and update drafts but never submit, cancel, amend or delete. A create that matches an existing document is refused unless the agent says it is meant; an update to a draft that changed since it was read is refused. Warnings, such as a rate a pricing rule changed, are added to the draft as a comment starting with "Enterich:" (reviewing-drafts guide).
- **Limits:** long results and texts are cut and marked, request bodies are limited to 1 MiB, ERPNext calls to 30 s and operations to 60 s.
- **Operations:** one JSON line per event, with no keys, secrets or tokens, and `/healthz`.
- **Image:** `ghcr.io/interlusion/enterich:X.Y.Z` for amd64 and arm64, with SBOM, provenance and an attestation to check before deploying (configuration guide).

### Configuration

- Everything comes from environment variables starting with `ENTERICH_`: the authorization server and the token's expected issuer, audience, client and subject; ERPNext's URL, the agent user's API key and secret, and the company; optionally `ENTERICH_TOOLS` to offer only some operations. The configuration guide lists each variable.

### Rights

- The agent user needs read rights for the reads, report rights for the reports, and create and write for the drafts' DocTypes, never submit, cancel, amend or delete. Each area spec's Rights section lists them; the configuration guide says how to grant them.

[0.1.0]: https://github.com/Interlusion/enterich/releases/tag/v0.1.0
[0.2.0]: https://github.com/Interlusion/enterich/compare/v0.1.0...v0.2.0
[0.2.1]: https://github.com/Interlusion/enterich/compare/v0.2.0...v0.2.1
[0.3.0]: https://github.com/Interlusion/enterich/compare/v0.2.1...v0.3.0
[0.4.0]: https://github.com/Interlusion/enterich/compare/v0.3.0...v0.4.0
[0.5.0]: https://github.com/Interlusion/enterich/compare/v0.4.0...v0.5.0
[0.6.0]: https://github.com/Interlusion/enterich/compare/v0.5.0...v0.6.0
[0.7.0]: https://github.com/Interlusion/enterich/compare/v0.6.0...v0.7.0
[unreleased]: https://github.com/Interlusion/enterich/compare/v0.7.0...HEAD
