"""Purchase invoice drafts (REQ-005-PRS-F005, REQ-005-PRS-F006,
REQ-005-PRS-F007). REQ-001's draft rules are tested through the sales drafts; these tests
show the buying side's bodies, its duplicate match by supplier invoice number, its
warnings, and that the limit of drafts per hour counts purchase invoices on their own
(REQ-001-PRS-F019, REQ-001-PRS-F020)."""

from datetime import date, timedelta
from typing import Any

import pytest

from tests.fakes.erpnext import (
    AGENT,
    COMPANY,
    STOCK_NOT_BILLED,
    TAXES_METHOD,
    FakeErpnext,
    purchase_invoice,
    purchase_tax_template,
    sales_invoice,
    supplier,
    tax_template,
)
from tests.fakes.settings import DRAFTS_PER_HOUR
from tests.integration.clock import TODAY
from tests.integration.duplicates import (
    FAILED_RESULT,
    Duplicate,
    bounded,
    capped,
    failing_after_the_write,
)
from tests.integration.mcp import Result, Session

PATH = "/api/resource/Purchase Invoice"
DRAFT = "ACC-PINV-2026-00010"
MODIFIED = "2026-10-28 11:00:00.000000"
BY_BILL = Duplicate("purchase invoice", "supplier and bill_no")
BY_ITEMS = Duplicate("draft", "supplier, posting date and items")
VAT_ROWS = [
    {
        "charge_type": "On Net Total",
        "account_head": "1576 - Input VAT 19% - EX",
        "add_deduct_tax": "Add",
        "category": "Total",
        "description": "Input VAT 19%",
        "rate": 19.0,
        "included_in_print_rate": 0,
        "cost_center": "Main - EX",
    }
]
ONE_ITEM = [{"item_code": "PAPER", "qty": 10, "rate": 20}]
DRAFT_ITEMS = [{"item_code": "PAPER", "qty": 5, "rate": 20}]  # the fixture draft's rows
COST = "5000 - Cost - EX"


@pytest.fixture
def erp(erpnext: FakeErpnext) -> FakeErpnext:
    erpnext.today = TODAY
    erpnext.add("Supplier", supplier("SUPP-0001"))
    erpnext.add("Supplier", supplier("SUPP-0002"))
    erpnext.add("Purchase Taxes and Charges Template", purchase_tax_template())
    erpnext.add("Sales Taxes and Charges Template", tax_template("VAT 19% - EX"))
    erpnext.add("Purchase Invoice", purchase_invoice("ACC-PINV-2026-00001", bill_no="R-4711"))
    erpnext.add(
        "Purchase Invoice",
        purchase_invoice("ACC-PINV-2026-00002", bill_no="R-4712", docstatus=2, status="Cancelled"),
    )
    erpnext.add(
        "Purchase Invoice",
        purchase_invoice(
            DRAFT,
            bill_no="R-4800",
            bill_date="2026-10-27",
            due_date="2026-11-10",
            docstatus=0,
            status="Draft",
            set_posting_time=0,
            posting_date=TODAY,
            modified=MODIFIED,
            items=[{**purchase_invoice()["items"][0], "qty": 5.0, "amount": 100.0}],
        ),
    )
    return erpnext


def create(mcp: Session, **arguments: Any) -> Result:
    return mcp.call(
        "create_draft_purchase_invoice", {"supplier": "SUPP-0001", "items": ONE_ITEM, **arguments}
    )


def update(mcp: Session, name: str = DRAFT, modified: str = MODIFIED, **arguments: Any) -> Result:
    return mcp.call(
        "update_draft_purchase_invoice", {"name": name, "modified": modified, **arguments}
    )


# create_draft_purchase_invoice


# REQ-001-D004, REQ-001-D044
# REQ-005-D021, REQ-005-D024
def test_a_create_sends_exactly_the_catalogued_body(mcp: Session, erp: FakeErpnext) -> None:
    row = {
        "item_code": "PAPER",
        "qty": 10,
        "rate": 20,
        "uom": "Box",
        "expense_account": "4930 - Office - EX",
        "cost_center": "Main - EX",
    }
    result = create(
        mcp,
        bill_no="R-5000",
        bill_date="2026-10-25",
        posting_date="2026-11-02",
        due_date="2026-11-16",
        items=[row],
        taxes_and_charges="Input VAT 19% - EX",
        remarks="Office supplies",
    )
    assert not result.error, result.text
    [post] = erp.writes(PATH)
    assert (post.method, post.path) == ("POST", PATH)
    assert post.body == {
        "supplier": "SUPP-0001",
        "bill_no": "R-5000",
        "bill_date": "2026-10-25",
        "posting_date": "2026-11-02",
        "set_posting_time": 1,
        "due_date": "2026-11-16",
        "payment_terms_template": "",
        "items": [row],
        "taxes_and_charges": "Input VAT 19% - EX",
        "taxes": VAT_ROWS,
        "remarks": "Office supplies",
        "update_stock": 0,
        "company": COMPANY,
        "docstatus": 0,
    }


