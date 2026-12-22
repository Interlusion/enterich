"""REQ-001's rules that hold for every operation, each checked over all the operations they
hold for: the ERPNext call of a get (REQ-001-PRS-F001), the fields of a list's and a report's
result and what a create's description says (REQ-001-PRS-F014), an update's `modified`
(REQ-001-PRS-F004), and the titles and annotations (REQ-001-PRS-NF002)."""

import re
from typing import Any

import pytest

from enterich import tools
from tests.fakes.erpnext import (
    FakeErpnext,
    balance_row,
    balance_total,
    bank_transaction,
    fiscal_year,
    journal_entry,
    ledger,
    payment_entry,
    purchase_invoice,
    sales_invoice,
)
from tests.integration.mcp import Session

PERIOD = {"from_date": "2026-10-01", "to_date": "2026-10-31"}
PAGED = [op.name for op in tools.operations() if op.name.startswith(("list_", "report_"))]
SEARCHED = [op.name for op in tools.operations() if "search" in op.inputs.model_fields]
UPDATES = [op.name for op in tools.operations() if op.kind == "update"]
# The change each update is given, one of its own inputs
CHANGES = {
    "update_draft_journal_entry": "user_remark",
    "update_draft_payment_entry": "reference_no",
}


# REQ-001-D001
@pytest.mark.parametrize(
    ("tool", "doc"),
    [
        ("get_sales_invoice", sales_invoice()),
        ("get_purchase_invoice", purchase_invoice()),
        ("get_journal_entry", journal_entry()),
        ("get_bank_transaction", bank_transaction()),
        ("get_payment_entry", payment_entry()),
    ],
)
def test_a_get_of_a_document_asks_erpnext_for_it_alone(
    mcp: Session, erp: FakeErpnext, tool: str, doc: dict[str, Any]
) -> None:
    erp.add(doc["doctype"], doc)
    assert not mcp.call(tool, {"name": doc["name"]}).error
    [call] = erp.received
    assert (call.method, call.path) == ("GET", "/api/method/frappe.client.get")
    assert call.params == {"doctype": doc["doctype"], "name": doc["name"]}


# REQ-001-D260
@pytest.mark.parametrize(
    ("tool", "report"),
    [
        ("report_accounts_receivable", "Accounts Receivable"),
        ("report_accounts_payable", "Accounts Payable"),
        ("report_general_ledger", "General Ledger"),
        ("report_trial_balance", "Trial Balance"),
    ],
)
def test_a_report_erpnext_would_prepare_is_refused_without_waiting(
    mcp: Session, erp: FakeErpnext, tool: str, report: str
) -> None:
    erp.add("Fiscal Year", fiscal_year("2026", "2026-01-01", "2026-12-31"))
    erp.prepared.add(report)
    aged = report.startswith("Accounts")
    result = mcp.call(tool, {} if aged else PERIOD)
    assert result.error
    assert "prepared report" in result.text
    [_] = [r for r in erp.received if r.path == "/api/method/frappe.desk.query_report.run"]


# REQ-001-D087
@pytest.mark.parametrize("tool", SEARCHED)
def test_a_search_takes_its_wildcards_literally(mcp: Session, erp: FakeErpnext, tool: str) -> None:
    assert not mcp.call(tool, {"search": "50%"}).error
    [call] = erp.received
    patterns = [pattern for _, _, pattern in call.param("or_filters")]
    assert patterns
    assert set(patterns) == {"%50\\%%"}


# REQ-001-D089
@pytest.mark.parametrize("tool", PAGED)
def test_every_list_and_report_carries_the_fields_of_one(
    mcp: Session, erp: FakeErpnext, tool: str
) -> None:
    rows = [balance_row("1000 - Assets - EX", None, True, debit=1.0)]
    erp.reports["Trial Balance"] = [*rows, {}, balance_total(rows)]
    erp.reports["General Ledger"] = ledger([])
    erp.add("Fiscal Year", fiscal_year("2026", "2026-01-01", "2026-12-31"))
    needs_period = tool in ("report_general_ledger", "report_trial_balance")
    result = mcp.call(tool, PERIOD if needs_period else {}).data
    assert {"count", "offset", "has_more", "records", "truncated"} <= set(result)
    assert (result["count"], result["offset"], result["has_more"], result["truncated"]) == (
        len(result["records"]),
        0,
        False,
        [],
    )


# REQ-001-D022
@pytest.mark.parametrize("tool", UPDATES)
def test_an_update_without_modified_is_refused(mcp: Session, erp: FakeErpnext, tool: str) -> None:
    change = {CHANGES.get(tool, "remarks"): "Changed"}
    result = mcp.call(tool, {"name": "ACC-2026-00001", **change})
    assert result.error
    assert result.text == "Invalid input. modified: Field required"
    assert erp.received == []


# REQ-001-D240, REQ-001-D241, REQ-001-D242, REQ-001-D243
def test_every_operation_has_a_title_and_the_annotations_of_its_kind(mcp: Session) -> None:
    writes = {"create": (False, False), "update": (True, True)}  # destructive, idempotent
    kinds = {op.name: op.kind for op in tools.operations()}
    listed = {t["name"]: t for t in mcp.tools()}
    assert set(listed) == set(kinds)
    for name, tool in listed.items():
        assert tool["title"].strip(), name
        hints = {k: v for k, v in tool["annotations"].items() if k != "title"}
        if kinds[name] == "read":
            assert hints == {"readOnlyHint": True, "openWorldHint": False}, name
        else:
            destructive, idempotent = writes[kinds[name]]
            assert hints == {
                "readOnlyHint": False,
                "destructiveHint": destructive,
                "idempotentHint": idempotent,
                "openWorldHint": False,
            }, name


# REQ-001-D096
def test_every_create_says_to_list_the_drafts_after_an_error(mcp: Session) -> None:
    creates = [t for t in mcp.tools() if t["name"].startswith("create_")]
    assert len(creates) == len([op for op in tools.operations() if op.kind == "create"])
    for tool in creates:
        assert re.search(
            r"After an error or a timeout, list the drafts \(`list_\w+` with `state` draft\)",
            tool["description"],
        ), tool["name"]
