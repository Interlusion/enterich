"""A fake ERPNext v16 REST API: records every request, answers from memory."""

import copy
import json
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, cast
from urllib.parse import unquote

import anyio
import httpx2

COMPANY = "Example GmbH"
# The agent user, whom the API key belongs to
AGENT = "agent@example.com"

# The v16 fields the fake lets a list select or filter on; ERPNext refuses any other.
# tests/e2e/test_fake.py holds them, and the fake's records, refusals and report rows, to
# the end-to-end site.
STANDARD_FIELDS = {"name", "owner", "creation", "modified", "modified_by", "docstatus", "idx"}
FIELDS: dict[str, set[str]] = {
    "Item": {
        "item_code",
        "item_name",
        "item_group",
        "stock_uom",
        "is_stock_item",
        "disabled",
        "description",
    },
    "Customer": {
        "customer_name",
        "customer_type",
        "customer_group",
        "tax_id",
        "default_currency",
        "disabled",
        "payment_terms",
    },
    "Address": {
        "address_type",
        "is_primary_address",
        "address_line1",
        "address_line2",
        "city",
        "pincode",
        "country",
    },
    "Sales Invoice": {
        "company",
        "customer",
        "customer_name",
        "posting_date",
        "due_date",
        "currency",
        "net_total",
        "grand_total",
        "outstanding_amount",
        "status",
        "is_return",
        "taxes_and_charges",
        "total_taxes_and_charges",
        "return_against",
        "remarks",
    },
    "Sales Invoice Item": {
        "item_code",
        "item_name",
        "description",
        "qty",
        "uom",
        "rate",
        "amount",
        "income_account",
        "item_tax_template",
        "cost_center",
        "is_free_item",
    },
    "Sales Taxes and Charges Template": {
        "title",
        "is_default",
        "tax_category",
        "disabled",
        "company",
    },
    "Item Tax Template": {"title", "company", "disabled"},
    "Supplier": {
        "supplier_name",
        "supplier_type",
        "supplier_group",
        "tax_id",
        "default_currency",
        "disabled",
        "payment_terms",
    },
    "Purchase Invoice": {
        "company",
        "supplier",
        "supplier_name",
        "bill_no",
        "bill_date",
        "posting_date",
        "due_date",
        "currency",
        "net_total",
        "grand_total",
        "outstanding_amount",
        "status",
        "is_return",
        "taxes_and_charges",
        "total_taxes_and_charges",
        "return_against",
        "remarks",
        "update_stock",
        "on_hold",
    },
    "Purchase Invoice Item": {
        "item_code",
        "item_name",
        "description",
        "qty",
        "uom",
        "rate",
        "amount",
        "expense_account",
        "item_tax_template",
        "cost_center",
        "is_free_item",
    },
    "Purchase Taxes and Charges Template": {
        "title",
        "is_default",
        "tax_category",
        "disabled",
        "company",
    },
    "Account": {
        "account_number",
        "account_name",
        "root_type",
        "account_type",
        "parent_account",
        "is_group",
        "disabled",
        "company",
    },
    "Cost Center": {
        "cost_center_number",
        "cost_center_name",
        "parent_cost_center",
        "is_group",
        "disabled",
        "company",
    },
    "Journal Entry": {
        "voucher_type",
        "posting_date",
        "total_debit",
        "total_credit",
        "user_remark",
        "cheque_no",
        "cheque_date",
        "company",
    },
    "Journal Entry Account": {
        "account",
        "account_currency",
        "party_type",
        "party",
        "debit_in_account_currency",
        "credit_in_account_currency",
        "cost_center",
        "reference_type",
        "reference_name",
        "user_remark",
    },
    "Fiscal Year": {"year", "disabled", "year_start_date", "year_end_date"},
    "Bank Account": {
        "account_name",
        "bank",
        "account",
        "iban",
        "bank_account_no",
        "is_default",
        "is_company_account",
        "company",
        "party_type",
        "party",
        "disabled",
    },
    "Bank Transaction": {
        "date",
        "status",
        "bank_account",
        "company",
        "currency",
        "deposit",
        "withdrawal",
        "included_fee",
        "allocated_amount",
        "unallocated_amount",
        "party_type",
        "party",
        "description",
        "reference_number",
        "transaction_type",
        "bank_party_name",
        "bank_party_iban",
        "bank_party_account_number",
    },
    "Bank Transaction Payments": {
        "payment_document",
        "payment_entry",
        "allocated_amount",
        "clearance_date",
    },
    "Payment Entry": {
        "payment_type",
        "posting_date",
        "company",
        "mode_of_payment",
        "party_type",
        "party",
        "party_name",
        "paid_from",
        "paid_from_account_currency",
        "paid_to",
        "paid_to_account_currency",
        "paid_amount",
        "received_amount",
        "unallocated_amount",
        "reference_no",
        "reference_date",
        "clearance_date",
        "bank_account",
        "remarks",
    },
    "Payment Entry Reference": {"reference_doctype", "reference_name", "allocated_amount"},
    "Fiscal Year Company": {"company"},
    "Dynamic Link": {"link_doctype", "link_name"},
}
# The search fields among FIELDS, from v16's DocTypes: with select only, a list returns
# these and the standard fields (get_permitted_fields)
SEARCH_FIELDS: dict[str, set[str]] = {
    "Item": {"item_name", "description", "item_group"},
    "Customer": {"customer_group"},
    "Address": {"country"},
    "Sales Invoice": {"posting_date", "due_date", "customer", "outstanding_amount"},
    "Supplier": {"supplier_group"},
    "Purchase Invoice": {"posting_date", "supplier", "bill_no", "outstanding_amount"},
    "Account": {"account_number"},
    "Cost Center": {"parent_cost_center", "is_group"},
    "Journal Entry": {"voucher_type", "posting_date", "cheque_no"},
    "Bank Account": {"bank", "account"},
}
# DocType -> {table field: child DocType}
TABLES: dict[str, dict[str, str]] = {
    "Item": {"item_defaults": "Item Default", "taxes": "Item Tax"},
    "Address": {"links": "Dynamic Link"},
    "Sales Invoice": {"items": "Sales Invoice Item", "taxes": "Sales Taxes and Charges"},
    "Sales Taxes and Charges Template": {"taxes": "Sales Taxes and Charges"},
    "Purchase Invoice": {"items": "Purchase Invoice Item", "taxes": "Purchase Taxes and Charges"},
    "Purchase Taxes and Charges Template": {"taxes": "Purchase Taxes and Charges"},
    "Journal Entry": {"accounts": "Journal Entry Account"},
    "Fiscal Year": {"companies": "Fiscal Year Company"},
    "Bank Transaction": {"payment_entries": "Bank Transaction Payments"},
    "Payment Entry": {"references": "Payment Entry Reference"},
}
# Reports whose JSON sets add_total_row: Frappe appends a total row as a list
TOTAL_ROW_REPORTS = {"Accounts Receivable", "Accounts Payable"}
# The naming series of the drafts that aren't invoices
SERIES = {"Journal Entry": "ACC-JV-2026-", "Payment Entry": "ACC-PAY-2026-"}
# invoice DocType -> (party DocType, naming series)
INVOICES = {
    "Sales Invoice": ("Customer", "ACC-SINV-2026-"),
    "Purchase Invoice": ("Supplier", "ACC-PINV-2026-"),
}
STOCK_NOT_BILLED = "2100 - Stock Received But Not Billed - EX"
# The accounts a purchase row can name; a link is saved in the stored name's case
ACCOUNTS = {a.lower(): a for a in ("5000 - Cost - EX", "4930 - Office - EX", STOCK_NOT_BILLED)}
# Party DocType -> (the party's receivable or payable account, its invoices' DocType)
PARTY_ACCOUNTS = {
    "Customer": ("1400 - Debtors - EX", "Sales Invoice"),
    "Supplier": ("1600 - Creditors - EX", "Purchase Invoice"),
}
# Payment Terms Template -> credit days of its one term
TERMS = {"Net 30": 30, "Net 14": 14}


@dataclass
class Received:
    method: str
    path: str
    params: dict[str, Any]
    headers: dict[str, str]
    body: Any

    def param(self, name: str) -> Any:
        """A query parameter, JSON-decoded where ERPNext expects JSON."""
        value = self.params.get(name)
        if isinstance(value, str) and value[:1] in "[{":
            return json.loads(value)
        return value