# REQ-005-D022, REQ-005-D025
def test_a_create_without_optional_inputs_still_never_updates_stock(
    mcp: Session, erp: FakeErpnext
) -> None:
    result = create(mcp)
    assert not result.error, result.text
    [post] = erp.writes(PATH)
    assert post.body == {
        "supplier": "SUPP-0001",
        "items": ONE_ITEM,
        "update_stock": 0,
        "company": COMPANY,
        "docstatus": 0,
    }


# REQ-001-D009
def test_the_template_rows_come_from_the_purchase_template(mcp: Session, erp: FakeErpnext) -> None:
    create(mcp, taxes_and_charges="Input VAT 19% - EX")
    [taxes] = [r for r in erp.received if r.path == TAXES_METHOD]
    assert taxes.params == {
        "master_doctype": "Purchase Taxes and Charges Template",
        "master_name": "Input VAT 19% - EX",
    }
    [post] = erp.writes(PATH)
    assert post.body["taxes"] == VAT_ROWS


# REQ-001-D081, REQ-001-D178
def test_a_reverse_charge_draft_shows_its_deduct_row_and_doesnt_warn(
    mcp: Session, erp: FakeErpnext
) -> None:
    add, deduct = (
        {**VAT_ROWS[0], "account_head": account, "add_deduct_tax": way}
        for account, way in (("1577 - Input VAT EU - EX", "Add"), ("1777 - VAT EU - EX", "Deduct"))
    )
    erp.add(
        "Purchase Taxes and Charges Template",
        purchase_tax_template("Reverse charge - EX", taxes=[add, deduct]),
    )
    result = create(mcp, taxes_and_charges="Reverse charge - EX").data
    assert [(t["account_head"], t["tax_amount"], t["add_deduct_tax"]) for t in result["taxes"]] == [
        ("1577 - Input VAT EU - EX", 38, "Add"),
        ("1777 - VAT EU - EX", 38, "Deduct"),
    ]
    assert (result["total_taxes_and_charges"], result["warnings"]) == (0, [])
    # ERPNext stores the Deduct row's tax per item negated; the summary is positive as the row
    assert [
        (e["account_head"], e["taxable_amount"], e["tax_amount"]) for e in result["tax_summary"]
    ] == [
        ("1577 - Input VAT EU - EX", 200, 38),
        ("1777 - VAT EU - EX", 200, 38),
    ]


def test_a_valuation_row_shows_its_category_and_stays_out_of_the_total(
    mcp: Session, erp: FakeErpnext
) -> None:
    erp.stock_items.add("PAPER")
    freight = {**VAT_ROWS[0], "account_head": "5800 - Freight - EX", "category": "Valuation"}
    erp.add(
        "Purchase Taxes and Charges Template",
        purchase_tax_template("Freight - EX", taxes=[VAT_ROWS[0], freight]),
    )
    result = create(mcp, taxes_and_charges="Freight - EX").data
    assert [(t["account_head"], t["tax_amount"], t["category"]) for t in result["taxes"]] == [
        ("1576 - Input VAT 19% - EX", 38, "Total"),
        ("5800 - Freight - EX", 38, "Valuation"),
    ]
    assert result["total_taxes_and_charges"] == 38


ITEM_TAX: dict[str, float | str] = {"1576 - Input VAT 19% - EX": 19.0}
ITEM_TAX_WARNING = (
    "The draft has 1 tax row, with 38.00 of tax, that ERPNext added from the items' item "
    "tax templates when it was saved without tax rows; check them in `taxes`, or give "
    "`taxes_and_charges` to replace them."
)


# REQ-001-D158, REQ-001-D159
def test_a_purchase_draft_warns_of_item_tax_rows(mcp: Session, erp: FakeErpnext) -> None:
    erp.item_taxes["PAPER"] = ITEM_TAX
    assert create(mcp).data["warnings"] == [ITEM_TAX_WARNING]


# REQ-001-D163
def test_a_purchase_template_takes_the_place_of_item_tax_rows(
    mcp: Session, erp: FakeErpnext
) -> None:
    erp.item_taxes["PAPER"] = ITEM_TAX
    result = create(mcp, taxes_and_charges="Input VAT 19% - EX").data
    assert [t["account_head"] for t in result["taxes"]] == ["1576 - Input VAT 19% - EX"]
    assert result["warnings"] == []


# REQ-001-D166
def test_a_tax_rules_purchase_template_without_its_rows_warns(
    mcp: Session, erp: FakeErpnext
) -> None:
    erp.tax_rules["SUPP-0001"] = "Input VAT 19% - EX"
    assert create(mcp).data["warnings"] == [
        "ERPNext set the tax template Input VAT 19% - EX on the draft without its tax rows, as "
        "it does for a matching Tax Rule; give `taxes_and_charges` Input VAT 19% - EX to add "
        "them, or another template."
    ]


