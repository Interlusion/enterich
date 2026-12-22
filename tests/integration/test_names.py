"""REQ-001-PRS-F027: every comparison of a given name with stored ones takes the names ERPNext
takes as one, and what Enterich looked up goes out as stored."""

from collections.abc import Callable
from typing import Any

import pytest

from tests.fakes import erpnext as fake
from tests.fakes.erpnext import (
    FakeErpnext,
    account,
    bank_account,
    customer,
    ledger,
    purchase_invoice,
    sales_invoice,
    supplier,
)
from tests.integration.mcp import Session

INVOICE = "ACC-SINV-2026-00001"
BILL = "ACC-PINV-2026-00001"
BANK = "1200 - Bank - EX"
PERIOD = {"from_date": "2026-10-01", "to_date": "2026-10-31"}

Check = Callable[[Session, FakeErpnext, str, str], None]


@pytest.fixture
def erp(erpnext: FakeErpnext) -> FakeErpnext:
    erpnext.add("Customer", customer("CUST-0001"))
    erpnext.add("Supplier", supplier("SUPP-0001"))
    erpnext.add("Account", account(BANK))
    erpnext.add("Bank Account", bank_account("Main - Example Bank"))
    erpnext.add("Sales Invoice", sales_invoice(INVOICE))
    erpnext.add("Purchase Invoice", purchase_invoice(BILL))
    return erpnext


def items_of_a_sales_invoice(mcp: Session, erp: FakeErpnext, stored: str, given: str) -> None:
    def create(code: str) -> Any:
        rows = [{"item_code": code, "qty": 1, "rate": 10}]
        return mcp.call("create_draft_sales_invoice", {"customer": "CUST-0001", "items": rows})

    first = create(stored).data["name"]
    again = create(given)
    assert again.error
    assert first in again.text


def items_of_a_purchase_invoice(mcp: Session, erp: FakeErpnext, stored: str, given: str) -> None:
    def create(code: str) -> Any:
        rows = [{"item_code": code, "qty": 1, "rate": 10}]
        return mcp.call("create_draft_purchase_invoice", {"supplier": "SUPP-0001", "items": rows})

    first = create(stored).data["name"]
    again = create(given)
    assert again.error
    assert first in again.text


def accounts_of_a_journal_entry(mcp: Session, erp: FakeErpnext, stored: str, given: str) -> None:
    erp.add("Account", account(stored))

    def create(name: str) -> Any:
        rows = [{"account": name, "debit": 800}, {"account": BANK, "credit": 800}]
        return mcp.call("create_draft_journal_entry", {"accounts": rows})

    first = create(stored).data["name"]
    again = create(given)
    assert again.error
    assert first in again.text


def _returned(mcp: Session, erp: FakeErpnext, stored: str, given: str, side: str) -> None:
    doctype, name = ("Sales Invoice", INVOICE) if side == "sales" else ("Purchase Invoice", BILL)
    [row, *_] = erp.docs[doctype][name]["items"]
    erp.docs[doctype][name]["items"] = [{**row, "item_code": stored}]
    result = mcp.call(
        f"create_draft_{side}_return",
        {"return_against": name, "items": [{"item_code": given, "qty": 1}]},
    )
    assert not result.error, result.text
    [post] = erp.writes(f"/api/resource/{doctype}")
    assert [r["item_code"] for r in post.body["items"]] == [stored]


def items_of_a_sales_return(mcp: Session, erp: FakeErpnext, stored: str, given: str) -> None:
    _returned(mcp, erp, stored, given, "sales")


def items_of_a_purchase_return(mcp: Session, erp: FakeErpnext, stored: str, given: str) -> None:
    _returned(mcp, erp, stored, given, "purchase")


def an_expense_account(mcp: Session, erp: FakeErpnext, stored: str, given: str) -> None:
    row = {"item_code": "PAPER", "qty": 1, "rate": 10, "expense_account": given}
    draft = mcp.call(
        "create_draft_purchase_invoice", {"supplier": "SUPP-0001", "items": [row]}
    ).data
    assert [r["expense_account"] for r in draft["items"]] == [stored]
    assert draft["warnings"] == []


def _paid(mcp: Session, erp: FakeErpnext, party: str, invoice: str) -> list[dict[str, Any]]:
    result = mcp.call(
        "create_draft_payment_entry",
        {
            "party_type": "Customer",
            "party": party,
            "bank_account": "Main - Example Bank",
            "paid_amount": 10,
            "reference_no": "TX-5000",
            "references": [{"reference_name": invoice, "allocated_amount": 10}],
        },
    )
    assert not result.error, result.text
    [post] = erp.writes("/api/resource/Payment Entry")
    return post.body["references"]


def the_party_of_a_payment(mcp: Session, erp: FakeErpnext, stored: str, given: str) -> None:
    erp.add("Customer", customer(stored))
    erp.docs["Sales Invoice"][INVOICE]["customer"] = stored
    assert [r["reference_name"] for r in _paid(mcp, erp, given, INVOICE)] == [INVOICE]


def the_invoice_of_a_payment(mcp: Session, erp: FakeErpnext, stored: str, given: str) -> None:
    erp.add("Sales Invoice", sales_invoice(stored))
    assert [r["reference_name"] for r in _paid(mcp, erp, "CUST-0001", given)] == [stored]


def _ledger_filters(mcp: Session, erp: FakeErpnext, **given: str) -> dict[str, Any]:
    erp.reports["General Ledger"] = ledger([])
    result = mcp.call("report_general_ledger", {**PERIOD, **given})
    assert not result.error, result.text
    [run] = [r for r in erp.received if r.params.get("report_name") == "General Ledger"]
    return run.param("filters")


def the_account_of_a_ledger(mcp: Session, erp: FakeErpnext, stored: str, given: str) -> None:
    erp.add("Account", account(stored))
    assert _ledger_filters(mcp, erp, account=given)["account"] == [stored]


def the_party_of_a_ledger(mcp: Session, erp: FakeErpnext, stored: str, given: str) -> None:
    erp.add("Customer", customer(stored))
    assert _ledger_filters(mcp, erp, party_type="Customer", party=given)["party"] == [stored]


CHECKS: list[Check] = [
    items_of_a_sales_invoice,
    items_of_a_purchase_invoice,
    accounts_of_a_journal_entry,
    items_of_a_sales_return,
    items_of_a_purchase_return,
    an_expense_account,
    the_party_of_a_payment,
    the_invoice_of_a_payment,
    the_account_of_a_ledger,
    the_party_of_a_ledger,
]


# REQ-001-D233, REQ-001-D234, REQ-001-D235, REQ-001-D236
@pytest.mark.parametrize("check", CHECKS)
@pytest.mark.parametrize(
    ("stored", "given"),
    [
        ("Müller - EX", "MÜLLER - ex"),
        ("Müller - EX", "Muller - EX"),
        ("Muller - EX", "Müller - EX"),
    ],
    ids=["another case", "accents left out", "accents added"],
)
def test_a_name_given_otherwise_matches_the_stored_one(
    mcp: Session,
    erp: FakeErpnext,
    monkeypatch: pytest.MonkeyPatch,
    check: Check,
    stored: str,
    given: str,
) -> None:
    # ERPNext saves an expense account as it is stored, however it was given
    monkeypatch.setitem(fake.ACCOUNTS, given.lower(), stored)
    check(mcp, erp, stored, given)