@dataclass
class FakeErpnext:
    docs: dict[str, dict[str, dict[str, Any]]] = field(
        default_factory=dict[str, dict[str, dict[str, Any]]]
    )
    received: list[Received] = field(default_factory=list[Received])
    # path -> (status, JSON body): the next request to that path gets it
    failures: dict[str, tuple[int, Any]] = field(default_factory=dict[str, tuple[int, Any]])
    delay: float = 0.0
    # The company currency's decimal places, which a journal entry's rows are rounded to
    currency_precision: int = 2
    # path -> seconds: every request to that path waits that long
    slow: dict[str, float] = field(default_factory=dict[str, float])
    set_cookie: bool = False
    redirect: bool = False
    huge_response: bool = False
    raw: tuple[int, bytes] | None = None  # (status, body) for every request
    # The side doors Enterich used (REQ-001-PRS-F006); the integration tests' fixture fails
    # on any
    doors: list[str] = field(default_factory=list[str])
    # report name -> rows, as the report's execute() returns them
    reports: dict[str, list[dict[str, Any]]] = field(
        default_factory=dict[str, list[dict[str, Any]]]
    )
    prepared: set[str] = field(default_factory=set[str])
    # DocTypes the agent user may only select: lists filter on every field but return only
    # the standard and search fields asked for, never a child table's fields
    select_only: set[str] = field(default_factory=set[str])
    # reports set as snapshot reports, answered from the last DuckDB sync
    snapshots: set[str] = field(default_factory=set[str])
    # The site's today, which a draft without set_posting_time gets at every save
    today: str = "2026-10-29"
    # The site's now, an inserted document's `creation`: the frozen clock's in Kiritimati
    now: str = "2026-10-29 02:00:00.000000"
    # item code -> price list rate
    prices: dict[str, float] = field(default_factory=dict[str, float])
    # item code -> the rate a price pricing rule sets
    rules: dict[str, float] = field(default_factory=dict[str, float])
    # item code -> the free item a product pricing rule adds; the paid row gets the price
    # list's rate where `prices` has one, whatever rate was given
    free_items: dict[str, str] = field(default_factory=dict[str, str])
    # Item codes of stock items under perpetual inventory: their expense account on a
    # purchase invoice becomes Stock Received But Not Billed (set_expense_account)
    stock_items: set[str] = field(default_factory=set[str])
    # Accounts Settings' check_supplier_invoice_uniqueness
    unique_bills: bool = False
    # item code -> {tax account: rate, or NOT_APPLICABLE} of the item's item tax template; a
    # draft saved without tax rows gets a row per account (add_taxes_from_item_tax_template,
    # on by default), and an item is taxed at its rate on that account's row, or not by it
    # (_get_tax_rate)
    item_taxes: dict[str, dict[str, float | str]] = field(
        default_factory=dict[str, dict[str, float | str]]
    )
    # party -> the tax template of its Tax Rule, which a draft without one gets as
    # taxes_and_charges on save, without the template's rows (set_missing_values)
    tax_rules: dict[str, str] = field(default_factory=dict[str, str])
    comments: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    saves: int = 0
    # The user the API key belongs to: the owner of every document inserted
    agent_user: str = AGENT

    def add(self, doctype: str, doc: dict[str, Any]) -> dict[str, Any]:
        self.docs.setdefault(doctype, {})[doc["name"]] = doc
        return doc

    def fail(self, path: str, status: int, body: Any) -> None:
        self.failures[path] = (status, body)

    def named(self, doctype: str, name: str) -> dict[str, Any] | None:
        """The document ERPNext finds for `name`, which it compares as its collation does."""
        docs = self.docs.get(doctype, {})
        if name in docs:
            return docs[name]
        return next((d for n, d in docs.items() if _folded(n) == _folded(name)), None)

    def writes(self, path: str = "") -> list[Received]:
        """The POST and PUT requests received, those to `path` and below when given."""
        return [r for r in self.received if r.method in ("POST", "PUT") and r.path.startswith(path)]

    def lists(self, path: str) -> list[Received]:
        """The list calls: GET requests to `path` itself."""
        return [r for r in self.received if r.method == "GET" and r.path == path]

    def transport(self) -> httpx2.MockTransport:
        return httpx2.MockTransport(self.handle)

    async def handle(self, request: httpx2.Request) -> httpx2.Response:
        params = dict(request.url.params.multi_items())
        body = json.loads(request.content) if request.content else None
        self.received.append(
            Received(request.method, request.url.path, params, dict(request.headers), body)
        )
        if door := _door(request, body):
            self.doors.append(door)
            return httpx2.Response(403, json=error(403, "PermissionError", door))
        if self.delay:
            await anyio.sleep(self.delay)
        if pause := self.slow.get(request.url.path):
            await anyio.sleep(pause)
        headers = {"set-cookie": "sid=abc; Path=/"} if self.set_cookie else {}
        if self.redirect:
            return httpx2.Response(302, headers={"location": "https://elsewhere.example.net/"})
        if self.raw is not None:
            return httpx2.Response(self.raw[0], content=self.raw[1])
        if self.huge_response:
            return httpx2.Response(200, content=b'{"data": "' + b"x" * (20 * 1024 * 1024) + b'"}')
        if request.url.path in self.failures:
            status, failure = self.failures.pop(request.url.path)
            return httpx2.Response(status, json=failure, headers=headers)
        if request.url.path.startswith("/api/resource/"):
            # One segment per DocType and name, each percent-decoded on its own
            raw = request.url.raw_path.decode().partition("?")[0]
            doctype, *rest = [unquote(s) for s in raw.removeprefix("/api/resource/").split("/")]
            if request.method == "GET" and not rest:
                if problem := _unknown_field(doctype, params):
                    return httpx2.Response(417, json=error(417, "DataError", problem))
                data = self._list(doctype, params)
                return httpx2.Response(200, json={"data": data}, headers=headers)
            if request.method == "POST" and not rest:
                return self._insert(doctype, cast("dict[str, Any]", body))
            if request.method == "PUT" and len(rest) == 1:
                return self._update(doctype, rest[0], cast("dict[str, Any]", body))
        if request.url.path == TAXES_METHOD and request.method == "GET":
            template = self.docs.get(params["master_doctype"], {}).get(params["master_name"])
            if template is None:  # v16 checks the read right on a template it can't find
                refused = error(403, "PermissionError", "Not permitted", bare=True)
                return httpx2.Response(403, json=refused)
            rows = [{k: v for k, v in r.items() if k != "doctype"} for r in template["taxes"]]
            return httpx2.Response(200, json={"message": rows})
        if request.url.path in RETURN_METHODS:
            return self._return_of(RETURN_METHODS[request.url.path], params.get("source_name", ""))
        if request.url.path == COMMENT_METHOD and request.method in ("POST", "PUT"):
            comment = cast("dict[str, Any]", body)
            self.comments.append(comment)
            return httpx2.Response(200, json={"message": {"name": "c1", **comment}})
        if request.url.path == "/api/method/frappe.desk.query_report.run":
            return httpx2.Response(200, json={"message": self._report(params)}, headers=headers)
        if request.url.path == LOGGED_USER_METHOD and request.method == "GET":
            return httpx2.Response(200, json={"message": self.agent_user}, headers=headers)
        if request.url.path == "/api/method/frappe.client.get":
            doc = self.named(params.get("doctype", ""), params.get("name", ""))
            if doc is None:
                return _missing(params.get("doctype", ""), params.get("name", ""))
            return httpx2.Response(200, json={"message": doc}, headers=headers)
        return httpx2.Response(404, json=error(404, "DoesNotExistError", "No such route"))

    def _insert(self, doctype: str, body: dict[str, Any]) -> httpx2.Response:
        series = SERIES.get(doctype) or INVOICES[doctype][1]
        name = f"{series}{101 + len(self.docs.get(doctype, {})):05d}"
        # Frappe sets the owner to the session user and the creation time, whatever the
        # body says
        doc = {
            "doctype": doctype,
            "name": name,
            **body,
            "owner": self.agent_user,
            "creation": self.now,
        }
        return self._save(doctype, copy.deepcopy(doc))

    def _update(self, doctype: str, name: str, body: dict[str, Any]) -> httpx2.Response:
        stored = self.docs.get(doctype, {}).get(name)
        if stored is None:
            return _missing(doctype, name)
        if _timestamp(body.get("modified")) != _timestamp(stored["modified"]):
            message = (
                f"Error: {name} ({doctype}) has been modified after you have opened it "
                f"({stored['modified']}, {body.get('modified')}). "
                "Please refresh to get the latest document."
            )
            return httpx2.Response(417, json=error(417, "TimestampMismatchError", message))
        if stored["docstatus"] == 2:  # check_docstatus_transition: no server message
            body = {
                "exc_type": "ValidationError",
                "exception": "frappe.exceptions.ValidationError: Cannot edit cancelled document",
                "exc": json.dumps(["Traceback (most recent call last):\n  ... ValidationError"]),
            }
            return httpx2.Response(417, json=body)
        if stored["docstatus"] == 1:
            # The first field changed, by its name where v16 gives its label; v16 lets a
            # field marked allow_on_submit change, and saves a body that changes nothing
            changed = next((k for k in body if k != "modified" and body[k] != stored.get(k)), None)
            if changed is None:
                return httpx2.Response(200, json={"data": stored})
            message = (
                f" Not allowed to change <strong>{changed}</strong> after submission from "
                f"<strong>{stored.get(changed)}</strong> to <strong>{body[changed]}</strong>"
            )
            return httpx2.Response(417, json=error(417, "UpdateAfterSubmitError", message))
        doc = copy.deepcopy(stored)
        doc.update({k: copy.deepcopy(v) for k, v in body.items() if k != "modified"})
        return self._save(doctype, doc)

    def _save(self, doctype: str, doc: dict[str, Any]) -> httpx2.Response:
        """Save an invoice draft as v16 does: posting date, due date, prices, pricing rules,
        accounts, totals."""
        if doctype == "Journal Entry":
            return self._save_journal(doc)
        if doctype == "Payment Entry":
            return self._save_payment(doc)
        if doc.get("is_return"):
            return self._save_return(doctype, doc)
        party_type, _ = INVOICES[doctype]
        party_field = party_type.lower()
        party = self.named(party_type, doc.get(party_field, ""))
        if party is None:
            message = f"Could not find {party_type}: {doc.get(party_field)}"
            return httpx2.Response(417, json=error(417, "LinkValidationError", message))
        if not doc.get("set_posting_time"):
            doc["posting_date"] = self.today
        # ERPNext sets a stock item's expense account first, then checks the due date, then
        # the supplier's bill (validate_supplier_invoice)
        notices = self._expense_notices(doc) if doctype == "Purchase Invoice" else []
        if problem := _due_date(doctype, doc, party):
            refusal = error(417, "ValidationError", problem, notices=notices)
            return httpx2.Response(417, json=refusal)
        if self.unique_bills and doc.get("bill_no") and (other := self._same_bill(doc)):
            message = f"Supplier Invoice No exists in Purchase Invoice {other}"
            refusal = error(417, "ValidationError", message, notices=notices)
            return httpx2.Response(417, json=refusal)
        rows = [r for r in _rows(doc, "items") if not r.get("is_free_item")]
        for row in rows:
            code = row["item_code"]
            # A row a pricing rule applies to gets its rate anew, whatever was given
            # (calculate_item_rate): a price rule's, or under a product rule the price list's
            if code in self.rules:
                rate = self.rules[code]
            elif code in self.free_items and code in self.prices:
                rate = self.prices[code]
            else:
                rate = row.get("rate") or self.prices.get(code, 0.0)
            # Rounded to the field's precision: the site's float precision, the currency's
            row.update(qty=float(round(row["qty"], 3)), rate=float(round(rate, 2)), is_free_item=0)
            row.pop("pricing_rules", None)
            if code in self.rules or code in self.free_items:
                row["pricing_rules"] = '[\n "PRLE-0001"\n]'
        for code in [r["item_code"] for r in rows if r["item_code"] in self.free_items]:
            free = {"item_code": self.free_items[code], "qty": 1.0, "rate": 0.0, "is_free_item": 1}
            # The free-item row names its rule bare, not as a list
            rows.append({**free, "pricing_rules": "PRLE-0001"})
        for row in rows:
            row.update(doctype=f"{doctype} Item", amount=float(round(row["qty"] * row["rate"], 2)))
            row.setdefault("uom", "Nos")
            if doctype == "Purchase Invoice":
                account = row.get("expense_account") or "5000 - Cost - EX"
                row["expense_account"] = ACCOUNTS.get(account.lower(), account)
                if row["item_code"] in self.stock_items and not doc.get("update_stock"):
                    row["expense_account"] = STOCK_NOT_BILLED
        net_total = float(round(sum(r["amount"] for r in rows), 2))
        if not doc.get("taxes_and_charges") and doc.get(party_field) in self.tax_rules:
            doc["taxes_and_charges"] = self.tax_rules[doc[party_field]]
        taxes = _rows(doc, "taxes") or self._item_tax_rows(rows)
        if doctype == "Purchase Invoice" and not any(
            r["item_code"] in self.stock_items for r in rows
        ):
            # validate_stock_or_nonstock_items: no valuation without a stock item
            for tax in taxes:
                if tax.get("category") in ("Valuation", "Valuation and Total"):
                    tax["category"] = "Total"
        for tax in taxes:
            tax["tax_amount"] = self._tax_amount(tax, rows, net_total)
        total_taxes = _tax_total(taxes)
        self.saves += 1
        doc.update(items=rows, taxes=taxes)
        set_item_wise_tax(doc, self.item_taxes)
        doc.update(
            **{f"{party_field}_name": party[f"{party_field}_name"]},
            currency="EUR",
            net_total=net_total,
            total_taxes_and_charges=total_taxes,
            grand_total=round(net_total + total_taxes, 2),
            outstanding_amount=round(net_total + total_taxes, 2),
            status="Draft",
            docstatus=0,
            modified=f"2026-10-28 12:00:00.{self.saves:06d}",
        )
        self.add(doctype, doc)
        return httpx2.Response(200, json={"data": doc})

    def _returned(self, doctype: str, invoice: str) -> dict[str, float]:
        """Invoice row -> the quantity submitted returns took back (get_already_returned_items);
        draft returns don't count."""
        link = RETURN_LINKS[doctype]
        taken: dict[str, float] = {}
        for other in self.docs.get(doctype, {}).values():
            mine = other.get("is_return") and other.get("return_against") == invoice
            if mine and other.get("docstatus") == 1:
                for row in _rows(other, "items"):
                    taken[row[link]] = taken.get(row[link], 0.0) + abs(row["qty"])
        return taken

    def _return_of(self, doctype: str, name: str) -> httpx2.Response:
        """make_sales_return or make_debit_note: the unsaved return of a submitted invoice,
        each row at what is left to return, negative, linked to its invoice row."""
        invoice = self.named(doctype, name)
        if invoice is None:  # make_return_doc reads the company of a missing invoice
            message = "TypeError: cannot unpack non-iterable NoneType object"
            return httpx2.Response(500, json={"exc_type": "TypeError", "exception": message})
        if invoice["docstatus"] != 1:
            message = "Cannot map because following condition fails: docstatus=1"
            return _refused(417, "ValidationError", message)
        return httpx2.Response(200, json={"message": self.mapped_return(doctype, name)})

    def mapped_return(self, doctype: str, name: str) -> dict[str, Any]:
        """The return make_return_doc maps of a submitted invoice: what is left in floating
        point, a debit note's received and rejected quantities at what is left of the
        invoice row's, the whole fixed discount and charges negated, the mapping's time."""
        invoice = self.docs[doctype][name]
        link = RETURN_LINKS[doctype]
        taken = self._returned(doctype, name)
        items: list[dict[str, Any]] = []
        for number, row in enumerate(_rows(invoice, "items"), start=1):
            row_name = row.get("name") or f"{name}-{number}"
            left = row["qty"] - taken.get(row_name, 0.0)
            item = {k: v for k, v in row.items() if k not in ("amount", "pricing_rules")}
            item.update(
                {"name": None, "__islocal": 1, "parent": None, "qty": -left, link: row_name}
            )
            if "stock_qty" in row:
                item["stock_qty"] = -left * row.get("conversion_factor", 1.0)
            if doctype == "Purchase Invoice":
                item.update(received_qty=-left, rejected_qty=0.0)
            items.append(item)
        doc = {
            **{k: v for k, v in invoice.items() if k not in ("modified", "creation", "status")},
            "name": None,
            "__islocal": 1,
            "__unsaved": 1,
            "owner": self.agent_user,
            "docstatus": 0,
            "is_return": 1,
            "return_against": name,
            "ignore_pricing_rule": 1,
            "update_outstanding_for_self": 1,
            "set_posting_time": 1,
            "posting_time": self.now.split(" ")[1],  # no_copy: the time of the mapping
            "remarks": None,
            "items": items,
            "taxes": [
                {
                    **t,
                    "name": None,
                    "__islocal": 1,
                    **(
                        {"tax_amount": -t["tax_amount"]} if t.get("charge_type") == "Actual" else {}
                    ),
                }
                for t in _rows(invoice, "taxes")
            ],
        }
        if invoice.get("discount_amount"):
            doc["discount_amount"] = -invoice["discount_amount"]
        if doctype == "Sales Invoice":
            doc["posting_date"] = self.today
        else:  # the debit note keeps the invoice's posting date and bill_no
            doc["bill_date"] = None
        return copy.deepcopy(doc)

    def _item_tax_rows(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """append_taxes_from_item_tax_template: a row at rate 0 per account of the items'
        item tax templates."""
        accounts = dict.fromkeys(a for r in rows for a in self.item_taxes.get(r["item_code"], {}))
        return [
            {
                "charge_type": "On Net Total",
                "account_head": account,
                "rate": 0.0,
                "description": account,
                "set_by_item_tax_template": 1,
                "category": "Total",
                "add_deduct_tax": "Add",
            }
            for account in accounts
        ]

    def _tax_amount(
        self, tax: dict[str, Any], rows: list[dict[str, Any]], net_total: float
    ) -> float:
        """A row's tax: each item at its item tax template's rate for the row's account, if
        the template lists it, else at the row's rate."""
        account = tax["account_head"]
        if not any(account in self.item_taxes.get(r["item_code"], {}) for r in rows):
            return float(round(net_total * tax["rate"] / 100, 2))
        rates = [_item_rate(self.item_taxes, r, tax) for r in rows]
        return float(
            round(
                sum(
                    r["amount"] * rate / 100
                    for r, rate in zip(rows, rates, strict=True)
                    if rate != NOT_APPLICABLE
                ),
                2,
            )
        )

    def _save_return(self, doctype: str, doc: dict[str, Any]) -> httpx2.Response:
        """Save a return draft as v16's validate_return does: the invoice's party, a posting
        date and time not before its, each row linked to an invoice row, negative, at most
        what is left at the field's precision and at most the invoice's rate; then the
        totals, negative, a charge of type Actual as given, and no payment schedule."""
        party_type, _ = INVOICES[doctype]
        party_field = party_type.lower()
        invoice = self.named(doctype, doc.get("return_against", ""))
        if invoice is None:
            return _refused(
                417, "ValidationError", f"Invalid Return Against: {doc.get('return_against')}"
            )
        if invoice[party_field] != doc.get(party_field):
            message = (
                f"The {party_type} {doc.get(party_field)} does not match with the {party_type} "
                f"{invoice[party_field]} in the {doctype} {invoice['name']}"
            )
            return _refused(417, "ValidationError", message)
        posted = (invoice["posting_date"], invoice.get("posting_time") or "00:00:00")
        if (doc["posting_date"], doc.get("posting_time") or "00:00:00") < posted:
            message = f"Posting timestamp must be after {posted[0]} {posted[1]}"
            return _refused(417, "ValidationError", message)
        link = RETURN_LINKS[doctype]
        originals = {
            r.get("name") or f"{invoice['name']}-{n}": r
            for n, r in enumerate(_rows(invoice, "items"), start=1)
        }
        taken = self._returned(doctype, invoice["name"])
        rows = _rows(doc, "items")
        for number, row in enumerate(rows, start=1):
            original = originals.get(row.get(link, ""))
            if original is None:
                message = (
                    f"Row # {number}: Returned Item {row['item_code']} does not exist in "
                    f"{doctype} {invoice['name']}"
                )
                return _refused(417, "ValidationError", message)
            if row["qty"] > 0:
                return _refused(417, "ValidationError", "Qty must be negative in return document")
            left = round(original["qty"] - taken.get(row[link], 0.0), 3)
            if round(-row["qty"], 3) > left:
                message = (
                    f"Row # {number}: Cannot return more than {left} for Item {row['item_code']}"
                )
                return _refused(417, "StockOverReturnError", message)
            if doctype == "Sales Invoice" and row["rate"] > original["rate"]:
                message = (
                    f"Row # {number}: Rate cannot be greater than the rate used in {doctype} "
                    f"{invoice['name']}"
                )
                return _refused(417, "ValidationError", message)
            row.update(doctype=f"{doctype} Item", amount=float(round(row["qty"] * row["rate"], 2)))
            row.setdefault("is_free_item", 0)
            # set_expense_account makes no exception for a return
            if row["item_code"] in self.stock_items and doctype == "Purchase Invoice":
                row["expense_account"] = STOCK_NOT_BILLED
        if not any(row["qty"] < 0 for row in rows):
            message = (
                "At least one item should be entered with negative quantity in return document"
            )
            return _refused(417, "ValidationError", message)
        net_total = float(round(sum(r["amount"] for r in rows), 2))
        taxes = _rows(doc, "taxes")
        for tax in taxes:
            if tax.get("charge_type") != "Actual":
                tax["tax_amount"] = self._tax_amount(tax, rows, net_total)
        total_taxes = _tax_total(taxes)
        grand_total = round(net_total + total_taxes, 2)
        self.saves += 1
        doc.update(items=rows, taxes=taxes)
        set_item_wise_tax(doc, self.item_taxes)
        doc.update(
            net_total=net_total,
            total_taxes_and_charges=total_taxes,
            grand_total=grand_total,
            outstanding_amount=grand_total,  # update_outstanding_for_self
            payment_schedule=[],
            status="Draft",
            docstatus=0,
            modified=f"2026-10-28 12:00:00.{self.saves:06d}",
        )
        self.add(doctype, doc)
        return httpx2.Response(200, json={"data": doc})

    def _save_journal(self, doc: dict[str, Any]) -> httpx2.Response:
        """Save a journal entry draft as v16 does at save; the balance and a Bank Entry's
        reference are checked only on submit."""
        if not doc.get("posting_date"):
            message = "Error: Value missing for Journal Entry: Posting Date"
            return _refused(417, "MandatoryError", message)
        accounts = self.docs.get("Account", {})
        rows = _rows(doc, "accounts")
        for number, row in enumerate(rows, start=1):
            known = accounts.get(row["account"], {})
            if known.get("account_currency", "EUR") != "EUR" and not doc.get("multi_currency"):
                message = "Please check Multi Currency option to allow accounts with other currency"
                return _refused(417, "ValidationError", message)
            if known.get("account_type") in ("Receivable", "Payable") and not (
                row.get("party_type") and row.get("party")
            ):
                message = (
                    f"Row {number}: Party Type and Party is required for Receivable / Payable "
                    f"account {row['account']}"
                )
                return _refused(417, "ValidationError", message)
            # Rounded to the currency's precision before the totals are summed
            places = self.currency_precision
            debit = float(round(row.get("debit_in_account_currency") or 0.0, places))
            credit = float(round(row.get("credit_in_account_currency") or 0.0, places))
            if not debit and not credit:
                message = f"Row {number}: Both Debit and Credit values cannot be zero"
                return _refused(417, "ValidationError", message)
            if debit and credit:
                message = "You cannot credit and debit same account at the same time"
                return _refused(417, "ValidationError", message)
            row.update(
                doctype="Journal Entry Account",
                debit_in_account_currency=debit,
                credit_in_account_currency=credit,
                debit=debit,
                credit=credit,
                account_currency="EUR",
                exchange_rate=1.0,
            )
        if doc.get("cheque_no") and not doc.get("cheque_date"):  # create_remarks
            return _refused(417, "MandatoryError", "Please enter Reference date")
        total_debit = round(sum(r["debit"] for r in rows), 2)
        total_credit = round(sum(r["credit"] for r in rows), 2)
        self.saves += 1
        doc.update(
            accounts=rows,
            voucher_type=doc.get("voucher_type") or "Journal Entry",
            total_debit=total_debit,
            total_credit=total_credit,
            difference=round(total_debit - total_credit, 2),
            docstatus=0,
            modified=f"2026-10-28 12:00:00.{self.saves:06d}",
        )
        self.add("Journal Entry", doc)
        return httpx2.Response(200, json={"data": doc})

    def _save_payment(self, doc: dict[str, Any]) -> httpx2.Response:
        """Save a payment entry draft as v16's validate does for a payment received from a
        customer or made to a supplier: the amounts first, then the party's account, the
        references and the totals."""
        party_type = str(doc.get("party_type"))
        party = self.named(party_type, doc.get("party", ""))
        if party is None:
            message = f"{party_type} {doc.get('party')} does not exist"
            return _refused(417, "ValidationError", message)
        doc["party"] = party["name"]  # a link is saved in the stored name's case
        mandatory = (("paid_amount", "Paid Amount"), ("received_amount", "Received Amount"))
        for amount, label in mandatory:
            if not doc.get(amount):  # validate_mandatory, before set_amounts
                return _refused(417, "ValidationError", f"{label} is mandatory")
        party_account, invoice_type = PARTY_ACCOUNTS[party_type]
        receive = doc.get("payment_type") == "Receive"
        party_field, bank_field = ("paid_from", "paid_to") if receive else ("paid_to", "paid_from")
        if not doc.get(party_field):  # set_missing_values, only while it is empty
            doc[party_field] = party_account
        if not doc.get("reference_no") or not doc.get("reference_date"):
            message = "Reference No and Reference Date is mandatory for Bank transaction"
            return _refused(417, "ValidationError", message)
        accounts = self.docs.get("Account", {})
        for side in ("paid_from", "paid_to"):
            known = accounts.get(doc[side], {})
            doc[f"{side}_account_currency"] = known.get("account_currency", "EUR")
        references = _rows(doc, "references")
        for number, row in enumerate(references, start=1):
            invoice = self.named(invoice_type, row.get("reference_name", ""))
            if invoice is None:
                message = f"{invoice_type} {row.get('reference_name')} does not exist"
                return _refused(417, "ValidationError", message)
            if invoice.get(party_type.lower()) != doc["party"]:
                message = (
                    f"{invoice_type} {invoice['name']} is not associated with {party_type} "
                    f"{doc['party']}"
                )
                return _refused(417, "ValidationError", message)
            if row["allocated_amount"] > invoice["outstanding_amount"]:
                message = (
                    f"Row #{number}: Allocated Amount cannot be greater than outstanding amount."
                )
                return _refused(417, "ValidationError", message)
            row.update(
                doctype="Payment Entry Reference",
                reference_doctype=invoice_type,
                allocated_amount=float(row["allocated_amount"]),
                outstanding_amount=invoice["outstanding_amount"],
                total_amount=invoice["grand_total"],
            )
        # The amounts as given, the totals rounded to the currency's precision
        paid = float(doc["paid_amount"])
        allocated = round(sum(r["allocated_amount"] for r in references), 2)
        self.saves += 1
        doc.update(
            references=references,
            party_name=party[f"{party_type.lower()}_name"],
            paid_amount=paid,
            received_amount=float(doc["received_amount"]),
            total_allocated_amount=allocated,
            unallocated_amount=max(round(paid - allocated, 2), 0.0),
            difference_amount=min(round(paid - allocated, 2), 0.0),
            title=doc["party"],
            status="Draft",
            docstatus=0,
            modified=f"2026-10-28 12:00:00.{self.saves:06d}",
        )
        doc.setdefault(bank_field, None)
        self.add("Payment Entry", doc)
        return httpx2.Response(200, json={"data": doc})

    def _expense_notices(self, doc: dict[str, Any]) -> list[str]:
        """The notice ERPNext sends for each stock item row whose expense account it sets
        to Stock Received But Not Billed (set_expense_account), before the refusals of
        validate: those of the due date and the supplier's bill."""
        if doc.get("update_stock"):
            return []
        return [
            f"Row {i}: Expense Head changed to <strong>{STOCK_NOT_BILLED}</strong> as no "
            f"Purchase Receipt is created against Item <strong>{r['item_code']}</strong>.<br>"
            "This is done to handle accounting for cases when Purchase Receipt is created "
            "after Purchase Invoice"
            for i, r in enumerate(_rows(doc, "items"), 1)
            if r["item_code"] in self.stock_items
            and ACCOUNTS.get(str(r.get("expense_account", "")).lower()) != STOCK_NOT_BILLED
        ]

    def _same_bill(self, doc: dict[str, Any]) -> str | None:
        """Another invoice of the supplier with the bill number in the same (calendar) year."""
        for other in self.docs.get("Purchase Invoice", {}).values():
            if (
                other["name"] != doc["name"]
                and other["docstatus"] < 2
                and other.get("supplier") == doc.get("supplier")
                and other.get("bill_no") == doc["bill_no"]
                and other["posting_date"][:4] == doc["posting_date"][:4]
            ):
                return str(other["name"])
        return None

    def _list(self, doctype: str, params: dict[str, str]) -> list[dict[str, Any]]:
        docs = list(self.docs.get(doctype, {}).values())
        filters = json.loads(params.get("filters", "[]"))
        or_filters = json.loads(params.get("or_filters", "[]"))
        docs = [d for d in docs if _matches_all(doctype, d, filters)]
        if or_filters:
            docs = [d for d in docs if any(_matches(d, f) for f in or_filters)]
        order = params.get("order_by", "name asc").split()
        docs.sort(key=lambda d: str(d.get(order[0], "")), reverse=order[-1] == "desc")
        start = int(params.get("limit_start", 0))
        length = int(params.get("limit_page_length", 20))
        fields: list[str] = json.loads(params.get("fields", '["name"]'))
        if doctype in self.select_only:
            permitted = STANDARD_FIELDS | SEARCH_FIELDS.get(doctype, set())
            fields = [f for f in fields if f in permitted]
        tables = {f.partition(".")[0] for f in fields if "." in f}
        if not tables:
            return [{f: d.get(f) for f in fields} for d in docs[start : start + length]]
        # A child field joins its table: one row per child row, the field under its own name
        [table] = tables
        joined: list[dict[str, Any]] = []
        for doc in docs:
            for row in cast("list[dict[str, Any]]", doc.get(table) or [{}]):
                joined.append(
                    {
                        f.rpartition(".")[2]: (row if "." in f else doc).get(f.rpartition(".")[2])
                        for f in fields
                    }
                )
        return joined[start : start + length]

    def _report(self, params: dict[str, str]) -> dict[str, Any]:
        name = params["report_name"]
        if name in self.prepared:
            # No run yet for these filters: the desk asks for one, Enterich doesn't
            return {"prepared_report": True, "doc": None}
        rows = [dict(row) for row in self.reports.get(name, [])]
        if name in self.snapshots:
            return {"result": rows, "snapshot_report": True, "snapshot_at": "2026-10-28 03:00:00"}
        if name not in TOTAL_ROW_REPORTS:
            return {"result": rows, "columns": [], "add_total_row": 0}
        total = ["Total"] + [""] * 5  # Frappe appends the total row as a list
        return {"result": [*rows, total] if rows else rows, "columns": [], "add_total_row": 1}


def _refused(status: int, exc_type: str, message: str) -> httpx2.Response:
    return httpx2.Response(status, json=error(status, exc_type, message))


def _missing(doctype: str, name: str) -> httpx2.Response:
    return _refused(404, "DoesNotExistError", f"{doctype} {name} not found")


def _due_date(doctype: str, doc: dict[str, Any], party: dict[str, Any]) -> str | None:
    """The due date and payment schedule as v16 sets them at every save; the refusal of
    validate_due_date, if any. `payment_terms_template` "" stays empty (update_if_missing)."""
    posting = date.fromisoformat(doc["posting_date"])
    bill = doc.get("bill_date") if doctype == "Purchase Invoice" else None
    start = date.fromisoformat(bill) if bill else posting
    if doc.get("payment_terms_template") is None:
        doc["payment_terms_template"] = party.get("payment_terms")
    template = doc["payment_terms_template"]
    if not doc.get("due_date"):  # get_due_date: the invoice's terms, else the party's
        days = TERMS.get(template or party.get("payment_terms") or "", 0)
        doc["due_date"] = str(max(start + timedelta(days=days), posting))
    schedule = _rows(doc, "payment_schedule")
    if schedule:  # set_due_date
        doc["due_date"] = max(str(row["due_date"]) for row in schedule)
    elif template:  # set_payment_schedule
        due = start + timedelta(days=TERMS[template])
        doc["payment_schedule"] = [{"due_date": str(due), "invoice_portion": 100.0}]
    else:
        doc["payment_schedule"] = [{"due_date": doc["due_date"], "invoice_portion": 100.0}]
    due = date.fromisoformat(doc["due_date"])
    earliest = start if doctype == "Purchase Invoice" else posting
    if due < earliest:
        named = "Supplier Invoice Date" if doctype == "Purchase Invoice" else "Posting Date"
        return f"Due Date cannot be before {named}"
    if template:
        latest = start + timedelta(days=TERMS[template])
        if latest != earliest and due > latest:
            return f"Due Date cannot be after {latest.strftime('%d-%m-%Y')}"
    return None


def _timestamp(value: Any) -> datetime | None:
    """`modified` as `check_if_latest` compares it: parsed, not as text."""
    try:
        return datetime.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None


def _rows(doc: dict[str, Any], table: str) -> list[dict[str, Any]]:
    return cast("list[dict[str, Any]]", doc.get(table) or [])


TAXES_METHOD = "/api/method/erpnext.controllers.accounts_controller.get_taxes_and_charges"
COMMENT_METHOD = "/api/method/frappe.desk.form.utils.add_comment"
LOGGED_USER_METHOD = "/api/method/frappe.auth.get_logged_user"
SALES_RETURN_METHOD = (
    "/api/method/erpnext.accounts.doctype.sales_invoice.sales_invoice.make_sales_return"
)
DEBIT_NOTE_METHOD = (
    "/api/method/erpnext.accounts.doctype.purchase_invoice.purchase_invoice.make_debit_note"
)
# method -> the invoice DocType it maps a return of
RETURN_METHODS = {SALES_RETURN_METHOD: "Sales Invoice", DEBIT_NOTE_METHOD: "Purchase Invoice"}
# invoice DocType -> its rows' link to the invoice row a return row takes back
RETURN_LINKS = {"Sales Invoice": "sales_invoice_item", "Purchase Invoice": "purchase_invoice_item"}


# REQ-001-PRS-F006's doors: methods that post, cancel, delete, discard or run a document's
# methods, or change a submitted purchase invoice
DOOR_METHODS = (
    "submit",
    "cancel",
    "delete",
    "discard",
    "run_method",
    "run_doc_method",
    "runserverobj",
    "delete_items",
    "cancel_all_linked_docs",
    "apply_workflow",
    "block_invoice",
    "unblock_invoice",
    "change_release_date",
)
# The last name of a method route: v1 and v2 by dotted path, v2 by a document's method.
# Matched on the raw path, where a slash in a name stays encoded.
METHOD_ROUTE = re.compile(
    r"/api/(?:v[12]/)?method/(?:[^/]*\.)?([^/.]+)|/api/v2/document/[^/]+/[^/]+/method/([^/]+)"
)


def _door(request: httpx2.Request, body: Any) -> str | None:
    """The side door a request takes, if any: a DELETE, a document that posts or amends,
    a method or parameter that runs one. Names are data, so only method routes and
    parameter keys count, never a name a resource path or a parameter value carries."""
    if request.method == "DELETE":
        return f"DELETE {request.url.path}"
    # Frappe reads parameters from the query and the body alike
    params: dict[str, Any] = {
        **request.url.params,
        **(cast("dict[str, Any]", body) if isinstance(body, dict) else {}),
    }
    nested = params.get("doc")
    if isinstance(nested, str):
        nested = json.loads(nested) if nested.startswith("{") else None
    for doc in (cast("dict[str, Any]", body) if isinstance(body, dict) else {}, nested or {}):
        if doc.get("docstatus", 0) != 0:
            return "a document with docstatus other than 0"
        if "amended_from" in doc:
            return "a document with amended_from"
    if "run_method" in params:
        return "the run_method parameter"
    if route := METHOD_ROUTE.fullmatch(request.url.raw_path.decode().split("?")[0]):
        method = route[1] or route[2]
        if method in DOOR_METHODS:
            return f"the method {method}"
        if method == "savedocs" and params.get("action") != "Save":
            return f"savedocs with the action {params.get('action')}"
    return None


def _unknown_field(doctype: str, params: dict[str, str]) -> str | None:
    """What v16 would refuse in a list call: a field or child table the DocType lacks."""
    known = FIELDS.get(doctype, set()) | STANDARD_FIELDS
    tables = TABLES.get(doctype, {})
    conditions = json.loads(params.get("filters", "[]")) + json.loads(
        params.get("or_filters", "[]")
    )
    for selected in json.loads(params.get("fields", '["name"]')):
        table, _, field = selected.rpartition(".")
        child = tables.get(table)
        if (child is None and table) or field not in (FIELDS.get(child, set()) if child else known):
            return f"Field not permitted in query: {selected}"
    for condition in conditions:
        if len(condition) == 4:
            child, field = condition[0], condition[1]
            if child not in tables.values() or field not in FIELDS.get(child, set()):
                return f"Field not permitted in query: {child}.{field}"
        elif condition[0] not in known:
            return f"Field not permitted in query: {condition[0]}"
    return None


def _matches_all(doctype: str, doc: dict[str, Any], filters: list[list[Any]]) -> bool:
    """Plain conditions on the document; [child DocType, field, op, value] on one row of
    that child table, as v16 joins it once."""
    if not all(_matches(doc, f) for f in filters if len(f) == 3):
        return False
    for table, child in TABLES.get(doctype, {}).items():
        conditions = [f[1:] for f in filters if len(f) == 4 and f[0] == child]
        rows = cast("list[dict[str, Any]]", doc.get(table) or [])
        if conditions and not any(all(_matches(r, c) for c in conditions) for r in rows):
            return False
    return True


def _matches(doc: dict[str, Any], condition: list[Any]) -> bool:
    name, op, value = condition
    actual = doc.get(name)
    match op:
        case "=":
            return _folded(actual) == _folded(value)
        case "!=":
            return _folded(actual) != _folded(value)
        case "in":
            return _folded(actual) in [_folded(v) for v in value]
        case "like":
            return _like(str(value)).fullmatch(str(actual or "")) is not None
        case ">":
            return actual is not None and actual > value
        case ">=":
            return actual is not None and actual >= value
        case "<=":
            return actual is not None and actual <= value
        case "<":
            return actual is not None and actual < value
        case _:
            raise AssertionError(f"filter operator the fake doesn't know: {op}")


def _folded(value: Any) -> Any:
    """Text compared as MariaDB's utf8mb4_unicode_ci compares it, which ERPNext's tables use:
    without regard to letter case, accents or trailing spaces, so 'Muller' = 'Müller' and
    'strasse' = 'straße'."""
    if not isinstance(value, str):
        return value
    marks = unicodedata.normalize("NFKD", value.rstrip(" "))
    return "".join(c for c in marks if not unicodedata.combining(c)).casefold()


def _like(pattern: str) -> re.Pattern[str]:
    """SQL LIKE with backslash escapes, case-insensitive, as MariaDB does it."""
    out: list[str] = []
    chars = iter(pattern)
    for char in chars:
        if char == "\\":
            out.append(re.escape(next(chars, "\\")))
        elif char == "%":
            out.append(".*")
        elif char == "_":
            out.append(".")
        else:
            out.append(re.escape(char))
    return re.compile("".join(out), re.IGNORECASE | re.DOTALL)


def error(
    status: int,
    exc_type: str,
    message: str,
    traceback: str | None = None,
    *,
    bare: bool = False,
    notices: Sequence[str] = (),
) -> dict[str, Any]:
    """An error body as Frappe sends it; a missing document's carries no traceback, and nor
    does one a route raises without it (`bare`). The refusal's message is marked
    `raise_exception`; `notices`: messages ERPNext sent before it, unmarked."""
    raised = {"message": message, "title": "Message", "indicator": "red", "raise_exception": 1}
    sent = [{"message": n, "title": "Message"} for n in notices]
    body: dict[str, Any] = {
        "exc_type": exc_type,
        "_server_messages": json.dumps([json.dumps(m) for m in [*sent, raised]]),
    }
    if exc_type != "DoesNotExistError" and not bare:
        body["exception"] = f"frappe.exceptions.{exc_type}: {message}"
        body["exc"] = json.dumps(
            [traceback or f"Traceback (most recent call last):\n  ... {exc_type}"]
        )
    return body


def item(code: str = "SKU-1", **overrides: Any) -> dict[str, Any]:
    """An Item as frappe.client.get returns it."""
    doc: dict[str, Any] = {
        "doctype": "Item",
        "name": code,
        "item_code": code,
        "item_name": f"Widget {code}",
        "item_group": "Products",
        "stock_uom": "Nos",
        "is_stock_item": 1,
        "disabled": 0,
        "description": f"<p>The widget {code}</p>",
        "modified": "2026-10-20 10:00:00.000000",
        "owner": "Administrator",
        "item_defaults": [
            {
                "doctype": "Item Default",
                "company": "Other AG",
                "income_account": "4000 - Sales - OT",
                "expense_account": "5000 - Cost - OT",
                "selling_cost_center": "Main - OT",
                "buying_cost_center": "Main - OT",
            },
            {
                "doctype": "Item Default",
                "company": COMPANY,
                "income_account": "4000 - Sales - EX",
                "expense_account": "5000 - Cost - EX",
                "selling_cost_center": "Main - EX",
                "buying_cost_center": "Purchasing - EX",
            },
        ],
        "taxes": [
            {
                "doctype": "Item Tax",
                "item_tax_template": "VAT 7% - EX",
                "tax_category": "Reduced",
                "valid_from": "2026-01-01",
            }
        ],
    }
    doc.update(overrides)
    return doc


def customer(name: str = "CUST-0001", **overrides: Any) -> dict[str, Any]:
    """A Customer as frappe.client.get returns it."""
    doc: dict[str, Any] = {
        "doctype": "Customer",
        "name": name,
        "customer_name": f"Customer {name}",
        "customer_type": "Company",
        "customer_group": "Commercial",
        "tax_id": "DE123456789",
        "default_currency": "EUR",
        "disabled": 0,
        "payment_terms": "Net 30",
        "modified": "2026-10-20 10:00:00.000000",
    }
    doc.update(overrides)
    return doc


def address(name: str, link_doctype: str, link_name: str, **overrides: Any) -> dict[str, Any]:
    """An Address linked to one party through a Dynamic Link row."""
    doc: dict[str, Any] = {
        "doctype": "Address",
        "name": name,
        "address_type": "Billing",
        "is_primary_address": 1,
        "address_line1": "Hauptstraße 1",
        "address_line2": None,
        "city": "Berlin",
        "pincode": "10115",
        "country": "Germany",
        "links": [
            {"doctype": "Dynamic Link", "link_doctype": link_doctype, "link_name": link_name}
        ],
    }
    doc.update(overrides)
    return doc


def sales_invoice(name: str = "ACC-SINV-2026-00001", **overrides: Any) -> dict[str, Any]:
    """A Sales Invoice as frappe.client.get returns it."""
    doc: dict[str, Any] = {
        "doctype": "Sales Invoice",
        "name": name,
        "company": COMPANY,
        "customer": "CUST-0001",
        "customer_name": "Customer CUST-0001",
        "posting_date": "2026-10-01",
        "due_date": "2026-10-31",
        "currency": "EUR",
        "conversion_rate": 1.0,
        "net_total": 100.0,
        "grand_total": 119.0,
        "outstanding_amount": 119.0,
        "status": "Unpaid",
        "docstatus": 1,
        "is_return": 0,
        "owner": AGENT,
        "modified": "2026-10-01 09:00:00.000000",
        "taxes_and_charges": "VAT 19% - EX",
        "total_taxes_and_charges": 19.0,
        "return_against": None,
        "remarks": "As agreed",
        "items": [
            {
                "doctype": "Sales Invoice Item",
                "item_code": "SKU-1",
                "item_name": "Widget SKU-1",
                "description": "<p>The widget SKU-1</p>",
                "qty": 2.0,
                "uom": "Nos",
                "rate": 50.0,
                "amount": 100.0,
                "income_account": "4000 - Sales - EX",
                "item_tax_template": None,
                "cost_center": "Main - EX",
            }
        ],
        "taxes": [
            {
                "doctype": "Sales Taxes and Charges",
                "charge_type": "On Net Total",
                "account_head": "1776 - VAT 19% - EX",
                "rate": 19.0,
                "tax_amount": 19.0,
                "description": "VAT 19%",
            }
        ],
    }
    doc.update(overrides)
    return set_item_wise_tax(doc) if "item_wise_tax_details" not in overrides else doc


def item_tax_template(name: str = "VAT 7% - EX", **overrides: Any) -> dict[str, Any]:
    """An Item Tax Template, without its rows: Enterich reads only its company."""
    doc: dict[str, Any] = {
        "doctype": "Item Tax Template",
        "name": name,
        "title": name.rsplit(" - ", 1)[0],
        "company": COMPANY,
        "disabled": 0,
        "modified": "2026-10-20 10:00:00.000000",
    }
    doc.update(overrides)
    return doc


def tax_template(name: str = "VAT 19% - EX", **overrides: Any) -> dict[str, Any]:
    """A Sales Taxes and Charges Template."""
    doc: dict[str, Any] = {
        "doctype": "Sales Taxes and Charges Template",
        "name": name,
        "title": name.rsplit(" - ", 1)[0],
        "company": COMPANY,
        "is_default": 0,
        "tax_category": None,
        "disabled": 0,
        "taxes": [
            {
                "doctype": "Sales Taxes and Charges",
                "charge_type": "On Net Total",
                "account_head": "1776 - VAT 19% - EX",
                "description": "VAT 19%",
                "rate": 19.0,
                "included_in_print_rate": 0,
                "cost_center": "Main - EX",
            }
        ],
    }
    doc.update(overrides)
    return doc


def receivable(voucher_no: str, outstanding: float, **overrides: Any) -> dict[str, Any]:
    """A row of Accounts Receivable as its execute() returns it, with columns Enterich drops."""
    row: dict[str, Any] = {
        "party_type": "Customer",
        "party": "CUST-0001",
        "party_account": "1400 - Debtors - EX",
        "customer_primary_contact": "Jane Doe",
        "cost_center": "Main - EX",
        "voucher_type": "Sales Invoice",
        "voucher_no": voucher_no,
        "posting_date": "2026-09-01",
        "due_date": "2026-10-01",
        "invoiced": outstanding,
        "paid": 0.0,
        "credit_note": 0.0,
        "outstanding": outstanding,
        "currency": "EUR",
        "age": 27,
        "range0": 0.0,
        "range1": outstanding,
        "range2": 0.0,
        "range3": 0.0,
        "range4": 0.0,
        "range5": 0.0,
        "total_due": outstanding,
    }
    row.update(overrides)
    return row


def supplier(name: str = "SUPP-0001", **overrides: Any) -> dict[str, Any]:
    """A Supplier as frappe.client.get returns it."""
    doc: dict[str, Any] = {
        "doctype": "Supplier",
        "name": name,
        "supplier_name": f"Supplier {name}",
        "supplier_type": "Company",
        "supplier_group": "Services",
        "tax_id": "DE987654321",
        "default_currency": "EUR",
        "disabled": 0,
        "payment_terms": "Net 14",
        "tax_withholding_category": None,
        "tax_withholding_group": None,
        "modified": "2026-10-20 10:00:00.000000",
    }
    doc.update(overrides)
    return doc


def purchase_invoice(name: str = "ACC-PINV-2026-00001", **overrides: Any) -> dict[str, Any]:
    """A Purchase Invoice as frappe.client.get returns it."""
    doc: dict[str, Any] = {
        "doctype": "Purchase Invoice",
        "name": name,
        "company": COMPANY,
        "supplier": "SUPP-0001",
        "supplier_name": "Supplier SUPP-0001",
        "bill_no": "R-4711",
        "bill_date": "2026-09-28",
        "posting_date": "2026-10-01",
        "due_date": "2026-10-12",
        "currency": "EUR",
        "conversion_rate": 1.0,
        "net_total": 200.0,
        "grand_total": 238.0,
        "outstanding_amount": 238.0,
        "status": "Unpaid",
        "docstatus": 1,
        "is_return": 0,
        "update_stock": 0,
        "on_hold": 0,
        "owner": AGENT,
        "modified": "2026-10-01 09:00:00.000000",
        "taxes_and_charges": "Input VAT 19% - EX",
        "total_taxes_and_charges": 38.0,
        "return_against": None,
        "remarks": "Office supplies",
        "items": [
            {
                "doctype": "Purchase Invoice Item",
                "item_code": "PAPER",
                "item_name": "Paper A4",
                "description": "<p>Paper A4, 500 sheets</p>",
                "qty": 10.0,
                "uom": "Nos",
                "rate": 20.0,
                "amount": 200.0,
                "expense_account": "5000 - Cost - EX",
                "item_tax_template": None,
                "cost_center": "Main - EX",
                "is_free_item": 0,
            }
        ],
        "taxes": [
            {
                "doctype": "Purchase Taxes and Charges",
                "charge_type": "On Net Total",
                "account_head": "1576 - Input VAT 19% - EX",
                "add_deduct_tax": "Add",
                "category": "Total",
                "rate": 19.0,
                "tax_amount": 38.0,
                "description": "Input VAT 19%",
            }
        ],
    }
    doc.update(overrides)
    return set_item_wise_tax(doc) if "item_wise_tax_details" not in overrides else doc


def purchase_tax_template(name: str = "Input VAT 19% - EX", **overrides: Any) -> dict[str, Any]:
    """A Purchase Taxes and Charges Template."""
    doc: dict[str, Any] = {
        "doctype": "Purchase Taxes and Charges Template",
        "name": name,
        "title": name.rsplit(" - ", 1)[0],
        "company": COMPANY,
        "is_default": 0,
        "tax_category": None,
        "disabled": 0,
        "taxes": [
            {
                "doctype": "Purchase Taxes and Charges",
                "charge_type": "On Net Total",
                "account_head": "1576 - Input VAT 19% - EX",
                "add_deduct_tax": "Add",
                "category": "Total",
                "description": "Input VAT 19%",
                "rate": 19.0,
                "included_in_print_rate": 0,
                "cost_center": "Main - EX",
            }
        ],
    }
    doc.update(overrides)
    return doc


def payable(voucher_no: str, outstanding: float, **overrides: Any) -> dict[str, Any]:
    """A row of Accounts Payable as its execute() returns it, with columns Enterich drops."""
    row: dict[str, Any] = {
        "party_type": "Supplier",
        "party": "SUPP-0001",
        "party_account": "1600 - Creditors - EX",
        "cost_center": "Main - EX",
        "voucher_type": "Purchase Invoice",
        "voucher_no": voucher_no,
        "posting_date": "2026-10-01",
        "due_date": "2026-10-15",
        "bill_no": "R-4711",
        "bill_date": "2026-09-28",
        "invoiced": outstanding,
        "paid": 0.0,
        "credit_note": 0.0,
        "outstanding": outstanding,
        "currency": "EUR",
        "age": 13,
        "range0": 0.0,
        "range1": outstanding,
        "range2": 0.0,
        "range3": 0.0,
        "range4": 0.0,
        "range5": 0.0,
        "total_due": outstanding,
        "supplier_group": "Services",
    }
    row.update(overrides)
    return row


def account(name: str, **overrides: Any) -> dict[str, Any]:
    """An Account of the company, as a list returns it; `name` is "<number> - <name> - EX"."""
    number, _, rest = name.partition(" - ")
    doc: dict[str, Any] = {
        "doctype": "Account",
        "name": name,
        "account_number": number,
        "account_name": rest.rsplit(" - ", 1)[0],
        "root_type": "Asset",
        "account_type": "Bank",
        "parent_account": "1200 - Bank Accounts - EX",
        "is_group": 0,
        "disabled": 0,
        "company": COMPANY,
    }
    doc.update(overrides)
    return doc


def cost_center(name: str, **overrides: Any) -> dict[str, Any]:
    """A Cost Center of the company."""
    doc: dict[str, Any] = {
        "doctype": "Cost Center",
        "name": name,
        "cost_center_number": None,
        "cost_center_name": name.rsplit(" - ", 1)[0],
        "parent_cost_center": "Example GmbH - EX",
        "is_group": 0,
        "disabled": 0,
        "company": COMPANY,
    }
    doc.update(overrides)
    return doc


def journal_entry(name: str = "ACC-JV-2026-00001", **overrides: Any) -> dict[str, Any]:
    """A Journal Entry as frappe.client.get returns it."""
    doc: dict[str, Any] = {
        "doctype": "Journal Entry",
        "name": name,
        "company": COMPANY,
        "voucher_type": "Journal Entry",
        "posting_date": "2026-10-01",
        "total_debit": 500.0,
        "total_credit": 500.0,
        "user_remark": "Rent October",
        "cheque_no": "REF-77",
        "cheque_date": "2026-10-01",
        "docstatus": 1,
        "owner": "bookkeeper@example.com",
        "modified": "2026-10-01 09:00:00.000000",
        "accounts": [
            {
                "doctype": "Journal Entry Account",
                "account": "6310 - Rent - EX",
                "account_currency": "EUR",
                "party_type": None,
                "party": None,
                "debit_in_account_currency": 500.0,
                "credit_in_account_currency": 0.0,
                "debit": 500.0,
                "credit": 0.0,
                "cost_center": "Main - EX",
                "reference_type": None,
                "reference_name": None,
                "user_remark": None,
            },
            {
                "doctype": "Journal Entry Account",
                "account": "1200 - Bank - EX",
                "account_currency": "EUR",
                "party_type": None,
                "party": None,
                "debit_in_account_currency": 0.0,
                "credit_in_account_currency": 500.0,
                "debit": 0.0,
                "credit": 500.0,
                "cost_center": "Main - EX",
                "reference_type": None,
                "reference_name": None,
                "user_remark": "Paid by transfer",
            },
        ],
    }
    doc.update(overrides)
    return doc


def fiscal_year(
    name: str, start: str, end: str, *companies: str, **overrides: Any
) -> dict[str, Any]:
    """A Fiscal Year, assigned to the given companies (none: to every company)."""
    doc: dict[str, Any] = {
        "doctype": "Fiscal Year",
        "name": name,
        "year": name,
        "disabled": 0,
        "year_start_date": start,
        "year_end_date": end,
        "companies": [{"doctype": "Fiscal Year Company", "company": c} for c in companies],
    }
    doc.update(overrides)
    return doc


def ledger_entry(voucher_no: str, debit: float, credit: float, **overrides: Any) -> dict[str, Any]:
    """An entry row of General Ledger as its execute() returns it, with columns Enterich drops."""
    row: dict[str, Any] = {
        "gl_entry": f"GLE-{voucher_no}",
        "posting_date": "2026-10-01",
        "account": "1200 - Bank - EX",
        "party_type": None,
        "party": None,
        "voucher_type": "Journal Entry",
        "voucher_subtype": "Journal Entry",
        "voucher_no": voucher_no,
        "cost_center": "Main - EX",
        "project": None,
        "against_voucher_type": None,
        "against_voucher": None,
        "account_currency": "EUR",
        "against": "6310 - Rent - EX",
        "is_opening": "No",
        "creation": "2026-10-01 09:00:00",
        "debit": debit,
        "credit": credit,
        "debit_in_account_currency": debit,
        "credit_in_account_currency": credit,
        "remarks": "Rent October",
        "bill_no": "",
        "presentation_currency": "EUR",
    }
    row.update(overrides)
    return row


def ledger(
    entries: list[dict[str, Any]],
    opening: tuple[float, float] = (0.0, 0.0),
    labels: tuple[str, str, str] = ("Opening", "Total", "Closing (Opening + Total)"),
    currency: str | None = None,
) -> list[dict[str, Any]]:
    """General Ledger's rows without categorize_by: opening, the entries with a running
    balance, total and closing, the summary rows labelled in the request's language. With
    `currency`, the account's or party's currency ERPNext switched the amounts to; without,
    every row names the company's."""
    presentation = currency or "EUR"

    def summary(label: str, debit: float, credit: float) -> dict[str, Any]:
        return {
            "account": f"'{label}'",
            "debit": debit,
            "credit": credit,
            "debit_in_account_currency": debit,
            "credit_in_account_currency": credit,
            "balance": debit - credit,
            "account_currency": presentation,
            "presentation_currency": presentation,
        }

    balance = opening[0] - opening[1]
    rows = [summary(labels[0], *opening)]
    for entry in entries:
        balance += entry["debit"] - entry["credit"]
        # get_result_as_list sets both currencies on every row
        currencies = {"account_currency": presentation, "presentation_currency": presentation}
        rows.append({**entry, "balance": balance, **currencies})
    debit = sum(e["debit"] for e in entries)
    credit = sum(e["credit"] for e in entries)
    rows.append(summary(labels[1], debit, credit))
    rows.append(summary(labels[2], opening[0] + debit, opening[1] + credit))
    return rows


def balance_row(
    account_name: str, parent: str | None, group: bool, **values: float
) -> dict[str, Any]:
    """An account row of Trial Balance as its execute() returns it."""
    number, _, rest = account_name.partition(" - ")
    row: dict[str, Any] = {
        "account": account_name,
        "parent_account": parent,
        "indent": 0 if parent is None else 1,
        "from_date": "2026-01-01",
        "to_date": "2026-10-31",
        "currency": "EUR",
        "is_group_account": int(group),
        "acc_name": rest.rsplit(" - ", 1)[0],
        "acc_number": number,
        "account_name": f"{number} - {rest.rsplit(' - ', 1)[0]}",
        "has_value": True,
    }
    for name in ("opening_debit", "opening_credit", "debit", "credit"):
        row[name] = values.get(name, 0.0)
    row["closing_debit"] = row["opening_debit"] + row["debit"]
    row["closing_credit"] = row["opening_credit"] + row["credit"]
    row.update({k: v for k, v in values.items() if k.startswith("closing")})
    return row


def balance_total(rows: list[dict[str, Any]], label: str = "Total") -> dict[str, Any]:
    """Trial Balance's total row: the sum of the root accounts' rows."""
    fields = (
        "opening_debit",
        "opening_credit",
        "debit",
        "credit",
        "closing_debit",
        "closing_credit",
    )
    roots = [r for r in rows if not r.get("parent_account")]
    return {
        "account": f"'{label}'",
        "account_name": f"'{label}'",
        "warn_if_negative": True,
        **{f: sum(r[f] for r in roots) for f in fields},
        "parent_account": None,
        "indent": 0,
        "has_value": True,
        "currency": "EUR",
    }


def bank_account(name: str = "Main - Example Bank", **overrides: Any) -> dict[str, Any]:
    """A company Bank Account; its name is the account name and the bank."""
    account_name, _, bank = name.partition(" - ")
    doc: dict[str, Any] = {
        "doctype": "Bank Account",
        "name": name,
        "account_name": account_name,
        "bank": bank,
        "account": "1200 - Bank - EX",
        "iban": "DE02120300000000202051",
        "bank_account_no": None,
        "is_default": 1,
        "is_company_account": 1,
        "company": COMPANY,
        "party_type": None,
        "party": None,
        "disabled": 0,
    }
    doc.update(overrides)
    return doc


def bank_transaction(name: str = "ACC-BTN-2026-00001", **overrides: Any) -> dict[str, Any]:
    """A submitted, unreconciled Bank Transaction as frappe.client.get returns it."""
    doc: dict[str, Any] = {
        "doctype": "Bank Transaction",
        "name": name,
        "date": "2026-10-20",
        "status": "Unreconciled",
        "bank_account": "Main - Example Bank",
        "company": COMPANY,
        "currency": "EUR",
        "deposit": 119.0,
        "withdrawal": 0.0,
        "included_fee": 0.0,
        "allocated_amount": 19.0,
        "unallocated_amount": 100.0,
        "party_type": "Customer",
        "party": "CUST-0001",
        "description": "Invoice ACC-SINV-2026-00001, thank you",
        "reference_number": "NOTPROVIDED",
        "transaction_type": "SEPA credit transfer",
        "bank_party_name": "Customer CUST-0001",
        "bank_party_iban": "DE89370400440532013000",
        "bank_party_account_number": None,
        "docstatus": 1,
        "owner": "bookkeeper@example.com",
        "modified": "2026-10-20 09:00:00.000000",
        "payment_entries": [
            {
                "doctype": "Bank Transaction Payments",
                "payment_document": "Payment Entry",
                "payment_entry": "ACC-PAY-2026-00001",
                "allocated_amount": 19.0,
                "clearance_date": None,  # v16 sets the voucher's, never this one
                "reconciliation_type": "Matched",
            }
        ],
    }
    doc.update(overrides)
    return doc


def payment_entry(name: str = "ACC-PAY-2026-00001", **overrides: Any) -> dict[str, Any]:
    """A submitted Payment Entry receiving a customer's payment."""
    doc: dict[str, Any] = {
        "doctype": "Payment Entry",
        "name": name,
        "payment_type": "Receive",
        "posting_date": "2026-10-20",
        "company": COMPANY,
        "mode_of_payment": "Wire Transfer",
        "party_type": "Customer",
        "party": "CUST-0001",
        "party_name": "Customer CUST-0001",
        "paid_from": "1400 - Debtors - EX",
        "paid_from_account_currency": "EUR",
        "paid_to": "1200 - Bank - EX",
        "paid_to_account_currency": "EUR",
        "paid_amount": 19.0,
        "received_amount": 19.0,
        "unallocated_amount": 0.0,
        "reference_no": "TX-4711",
        "reference_date": "2026-10-20",
        "clearance_date": None,
        "bank_account": "Main - Example Bank",
        "remarks": "Amount EUR 19 received from CUST-0001",
        "status": "Submitted",
        "docstatus": 1,
        "owner": "bookkeeper@example.com",
        "modified": "2026-10-20 09:30:00.000000",
        "references": [
            {
                "doctype": "Payment Entry Reference",
                "reference_doctype": "Sales Invoice",
                "reference_name": "ACC-SINV-2026-00001",
                "allocated_amount": 19.0,
                "outstanding_amount": 19.0,
            }
        ],
    }
    doc.update(overrides)
    return doc


# An item tax template's mark on an account the item isn't taxed on (NOT_APPLICABLE_TAX)
NOT_APPLICABLE = "N/A"


def _item_rate(
    item_taxes: dict[str, dict[str, float | str]], row: dict[str, Any], tax: dict[str, Any]
) -> float | str:
    """_get_tax_rate: the item tax template's rate for the row's account, if it lists it,
    else the row's."""
    return item_taxes.get(row["item_code"], {}).get(tax["account_head"], tax.get("rate") or 0.0)


def set_item_wise_tax(
    doc: dict[str, Any], item_taxes: dict[str, dict[str, float | str]] | None = None
) -> dict[str, Any]:
    """v16's item_wise_tax_details: per item row and tax row the rate the item was taxed
    at, its tax and its amount, negated for a Deduct row; none for an account the item's
    template marks not applicable (set_item_wise_tax). A charge of type Actual is spread
    over the item rows by their amounts. The amounts are in the company's currency, the
    invoice's times its conversion_rate. Rows without a name get one, as on insert."""
    items, taxes = _rows(doc, "items"), _rows(doc, "taxes")
    for number, row in enumerate(items, start=1):
        row["name"] = row.get("name") or f"{doc['name']}-{number}"
    for number, tax in enumerate(taxes, start=1):
        tax["name"] = tax.get("name") or f"{doc['name']}-t{number}"
    amounts = [r.get("amount", r.get("qty", 0.0) * r.get("rate", 0.0)) for r in items]
    net_total = sum(amounts)
    conversion = doc.get("conversion_rate") or 1.0
    details: list[dict[str, Any]] = []
    for tax in taxes:
        sign = -1 if tax.get("add_deduct_tax") == "Deduct" else 1
        for row, net in zip(items, amounts, strict=True):
            if tax.get("charge_type") == "Actual":
                rate: float | str = tax.get("rate") or 0.0
                amount = net * tax.get("tax_amount", 0.0) / net_total if net_total else 0.0
            else:
                rate = _item_rate(item_taxes or {}, row, tax)
                if rate == NOT_APPLICABLE:
                    continue
                amount = net * float(rate) / 100
            details.append(
                {
                    "doctype": "Item Wise Tax Detail",
                    "item_row": row["name"],
                    "tax_row": tax["name"],
                    "rate": float(rate),
                    "amount": float(round(sign * amount * conversion, 2)),
                    "taxable_amount": float(round(sign * net * conversion, 2)),
                }
            )
    doc["item_wise_tax_details"] = details
    return doc


def _tax_total(taxes: list[dict[str, Any]]) -> float:
    """The rows' tax as ERPNext totals it: a purchase row with add_deduct_tax Deduct keeps
    a positive tax_amount and is subtracted, one with category Valuation counts nothing."""
    taxes = [t for t in taxes if t.get("category") != "Valuation"]
    signed = (
        -t["tax_amount"] if t.get("add_deduct_tax") == "Deduct" else t["tax_amount"] for t in taxes
    )
    return float(round(sum(signed), 2))