# REQ-001-D048, REQ-001-D049, REQ-001-D050, REQ-001-D051
@pytest.mark.parametrize("write", ["create", "update"])
def test_a_template_of_another_company_answers_as_unknown(
    mcp: Session, erp: FakeErpnext, write: str
) -> None:
    other = purchase_tax_template("Input VAT 19% - OT", company="Other AG")
    erp.add("Purchase Taxes and Charges Template", other)
    call = create if write == "create" else update
    result = call(mcp, taxes_and_charges="Input VAT 19% - OT")
    unknown = call(mcp, taxes_and_charges="Input VAT 19% - XX")
    assert result.error
    assert result.text.startswith("taxes_and_charges:")
    assert result.text.replace("- OT", "") == unknown.text.replace("- XX", "")
    assert erp.writes() == []


# REQ-001-D013, REQ-001-D047
def test_another_companys_draft_answers_as_unknown(mcp: Session, erp: FakeErpnext) -> None:
    erp.docs["Purchase Invoice"][DRAFT]["company"] = "Other AG"
    result = update(mcp, remarks="Changed")
    unknown = update(mcp, "ACC-PINV-2026-09999", remarks="Changed")
    assert result.error
    assert result.text.startswith("name: ")
    assert result.text.replace("00010", "") == unknown.text.replace("09999", "")
    assert erp.writes() == []


def test_a_sales_template_answers_as_unknown(mcp: Session, erp: FakeErpnext) -> None:
    result = create(mcp, taxes_and_charges="VAT 19% - EX")
    assert result.error
    assert result.text.startswith("taxes_and_charges:")
    assert erp.writes() == []


# REQ-001-D010, REQ-001-D131
# REQ-005-D081
def test_a_create_returns_the_draft(mcp: Session, erp: FakeErpnext) -> None:
    result = create(mcp, taxes_and_charges="Input VAT 19% - EX").data
    name = result["name"]
    assert name.startswith("ACC-PINV-")
    assert result == {
        "name": name,
        "modified": erp.docs["Purchase Invoice"][name]["modified"],
        "status": "Draft",
        "docstatus": 0,
        "company": COMPANY,
        "supplier": "SUPP-0001",
        "posting_date": TODAY,
        "due_date": str(date.fromisoformat(TODAY) + timedelta(days=14)),  # Net 14
        "currency": "EUR",
        "net_total": 200.0,
        "total_taxes_and_charges": 38.0,
        "grand_total": 238.0,
        "taxes": [
            {
                "account_head": "1576 - Input VAT 19% - EX",
                "rate": 19.0,
                "tax_amount": 38.0,
                "add_deduct_tax": "Add",
                "category": "Total",
                "outside_text": {},
            }
        ],
        "tax_summary": [
            {
                "account_head": "1576 - Input VAT 19% - EX",
                "rate": 19.0,
                "taxable_amount": 200.0,
                "tax_amount": 38.0,
                "outside_text": {},
            }
        ],
        "items": [
            {
                "item_code": "PAPER",
                "qty": 10,
                "rate": 20,
                "amount": 200,
                "expense_account": COST,
                "is_free_item": False,
                "outside_text": {},
            }
        ],
        "url": f"https://erp.example.com/desk/purchase-invoice/{name}",
        "warnings": [],
        "truncated": [],
        "outside_text": {},
    }


@pytest.mark.parametrize(
    ("arguments", "named"),
    [
        ({"items": [{"item_code": "PAPER", "qty": 10}]}, "rate"),
        ({"items": [{"item_code": "PAPER", "qty": 10, "rate": 0}]}, "rate"),
        ({"items": [{**ONE_ITEM[0], "income_account": COST}]}, "income_account"),
        ({"bill_no": ""}, "bill_no"),
        ({"bill_no": "R" * 141}, "bill_no"),
        ({"bill_no": " R-4711"}, "bill_no"),
        ({"bill_no": "R-4711 "}, "bill_no"),
        ({"bill_date": "28.10.2026"}, "bill_date"),
        ({"update_stock": 1}, "update_stock"),
        ({"customer": "CUST-0001"}, "customer"),
    ],
)
def test_inputs_outside_the_schema_are_refused_before_erpnext(
    mcp: Session, erp: FakeErpnext, arguments: dict[str, Any], named: str
) -> None:
    result = create(mcp, **arguments)
    assert result.error
    assert named in result.text
    assert erp.received == []


# Duplicates (REQ-005-PRS-F006, REQ-001-PRS-F005)


# REQ-005-D082
def test_the_bill_check_sends_exactly_the_catalogued_call(mcp: Session, erp: FakeErpnext) -> None:
    create(mcp, bill_no="R-9999")
    [check] = erp.lists(PATH)
    assert check.param("fields") == ["name"]
    assert check.param("filters") == [
        ["company", "=", COMPANY],
        ["docstatus", "in", [0, 1]],
        ["supplier", "=", "SUPP-0001"],
        ["bill_no", "=", "R-9999"],
    ]
    assert check.params["order_by"] == "name asc"


# REQ-005-D029, REQ-005-D030
@pytest.mark.parametrize(
    ("bill_no", "found"), [("R-4711", "ACC-PINV-2026-00001"), ("R-4800", DRAFT)]
)
def test_a_recorded_supplier_invoice_is_refused_naming_it(
    mcp: Session, erp: FakeErpnext, bill_no: str, found: str
) -> None:
    result = create(mcp, bill_no=bill_no)
    assert result.error
    assert result.text == BY_BILL.refusal(found)
    assert erp.writes() == []


# REQ-001-D029
@pytest.mark.parametrize(
    "arguments",
    [
        # REQ-005-D035
        {"bill_no": "R-4712"},  # only on a cancelled invoice
        # REQ-005-D032
        {"bill_no": "R-4711", "supplier": "SUPP-0002"},
        # REQ-005-D034
        {"bill_no": "R-6000", "items": DRAFT_ITEMS},  # a bill replaces the item match
    ],
)
def test_other_bills_go_through_without_warning(
    mcp: Session, erp: FakeErpnext, arguments: dict[str, Any]
) -> None:
    result = create(mcp, **arguments)
    assert not result.error, result.text
    assert result.data["warnings"] == []


# REQ-005-D031
def test_a_bill_no_on_a_return_is_refused_naming_it(mcp: Session, erp: FakeErpnext) -> None:
    note = purchase_invoice("ACC-PINV-2026-00004", bill_no="CN-1", is_return=1, status="Return")
    erp.add("Purchase Invoice", note)
    result = create(mcp, bill_no="CN-1")
    assert result.error
    assert result.text == BY_BILL.refusal("ACC-PINV-2026-00004")
    assert erp.writes() == []


# REQ-005-D033, REQ-005-D040
@pytest.mark.parametrize("arguments", [{"bill_no": "R-4900"}, {"items": DRAFT_ITEMS}])
def test_another_companys_invoice_isnt_a_duplicate(
    mcp: Session, erp: FakeErpnext, arguments: dict[str, Any]
) -> None:
    erp.docs["Purchase Invoice"][DRAFT].update(company="Other AG", bill_no="R-4900")
    result = create(mcp, **arguments)
    assert not result.error, result.text
    assert result.data["warnings"] == []


# REQ-001-D030, REQ-001-D031
def test_allow_duplicate_records_the_bill_again_and_says_so(mcp: Session, erp: FakeErpnext) -> None:
    result = create(mcp, bill_no="R-4711", allow_duplicate=True).data
    assert result["warnings"] == [BY_BILL.warning("ACC-PINV-2026-00001")]
    assert len(erp.comments) == 1


@pytest.mark.parametrize("kind", ["create", "update"])
def test_a_written_bill_whose_result_fails_keeps_its_duplicate_warning(
    mcp: Session, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    # REQ-001-PRS-F015: the match, known before the write, still reaches the agent
    failing_after_the_write(monkeypatch)
    if kind == "create":
        result = create(mcp, bill_no="R-4711", allow_duplicate=True)
    else:
        result = update(mcp, bill_no="R-4711")
    assert result.data["warnings"] == [BY_BILL.warning("ACC-PINV-2026-00001"), FAILED_RESULT]


def test_erpnexts_own_bill_check_still_refuses(mcp: Session, erp: FakeErpnext) -> None:
    erp.unique_bills = True
    result = create(mcp, bill_no="R-4711", allow_duplicate=True)
    assert result.error
    assert "Supplier Invoice No exists in Purchase Invoice ACC-PINV-2026-00001" in result.text


# REQ-001-D057
def test_the_bill_check_reaches_the_agent_not_the_notice_before_it(
    mcp: Session, erp: FakeErpnext
) -> None:
    """REQ-001-PRS-F008: for a stock item, ERPNext sends the Expense Head notice before its
    refusal; the agent gets the refusal's message alone."""
    erp.unique_bills = True
    erp.stock_items.add("PAPER")
    result = create(mcp, bill_no="R-4711", allow_duplicate=True)
    assert result.error
    assert result.text.endswith(
        "ERPNext's message: Supplier Invoice No exists in Purchase Invoice ACC-PINV-2026-00001"
    )
    assert "Expense Head" not in result.text


# REQ-001-D026, REQ-001-D027
@pytest.mark.parametrize("arguments", [{}, {"bill_no": "R-9000"}])
def test_a_create_sent_again_is_refused_naming_the_first_draft(
    mcp: Session, erp: FakeErpnext, arguments: dict[str, Any]
) -> None:
    first = create(mcp, **arguments).data
    again = create(mcp, **arguments)
    assert again.error
    assert again.text.startswith("allow_duplicate:")
    assert first["name"] in again.text
    assert len(erp.writes(PATH)) == 1


# REQ-005-D036
# REQ-005-D082
def test_without_a_bill_the_items_match(mcp: Session, erp: FakeErpnext) -> None:
    result = create(mcp, items=DRAFT_ITEMS)
    assert result.error
    assert result.text == BY_ITEMS.refusal(DRAFT)
    [check] = erp.lists(PATH)
    assert check.param("fields") == ["name", "items.item_code", "items.qty", "items.is_free_item"]
    assert check.param("filters") == [
        ["company", "=", COMPANY],
        ["docstatus", "=", 0],
        ["supplier", "=", "SUPP-0001"],
        ["posting_date", "=", TODAY],
    ]
    assert check.params["order_by"] == "name asc"


# Warnings (REQ-005-PRS-F007, REQ-001-PRS-F012, REQ-001-PRS-F016)


# REQ-005-D048, REQ-005-D049
def test_a_replaced_expense_account_warns(mcp: Session, erp: FakeErpnext) -> None:
    erp.stock_items.add("PAPER")
    row = {**ONE_ITEM[0], "expense_account": "4930 - Office - EX"}
    result = create(mcp, bill_no="R-7000", items=[row]).data
    assert result["items"][0]["expense_account"] == STOCK_NOT_BILLED
    [warning] = result["warnings"]
    assert "row 1" in warning.lower()
    assert "PAPER" in warning
    assert "4930 - Office - EX" in warning
    assert STOCK_NOT_BILLED in warning
    [comment] = erp.comments
    assert comment["reference_doctype"] == "Purchase Invoice"
    assert comment["reference_name"] == result["name"]
    assert comment["content"].endswith(f"<br>{warning}")


@pytest.mark.parametrize(
    ("stock", "row"),
    [
        # REQ-005-D053
        (True, ONE_ITEM[0]),  # no account given
        # REQ-005-D054
        (False, {**ONE_ITEM[0], "expense_account": "4930 - Office - EX"}),  # kept
    ],
)
def test_an_expense_account_not_given_or_kept_doesnt_warn(
    mcp: Session, erp: FakeErpnext, stock: bool, row: dict[str, Any]
) -> None:
    if stock:
        erp.stock_items.add("PAPER")
    result = create(mcp, bill_no="R-7000", items=[row]).data
    assert result["warnings"] == []
    assert [c["content"].count("<br>") for c in erp.comments] == [0]


# REQ-001-D122
def test_a_buying_pricing_rule_that_replaced_a_rate_warns(mcp: Session, erp: FakeErpnext) -> None:
    erp.rules["PAPER"] = 18.0
    result = create(mcp, bill_no="R-7000").data
    [warning] = result["warnings"]
    assert "20" in warning
    assert "18" in warning


# REQ-001-D079, REQ-001-D080
def test_a_purchase_template_without_tax_warns_on_create_and_update(
    mcp: Session, erp: FakeErpnext
) -> None:
    erp.add(
        "Purchase Taxes and Charges Template",
        purchase_tax_template("Zero - EX", taxes=[{**VAT_ROWS[0], "rate": 0.0}]),
    )
    warning = (
        "Tax template Zero - EX was given, but the tax total is 0; check the template and the "
        "items' tax templates."
    )
    assert create(mcp, taxes_and_charges="Zero - EX").data["warnings"] == [warning]
    assert update(mcp, taxes_and_charges="Zero - EX").data["warnings"] == [warning]


# update_draft_purchase_invoice


# REQ-001-D016
# REQ-005-D023
def test_an_update_sends_exactly_the_catalogued_body(mcp: Session, erp: FakeErpnext) -> None:
    row = {
        "item_code": "PAPER",
        "qty": 12,
        "rate": 19,
        "uom": "Box",
        "expense_account": "4930 - Office - EX",
        "cost_center": "Main - EX",
    }
    result = update(
        mcp,
        bill_no="R-4801",
        bill_date="2026-10-20",
        posting_date="2026-11-02",
        due_date="2026-11-30",
        items=[row],
        remarks="Corrected",
    )
    assert not result.error, result.text
    [put] = erp.writes(PATH)
    assert (put.method, put.path) == ("PUT", f"{PATH}/{DRAFT}")
    assert put.body == {
        "bill_no": "R-4801",
        "bill_date": "2026-10-20",
        "posting_date": "2026-11-02",
        "set_posting_time": 1,
        "due_date": "2026-11-30",
        "payment_terms_template": "",
        "payment_schedule": [],
        "items": [row],
        "remarks": "Corrected",
        "modified": MODIFIED,
    }


def test_an_update_returns_the_draft_with_its_purchase_fields(
    mcp: Session, erp: FakeErpnext
) -> None:
    result = update(mcp, remarks="Corrected").data
    assert result["items"] == [
        {
            "item_code": "PAPER",
            "qty": 5,
            "rate": 20,
            "amount": 100,
            "expense_account": COST,
            "is_free_item": False,
            "outside_text": {},
        }
    ]
    assert result["taxes"] == [
        {
            "account_head": "1576 - Input VAT 19% - EX",
            "rate": 19.0,
            "tax_amount": 19.0,
            "add_deduct_tax": "Add",
            "category": "Total",
            "outside_text": {},
        }
    ]


# REQ-005-D078
def test_an_update_with_a_template_sends_the_purchase_rows(mcp: Session, erp: FakeErpnext) -> None:
    update(mcp, taxes_and_charges="Input VAT 19% - EX")
    [put] = erp.writes(PATH)
    assert put.body == {
        "taxes_and_charges": "Input VAT 19% - EX",
        "taxes": VAT_ROWS,
        "modified": MODIFIED,
    }


# REQ-001-D160
# REQ-005-D079
def test_clearing_the_template_warns_of_item_tax_rows(mcp: Session, erp: FakeErpnext) -> None:
    erp.item_taxes["PAPER"] = ITEM_TAX
    result = update(mcp, taxes_and_charges="").data
    [put] = erp.writes(PATH)
    assert put.body == {"taxes_and_charges": "", "taxes": [], "modified": MODIFIED}
    assert len(result["taxes"]) == 1
    # The fixture draft holds PAPER once, at 100
    assert result["warnings"] == [ITEM_TAX_WARNING.replace("38.00", "19.00")]


# REQ-001-D161, REQ-001-D162
def test_item_tax_rows_warn_again_until_a_template_replaces_them(
    mcp: Session, erp: FakeErpnext
) -> None:
    erp.item_taxes["PAPER"] = ITEM_TAX
    draft = create(mcp).data
    again = update(mcp, draft["name"], draft["modified"], remarks="Checked").data
    assert again["warnings"] == [ITEM_TAX_WARNING]
    replaced = update(
        mcp, draft["name"], again["modified"], taxes_and_charges="Input VAT 19% - EX"
    ).data
    assert replaced["warnings"] == []


# REQ-005-D080
def test_clearing_the_bill_number(mcp: Session, erp: FakeErpnext) -> None:
    result = update(mcp, bill_no="")
    assert not result.error, result.text
    [put] = erp.writes(PATH)
    assert put.body == {"bill_no": "", "modified": MODIFIED}
    assert erp.docs["Purchase Invoice"][DRAFT]["bill_no"] == ""


@pytest.mark.parametrize(
    ("arguments", "named"),
    [
        ({"supplier": "SUPP-0002"}, "supplier"),
        ({"update_stock": 1}, "update_stock"),
        ({"items": [{"item_code": "PAPER", "qty": 1}]}, "rate"),
        ({}, "at least one"),
    ],
)
def test_an_update_refuses_what_it_doesnt_take(
    mcp: Session, erp: FakeErpnext, arguments: dict[str, Any], named: str
) -> None:
    result = update(mcp, **arguments)
    assert result.error
    assert named in result.text
    assert erp.received == []


# REQ-005-D020
def test_a_posting_date_set_by_an_update_is_kept(mcp: Session, erp: FakeErpnext) -> None:
    dated = update(mcp, posting_date="2026-11-02").data
    erp.today = "2026-10-30"
    later = update(mcp, modified=dated["modified"], remarks="Checked").data
    assert later["posting_date"] == "2026-11-02"


# REQ-001-D014
def test_a_draft_another_user_created_isnt_updated(mcp: Session, erp: FakeErpnext) -> None:
    erp.docs["Purchase Invoice"][DRAFT]["owner"] = "bookkeeper@example.com"
    result = update(mcp, bill_no="B-2")
    assert (result.error, result.text) == (
        True,
        f"name: {DRAFT} was created by another user; only drafts the agent user created can "
        "be updated.",
    )
    assert erp.writes() == []


def test_only_drafts_can_be_updated(mcp: Session, erp: FakeErpnext) -> None:
    stored = erp.docs["Purchase Invoice"]["ACC-PINV-2026-00001"]
    result = update(mcp, "ACC-PINV-2026-00001", stored["modified"], remarks="Changed")
    assert result.error
    assert "submitted" in result.text
    assert erp.writes() == []


# REQ-001-D023, REQ-001-D024
def test_a_stale_update_changes_nothing(mcp: Session, erp: FakeErpnext) -> None:
    result = update(mcp, modified="2026-10-28 10:00:00.000000", remarks="Changed")
    assert result.error
    assert "changed" in result.text
    assert erp.writes() == []


# REQ-005-D050
def test_an_update_warns_where_an_expense_account_was_replaced(
    mcp: Session, erp: FakeErpnext
) -> None:
    erp.stock_items.add("PAPER")
    row = {**ONE_ITEM[0], "expense_account": "4930 - Office - EX"}
    result = update(mcp, items=[row]).data
    [warning] = result["warnings"]
    assert STOCK_NOT_BILLED in warning
    [comment] = erp.comments
    assert comment["reference_name"] == DRAFT
    assert comment["content"].endswith(f"<br>{warning}")


# REQ-001-D135
def test_an_update_of_the_bill_date_recounts_the_due_date(mcp: Session, erp: FakeErpnext) -> None:
    result = update(mcp, bill_date="2026-10-25").data
    assert result["due_date"] == "2026-11-08"  # Net 14 from the bill date
    [put] = erp.writes(PATH)
    assert put.body == {
        "bill_date": "2026-10-25",
        "payment_schedule": [],
        "due_date": None,
        "modified": MODIFIED,
    }


# Tax withholding


# REQ-005-D026, REQ-005-D027
@pytest.mark.parametrize(
    "withholding", [{"tax_withholding_category": "TDS"}, {"tax_withholding_group": "Contractors"}]
)
def test_a_supplier_with_withholding_gets_it_applied(
    mcp: Session, erp: FakeErpnext, withholding: dict[str, str]
) -> None:
    erp.add("Supplier", supplier("SUPP-0003", **withholding))
    result = create(mcp, supplier="SUPP-0003")
    assert not result.error, result.text
    read = next(r for r in erp.received if r.path == "/api/method/frappe.client.get")
    assert read.params == {"doctype": "Supplier", "name": "SUPP-0003"}
    [post] = erp.writes(PATH)
    assert post.body["apply_tds"] == 1


# REQ-005-D028
def test_a_supplier_without_withholding_gets_none(mcp: Session, erp: FakeErpnext) -> None:
    create(mcp, bill_no="R-7000")
    [post] = erp.writes(PATH)
    assert "apply_tds" not in post.body


def test_an_unknown_supplier_names_the_input(mcp: Session, erp: FakeErpnext) -> None:
    result = create(mcp, supplier="NOBODY")
    assert result.error
    assert result.text.startswith("supplier: ")
    assert erp.writes() == []


# The bill check on update (REQ-005-PRS-F006)


# REQ-005-D044
def test_an_update_to_a_recorded_bill_warns(mcp: Session, erp: FakeErpnext) -> None:
    result = update(mcp, bill_no="R-4711").data
    assert result["warnings"] == [BY_BILL.warning("ACC-PINV-2026-00001")]
    [check] = erp.lists(PATH)
    assert check.param("filters") == [
        ["company", "=", COMPANY],
        ["docstatus", "in", [0, 1]],
        ["supplier", "=", "SUPP-0001"],
        ["bill_no", "=", "R-4711"],
        ["name", "!=", DRAFT],
    ]
    [comment] = erp.comments
    assert comment["reference_name"] == DRAFT
    assert comment["content"].endswith(f"<br>{result['warnings'][0]}")


# REQ-005-D045
def test_an_update_to_another_drafts_bill_warns(mcp: Session, erp: FakeErpnext) -> None:
    other = purchase_invoice("ACC-PINV-2026-00011", bill_no="R-4900", docstatus=0, status="Draft")
    erp.add("Purchase Invoice", other)
    result = update(mcp, bill_no="R-4900").data
    assert result["warnings"] == [BY_BILL.warning("ACC-PINV-2026-00011")]
    [comment] = erp.comments
    assert comment["reference_name"] == DRAFT
    assert comment["content"].endswith(f"<br>{result['warnings'][0]}")


# REQ-005-D046
def test_an_update_to_a_cancelled_bill_doesnt_warn(mcp: Session) -> None:
    assert update(mcp, bill_no="R-4712").data["warnings"] == []


# REQ-005-D084
def test_an_update_to_a_returns_bill_no_warns(mcp: Session, erp: FakeErpnext) -> None:
    note = purchase_invoice("ACC-PINV-2026-00004", bill_no="CN-1", is_return=1, status="Return")
    erp.add("Purchase Invoice", note)
    result = update(mcp, bill_no="CN-1").data
    assert result["warnings"] == [BY_BILL.warning("ACC-PINV-2026-00004")]


@pytest.mark.parametrize(
    "other",
    [
        # REQ-005-D092
        {"supplier": "SUPP-0002"},
        # REQ-005-D093
        {"company": "Other AG"},
    ],
)
def test_an_update_to_a_bill_of_another_supplier_or_company_doesnt_warn(
    mcp: Session, erp: FakeErpnext, other: dict[str, str]
) -> None:
    erp.add("Purchase Invoice", purchase_invoice("ACC-PINV-2026-00012", bill_no="R-4950", **other))
    result = update(mcp, bill_no="R-4950")
    assert not result.error, result.text
    assert result.data["warnings"] == []


# REQ-005-D047
def test_the_drafts_own_bill_doesnt_warn(mcp: Session, erp: FakeErpnext) -> None:
    result = update(mcp, bill_no="R-4800").data
    assert result["warnings"] == []
    cleared = update(mcp, modified=result["modified"], bill_no="").data
    assert cleared["warnings"] == []
    assert len(erp.lists(PATH)) == 1  # a cleared bill_no isn't checked


# Row warnings: per row, and accounts without regard to case


# REQ-005-D051
def test_the_cap_counts_rows_not_warnings(mcp: Session, erp: FakeErpnext) -> None:
    erp.rules["PAPER"] = 18.0
    erp.stock_items.add("PAPER")
    row = {**ONE_ITEM[0], "expense_account": "4930 - Office - EX"}
    result = create(mcp, bill_no="R-7000", items=[row] * 15).data
    assert len(result["warnings"]) == 30
    assert not any("more rows" in w for w in result["warnings"])


# REQ-005-D055
def test_an_account_in_another_case_doesnt_warn(mcp: Session, erp: FakeErpnext) -> None:
    row = {**ONE_ITEM[0], "expense_account": "4930 - office - ex"}
    result = create(mcp, bill_no="R-7000", items=[row]).data
    assert result["items"][0]["expense_account"] == "4930 - Office - EX"
    assert result["warnings"] == []


# The item match without a bill


# REQ-001-D029
@pytest.mark.parametrize(
    "arguments",
    [
        # REQ-005-D041
        {"items": [{**DRAFT_ITEMS[0], "qty": 6}]},
        # REQ-005-D042
        {"items": [{**DRAFT_ITEMS[0], "item_code": "TONER"}]},
        # REQ-005-D043
        {"items": DRAFT_ITEMS, "posting_date": "2026-10-30"},
        # REQ-005-D083
        {"items": DRAFT_ITEMS, "supplier": "SUPP-0002"},
    ],
)
def test_a_create_differing_from_the_draft_goes_through(
    mcp: Session, arguments: dict[str, Any]
) -> None:
    result = create(mcp, **arguments)
    assert not result.error, result.text
    assert result.data["warnings"] == []


# REQ-005-D039
def test_a_submitted_invoice_with_the_same_items_isnt_a_duplicate(
    mcp: Session, erp: FakeErpnext
) -> None:
    erp.docs["Purchase Invoice"][DRAFT].update(docstatus=1, status="Unpaid")
    result = create(mcp, items=DRAFT_ITEMS)
    assert not result.error, result.text
    assert result.data["warnings"] == []


# REQ-005-D037
def test_the_items_match_in_another_order(mcp: Session) -> None:
    paper, toner = ONE_ITEM[0], {"item_code": "TONER", "qty": 1, "rate": 90}
    first = create(mcp, items=[paper, toner]).data
    again = create(mcp, items=[toner, paper])
    assert again.error
    assert again.text == BY_ITEMS.refusal(first["name"])


# REQ-005-D038
def test_a_draft_with_an_added_free_item_still_matches(mcp: Session, erp: FakeErpnext) -> None:
    erp.free_items["PAPER"] = "GIFT"
    first = create(mcp).data
    assert [r["item_code"] for r in first["items"]] == ["PAPER", "GIFT"]
    again = create(mcp)
    assert again.error
    assert again.text == BY_ITEMS.refusal(first["name"])


# REQ-001-D030, REQ-001-D031
def test_allow_duplicate_on_the_item_match_warns(mcp: Session, erp: FakeErpnext) -> None:
    result = create(mcp, items=DRAFT_ITEMS, allow_duplicate=True).data
    assert result["warnings"] == [BY_ITEMS.warning(DRAFT)]
    assert len(erp.comments) == 1


# REQ-001-D033, REQ-001-D034
def test_a_duplicate_check_that_reads_its_bound_warns(
    mcp: Session, erp: FakeErpnext, monkeypatch: pytest.MonkeyPatch
) -> None:
    # REQ-001-PRS-F005: two drafts' rows fill the check's bound; a match beyond it is missed
    two = [
        {"item_code": "PAPER", "qty": 1, "rate": 20},
        {"item_code": "SKU-2", "qty": 1, "rate": 10},
    ]
    create(mcp, items=two)
    bounded(monkeypatch, 2)
    result = create(mcp, items=[{"item_code": "SKU-2", "qty": 7, "rate": 10}])
    assert not result.error, result.text
    assert result.data["warnings"] == [capped(2)]
    *_, comment = erp.comments
    assert capped(2) in comment["content"]


# REQ-001-D035
def test_a_draft_cut_off_at_the_bound_does_not_match(
    mcp: Session, erp: FakeErpnext, monkeypatch: pytest.MonkeyPatch
) -> None:
    # REQ-001-PRS-F005: the bound takes the fixture draft's row and the next draft's first
    paper = {"item_code": "PAPER", "qty": 1, "rate": 20}
    create(mcp, items=[paper, {"item_code": "SKU-2", "qty": 1, "rate": 10}])
    bounded(monkeypatch, 2)
    result = create(mcp, items=[paper])
    assert not result.error, result.text
    assert result.data["warnings"] == [capped(2)]


def test_a_bill_older_than_its_terms_needs_its_due_date(mcp: Session) -> None:
    # v16 counts the due date from the bill date but never before the posting date, and
    # then refuses it as later than the terms allow.
    old = create(mcp, bill_no="R-3000", bill_date="2026-09-01")
    assert old.error
    assert "Due Date cannot be after" in old.text
    given = create(mcp, bill_no="R-3000", bill_date="2026-09-01", due_date="2026-09-15")
    assert not given.error, given.text
    assert given.data["due_date"] == "2026-09-15"


# Drafts per hour (REQ-001-PRS-F019)


# REQ-001-D153
def test_the_limit_counts_purchase_invoices_on_their_own(
    limited: Session, erp: FakeErpnext
) -> None:
    for number in range(DRAFTS_PER_HOUR):
        name = f"ACC-SINV-2026-{30 + number:05d}"
        erp.add("Sales Invoice", sales_invoice(name, creation="2026-10-29 01:30:00.000000"))
    assert not create(limited).error
    for number in range(DRAFTS_PER_HOUR - 1):
        name = f"ACC-PINV-2026-{30 + number:05d}"
        doc = purchase_invoice(name, owner=AGENT, creation="2026-10-29 01:30:00.000000")
        erp.add("Purchase Invoice", doc)
    result = create(limited, items=[{"item_code": "PAPER", "qty": 11, "rate": 20}])
    assert result.error
    assert result.text.startswith(
        f"The agent user created {DRAFTS_PER_HOUR} purchase invoices in the last hour, "
    )
