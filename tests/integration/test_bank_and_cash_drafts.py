"""Payment entry drafts (REQ-007-PRS-F004, REQ-007-PRS-F005, REQ-007-PRS-F006,
REQ-007-PRS-F007). REQ-001's draft rules are tested through the sales drafts; these tests
show the payment's bodies, its bank account, its rules on references and amounts, its
duplicate match by the bank's reference, its warnings, and that the limit of drafts per
hour counts payment entries on their own (REQ-001-PRS-F019)."""

from collections.abc import Callable
from typing import Any

import pytest

from tests.fakes.erpnext import (
    AGENT,
    COMPANY,
    FakeErpnext,
    account,
    bank_account,
    customer,
    payment_entry,
    purchase_invoice,
    sales_invoice,
    supplier,
)
from tests.fakes.settings import DRAFTS_PER_HOUR
from tests.integration.clock import TODAY
from tests.integration.duplicates import FAILED_RESULT, Duplicate, failing_after_the_write
from tests.integration.mcp import Result, Session

PATH = "/api/resource/Payment Entry"
MAIN = "Main - Example Bank"
BANK = "1200 - Bank - EX"
INVOICE = "ACC-SINV-2026-00001"  # submitted, 119 outstanding
BILL = "ACC-PINV-2026-00001"  # submitted, the supplier's
DRAFT = "ACC-PAY-2026-00010"
MODIFIED = "2026-10-28 11:00:00.000000"
PAID = [{"reference_name": INVOICE, "allocated_amount": 119}]
BY_REFERENCE = Duplicate("payment entry", "party and bank reference (reference_no)")


@pytest.fixture
def erp(erpnext: FakeErpnext) -> FakeErpnext:
    erpnext.today = TODAY
    erpnext.add("Customer", customer("CUST-0001"))
    erpnext.add("Customer", customer("CUST-0002"))
    erpnext.add("Supplier", supplier("SUPP-0001"))
    erpnext.add("Bank Account", bank_account(MAIN))
    erpnext.add(
        "Bank Account", bank_account("Savings - Example Bank", account="1210 - Savings - EX")
    )
    erpnext.add("Bank Account", bank_account("Old - Example Bank", disabled=1))
    erpnext.add("Bank Account", bank_account("Main - Other Bank", company="Other AG"))
    erpnext.add(
        "Bank Account",
        bank_account(
            "Customer - Their Bank", is_company_account=0, party_type="Customer", party="CUST-0001"
        ),
    )
    erpnext.add("Sales Invoice", sales_invoice(INVOICE))
    erpnext.add("Sales Invoice", sales_invoice("ACC-SINV-2026-00002", outstanding_amount=50.0))
    erpnext.add("Sales Invoice", sales_invoice("ACC-SINV-2026-00003", customer="CUST-0002"))
    erpnext.add(
        "Sales Invoice",
        sales_invoice("ACC-SINV-2026-00004", docstatus=0, status="Draft"),
    )
    erpnext.add(
        "Sales Invoice",
        sales_invoice("ACC-SINV-2026-00005", docstatus=2, status="Cancelled"),
    )
    erpnext.add(
        "Sales Invoice",
        sales_invoice("ACC-SINV-2026-00006", outstanding_amount=0.0, status="Paid"),
    )
    erpnext.add(
        "Sales Invoice",
        sales_invoice("ACC-SINV-2026-00007", is_return=1, outstanding_amount=-119.0),
    )
    erpnext.add("Sales Invoice", sales_invoice("ACC-SINV-2026-00008", company="Other AG"))
    erpnext.add("Purchase Invoice", purchase_invoice(BILL))
    erpnext.add("Payment Entry", payment_entry("ACC-PAY-2026-00001"))  # reference TX-4711
    erpnext.add(
        "Payment Entry",
        payment_entry(
            "ACC-PAY-2026-00002", reference_no="TX-4712", docstatus=2, status="Cancelled"
        ),
    )
    erpnext.add(
        "Payment Entry",
        payment_entry(
            DRAFT,
            reference_no="TX-4800",
            reference_date="2026-10-27",
            posting_date="2026-10-27",
            paid_amount=80.0,
            received_amount=80.0,
            unallocated_amount=0.0,
            docstatus=0,
            status="Draft",
            owner=AGENT,
            modified=MODIFIED,
            references=[
                {
                    "doctype": "Payment Entry Reference",
                    "reference_doctype": "Sales Invoice",
                    "reference_name": INVOICE,
                    "allocated_amount": 80.0,
                    "outstanding_amount": 119.0,
                }
            ],
        ),
    )
    return erpnext


def create(mcp: Session, **arguments: Any) -> Result:
    return mcp.call(
        "create_draft_payment_entry",
        {
            "party_type": "Customer",
            "party": "CUST-0001",
            "bank_account": MAIN,
            "paid_amount": 119,
            "reference_no": "TX-5000",
            **arguments,
        },
    )


def update(mcp: Session, name: str = DRAFT, modified: str = MODIFIED, **arguments: Any) -> Result:
    return mcp.call("update_draft_payment_entry", {"name": name, "modified": modified, **arguments})


# create_draft_payment_entry (REQ-007-PRS-F004)


# REQ-001-D004, REQ-001-D044
# REQ-007-D024, REQ-007-D025, REQ-007-D026, REQ-007-D027
def test_a_receipt_sends_exactly_the_catalogued_body(mcp: Session, erp: FakeErpnext) -> None:
    result = create(
        mcp,
        posting_date="2026-11-02",
        reference_date="2026-11-01",
        references=PAID,
    )
    assert not result.error, result.text
    [post] = erp.writes(PATH)
    assert (post.method, post.path) == ("POST", PATH)
    assert post.body == {
        "payment_type": "Receive",
        "party_type": "Customer",
        "party": "CUST-0001",
        "bank_account": MAIN,
        "paid_to": BANK,
        "paid_amount": 119,
        "received_amount": 119,
        "reference_no": "TX-5000",
        "reference_date": "2026-11-01",
        "posting_date": "2026-11-02",
        "references": [
            {
                "reference_doctype": "Sales Invoice",
                "reference_name": INVOICE,
                "allocated_amount": 119,
            }
        ],
        "company": COMPANY,
        "docstatus": 0,
    }


# REQ-007-D028, REQ-007-D029, REQ-007-D030, REQ-007-D031
def test_a_payment_to_a_supplier_sends_pay_from_the_bank(mcp: Session, erp: FakeErpnext) -> None:
    result = create(
        mcp,
        party_type="Supplier",
        party="SUPP-0001",
        paid_amount=47.6,
        references=[{"reference_name": BILL, "allocated_amount": 47.6}],
    )
    assert not result.error, result.text
    [post] = erp.writes(PATH)
    assert post.body["payment_type"] == "Pay"
    assert post.body["paid_from"] == BANK
    assert "paid_to" not in post.body
    assert (post.body["paid_amount"], post.body["received_amount"]) == (47.6, 47.6)
    assert post.body["references"] == [
        {"reference_doctype": "Purchase Invoice", "reference_name": BILL, "allocated_amount": 47.6}
    ]


# REQ-007-D032
def test_a_create_without_dates_sends_today_for_both(mcp: Session, erp: FakeErpnext) -> None:
    result = create(mcp)
    assert not result.error, result.text
    [post] = erp.writes(PATH)
    assert post.body == {
        "payment_type": "Receive",
        "party_type": "Customer",
        "party": "CUST-0001",
        "bank_account": MAIN,
        "paid_to": BANK,
        "paid_amount": 119,
        "received_amount": 119,
        "reference_no": "TX-5000",
        "reference_date": TODAY,
        "posting_date": TODAY,
        "company": COMPANY,
        "docstatus": 0,
    }


# REQ-007-D033
def test_the_reference_date_defaults_to_the_posting_date(mcp: Session, erp: FakeErpnext) -> None:
    create(mcp, posting_date="2026-10-20")
    [post] = erp.writes(PATH)
    assert post.body["reference_date"] == "2026-10-20"


# REQ-001-D010
# REQ-007-D085
# REQ-007-D090
# REQ-001-D237
def test_a_create_returns_the_draft(mcp: Session, erp: FakeErpnext) -> None:
    result = create(mcp, paid_amount=119, references=PAID).data
    name = result["name"]
    assert name.startswith("ACC-PAY-")
    assert result == {
        "name": name,
        "modified": erp.docs["Payment Entry"][name]["modified"],
        "status": "Draft",
        "docstatus": 0,
        "company": COMPANY,
        "payment_type": "Receive",
        "posting_date": TODAY,
        "party_type": "Customer",
        "party": "CUST-0001",
        "bank_account": MAIN,
        "paid_from": "1400 - Debtors - EX",
        "paid_to": BANK,
        "paid_amount": 119,
        "received_amount": 119,
        "paid_from_account_currency": "EUR",
        "paid_to_account_currency": "EUR",
        "reference_date": TODAY,
        "total_allocated_amount": 119,
        "unallocated_amount": 0,
        "references": [
            {
                "reference_doctype": "Sales Invoice",
                "reference_name": INVOICE,
                "allocated_amount": 119,
                "outstanding_amount": 119,
                "outside_text": {},
            }
        ],
        "url": f"https://erp.example.com/desk/payment-entry/{name}",
        "warnings": [],
        "truncated": [],
        "outside_text": {"reference_no": "TX-5000"},
    }


def test_the_create_says_how_to_retry(mcp: Session) -> None:
    tools = {t["name"]: t for t in mcp.tools()}
    description = tools["create_draft_payment_entry"]["description"]
    assert "`list_payment_entries` with `state` draft" in description


@pytest.mark.parametrize(
    "bank",
    [
        # REQ-007-D034
        "Main - Other Bank",  # another company's
        # REQ-007-D036
        "Customer - Their Bank",  # a party's
        # REQ-007-D038
        "Old - Example Bank",  # disabled
        "Nowhere - No Bank",
    ],
)
def test_only_an_enabled_bank_account_of_the_company_is_taken(
    mcp: Session, erp: FakeErpnext, bank: str
) -> None:
    result = create(mcp, bank_account=bank)
    assert result.error
    assert result.text.startswith("bank_account: ")
    assert bank in result.text
    assert erp.writes() == []


def test_the_bank_account_is_read_by_its_name(mcp: Session, erp: FakeErpnext) -> None:
    create(mcp)
    read = next(r for r in erp.received if r.path == "/api/method/frappe.client.get")
    assert read.params == {"doctype": "Bank Account", "name": MAIN}


@pytest.mark.parametrize(
    ("arguments", "says"),
    [
        ({"paid_amount": 0}, "paid_amount: "),
        ({"paid_amount": -5}, "paid_amount: "),
        ({"paid_amount": 1.005}, "paid_amount: "),
        ({"paid_amount": 1_000_000_000.01}, "paid_amount: "),
        ({"party_type": "Employee", "party": "E-1"}, "party_type: "),
        ({"reference_no": ""}, "reference_no: "),
        ({"reference_no": " TX-1"}, "reference_no: "),
        ({"references": [{"reference_name": INVOICE, "allocated_amount": 0}]}, "references.0."),
        ({"references": [{"reference_name": INVOICE, "allocated_amount": 1.005}]}, "references.0."),
        ({"references": [{"reference_name": INVOICE}]}, "references.0.allocated_amount: "),
        (
            {"references": [{"reference_name": INVOICE, "allocated_amount": 1}] * 21},
            "references: List should have at most 20 items",
        ),
        (
            {"references": [{**PAID[0], "reference_doctype": "Journal Entry"}]},
            "references.0.reference_doctype: Extra inputs are not permitted",
        ),
        ({"payment_type": "Internal Transfer"}, "payment_type: Extra inputs are not permitted"),
        ({"paid_to": "1000 - Cash - EX"}, "paid_to: Extra inputs are not permitted"),
    ],
)
def test_inputs_outside_the_schema_are_refused(
    mcp: Session, erp: FakeErpnext, arguments: dict[str, Any], says: str
) -> None:
    result = create(mcp, **arguments)
    assert result.error
    assert says in result.text
    assert erp.received == []


def test_amounts_take_cents(mcp: Session, erp: FakeErpnext) -> None:
    result = create(mcp, paid_amount=10.05, references=[{**PAID[0], "allocated_amount": 3.35}])
    assert not result.error, result.text
    assert (result.data["paid_amount"], result.data["unallocated_amount"]) == (10.05, 6.7)


# The rules before ERPNext (REQ-007-PRS-F005)


@pytest.mark.parametrize(
    ("invoice", "says"),
    [
        # REQ-007-D059
        ("ACC-SINV-2026-00003", "is CUST-0002's invoice, not CUST-0001's"),
        # REQ-007-D054
        ("ACC-SINV-2026-00004", "is a draft; only submitted invoices are paid"),
        # REQ-007-D055
        ("ACC-SINV-2026-00005", "is cancelled; only submitted invoices are paid"),
        # REQ-007-D056
        ("ACC-SINV-2026-00006", "has nothing outstanding"),
        # REQ-007-D057
        ("ACC-SINV-2026-00007", "is a return; it takes no payment"),
        # REQ-007-D061
        ("ACC-SINV-2026-00008", "doesn't exist"),  # another company's
        ("ACC-SINV-2026-09999", "doesn't exist"),
    ],
)
@pytest.mark.parametrize("write", [create, update], ids=["create", "update"])
def test_only_the_partys_open_invoices_take_a_payment(
    mcp: Session, erp: FakeErpnext, write: Callable[..., Result], invoice: str, says: str
) -> None:
    result = write(mcp, references=[{"reference_name": invoice, "allocated_amount": 10}])
    assert result.error
    assert result.text.startswith("references: ")
    assert invoice in result.text
    assert says in result.text
    assert erp.writes() == []


# REQ-007-D063, REQ-007-D065
@pytest.mark.parametrize(
    ("party", "invoice"), [("CUST-0001", INVOICE.lower()), ("cust-0001", INVOICE)]
)
def test_names_in_another_case_take_a_payment(
    mcp: Session, erp: FakeErpnext, party: str, invoice: str
) -> None:
    # ERPNext finds names case-insensitively; the allocation carries the stored name.
    paid = [{"reference_name": invoice, "allocated_amount": 119}]
    result = create(mcp, party=party, references=paid)
    assert not result.error, result.text
    [post] = erp.writes(PATH)
    assert post.body["references"] == [
        {"reference_doctype": "Sales Invoice", "reference_name": INVOICE, "allocated_amount": 119}
    ]


# REQ-007-D064
def test_a_party_without_its_accents_takes_a_payment(mcp: Session, erp: FakeErpnext) -> None:
    # REQ-001-PRS-F027: ERPNext compares names without regard to accents too
    erp.docs["Customer"]["Müller GmbH"] = {
        **erp.docs["Customer"]["CUST-0001"],
        "name": "Müller GmbH",
    }
    erp.docs["Sales Invoice"][INVOICE]["customer"] = "Müller GmbH"
    paid = [{"reference_name": INVOICE, "allocated_amount": 119}]
    result = create(mcp, party="Muller GmbH", references=paid)
    assert not result.error, result.text
    [post] = erp.writes(PATH)
    assert [r["reference_name"] for r in post.body["references"]] == [INVOICE]


# REQ-007-D066
def test_an_invoice_without_its_accents_takes_a_payment(mcp: Session, erp: FakeErpnext) -> None:
    # A naming series may hold an accent
    erp.add("Sales Invoice", sales_invoice("GESCHÄFT-2026-1"))
    paid = [{"reference_name": "GESCHAFT-2026-1", "allocated_amount": 119}]
    result = create(mcp, references=paid)
    assert not result.error, result.text
    [post] = erp.writes(PATH)
    assert [r["reference_name"] for r in post.body["references"]] == ["GESCHÄFT-2026-1"]


# REQ-001-D236
# REQ-007-D065
def test_an_update_sends_the_references_stored_names(mcp: Session, erp: FakeErpnext) -> None:
    # REQ-001-PRS-F027: an update's references go out as stored, as a create's do
    references = [{"reference_name": INVOICE.lower(), "allocated_amount": 50}]
    result = update(mcp, references=references)
    assert not result.error, result.text
    [put] = erp.writes(PATH)
    assert [r["reference_name"] for r in put.body["references"]] == [INVOICE]


# REQ-007-D091
def test_the_invoices_are_checked_in_one_catalogued_call(mcp: Session, erp: FakeErpnext) -> None:
    second = {"reference_name": "ACC-SINV-2026-00002", "allocated_amount": 50}
    result = create(mcp, paid_amount=169, references=[*PAID, second])
    assert not result.error, result.text
    [check] = erp.lists("/api/resource/Sales Invoice")
    assert check.param("fields") == [
        "name",
        "customer",
        "docstatus",
        "is_return",
        "outstanding_amount",
    ]
    assert check.param("filters") == [
        ["company", "=", COMPANY],
        ["name", "in", [INVOICE, "ACC-SINV-2026-00002"]],
    ]


# REQ-007-D058
def test_a_purchase_invoice_on_hold_is_refused(mcp: Session, erp: FakeErpnext) -> None:
    erp.add("Purchase Invoice", purchase_invoice("ACC-PINV-2026-00002", on_hold=1))
    held = [{"reference_name": "ACC-PINV-2026-00002", "allocated_amount": 10}]
    supplier_side = {"party_type": "Supplier", "party": "SUPP-0001"}
    result = create(mcp, **supplier_side, references=held)
    assert result.error
    assert result.text.startswith("references: ")
    assert "ACC-PINV-2026-00002 is on hold" in result.text
    [check] = erp.lists("/api/resource/Purchase Invoice")
    assert check.param("fields") == [
        "name",
        "supplier",
        "docstatus",
        "is_return",
        "outstanding_amount",
        "on_hold",
    ]
    assert erp.writes() == []


# REQ-007-D058
def test_an_update_refuses_a_purchase_invoice_on_hold(mcp: Session, erp: FakeErpnext) -> None:
    erp.add("Purchase Invoice", purchase_invoice("ACC-PINV-2026-00002", on_hold=1))
    made = create(mcp, party_type="Supplier", party="SUPP-0001").data
    held = [{"reference_name": "ACC-PINV-2026-00002", "allocated_amount": 10}]
    result = update(mcp, made["name"], made["modified"], references=held)
    assert result.error
    assert result.text.startswith("references: ")
    assert "ACC-PINV-2026-00002 is on hold" in result.text
    assert len(erp.writes(PATH)) == 1  # the create's


# REQ-007-D062, REQ-007-D067
@pytest.mark.parametrize("write", [create, update], ids=["create", "update"])
@pytest.mark.parametrize("again", [INVOICE, INVOICE.lower()])
def test_an_invoice_given_twice_is_refused(
    mcp: Session, erp: FakeErpnext, write: Callable[..., Result], again: str
) -> None:
    # ERPNext finds names case-insensitively, so one invoice in two cases is given twice.
    twice = [{"reference_name": n, "allocated_amount": 10} for n in (INVOICE, again)]
    result = write(mcp, paid_amount=20, references=twice)
    assert result.error
    given = ", ".join(sorted({INVOICE, again}))
    assert result.text == f"references: give each invoice once; {given} is given twice."
    assert erp.writes() == []


# REQ-007-D068
@pytest.mark.parametrize("write", [create, update], ids=["create", "update"])
def test_an_allocation_above_the_outstanding_amount_is_refused(
    mcp: Session, erp: FakeErpnext, write: Callable[..., Result]
) -> None:
    result = write(
        mcp, references=[{"reference_name": "ACC-SINV-2026-00002", "allocated_amount": 50.01}]
    )
    assert result.error
    assert result.text.startswith("references: ")
    assert "ACC-SINV-2026-00002" in result.text
    assert "50.01" in result.text
    assert " 50 " in result.text
    assert erp.writes() == []


def test_a_residual_below_one_takes_a_payment(mcp: Session, erp: FakeErpnext) -> None:
    erp.add("Sales Invoice", sales_invoice("ACC-SINV-2026-00009", outstanding_amount=0.5))
    residual = [{"reference_name": "ACC-SINV-2026-00009", "allocated_amount": 0.5}]
    result = create(mcp, paid_amount=0.5, references=residual)
    assert not result.error, result.text
    [post] = erp.writes(PATH)
    assert post.body["references"] == [
        {
            "reference_doctype": "Sales Invoice",
            "reference_name": "ACC-SINV-2026-00009",
            "allocated_amount": 0.5,
        }
    ]


# REQ-007-D069
def test_allocations_above_the_paid_amount_are_refused(mcp: Session, erp: FakeErpnext) -> None:
    result = create(mcp, paid_amount=100, references=PAID)
    assert result.error
    assert result.text.startswith("references: ")
    assert "119" in result.text
    assert "100" in result.text
    assert erp.writes() == []


def test_a_payment_without_references_checks_no_invoice(mcp: Session, erp: FakeErpnext) -> None:
    result = create(mcp)
    assert not result.error, result.text
    assert erp.lists("/api/resource/Sales Invoice") == []


# The duplicate match (REQ-007-PRS-F006, REQ-001-PRS-F005)


# REQ-007-D074
# REQ-007-D092
def test_a_recorded_bank_reference_is_refused(mcp: Session, erp: FakeErpnext) -> None:
    result = create(mcp, reference_no="TX-4711")
    assert result.error
    assert result.text == BY_REFERENCE.refusal("ACC-PAY-2026-00001")
    assert erp.writes() == []
    [check] = erp.lists(PATH)
    assert check.param("filters") == [
        ["company", "=", COMPANY],
        ["docstatus", "in", [0, 1]],
        ["party_type", "=", "Customer"],
        ["party", "=", "CUST-0001"],
        ["reference_no", "=", "TX-4711"],
    ]
    assert check.param("fields") == ["name"]
    assert check.params["order_by"] == "name asc"


# REQ-007-D073
def test_a_drafts_bank_reference_is_refused(mcp: Session, erp: FakeErpnext) -> None:
    result = create(mcp, reference_no="TX-4800")
    assert result.error
    assert result.text == BY_REFERENCE.refusal(DRAFT)


# REQ-001-D026, REQ-001-D027
def test_a_create_sent_again_is_refused_naming_the_first_draft(
    mcp: Session, erp: FakeErpnext
) -> None:
    first = create(mcp).data
    again = create(mcp)
    assert again.error
    assert again.text == BY_REFERENCE.refusal(first["name"])
    assert len(erp.writes(PATH)) == 1


# REQ-001-D029
@pytest.mark.parametrize(
    "arguments",
    [
        # REQ-007-D075
        {"reference_no": "TX-4712"},  # cancelled
        # REQ-007-D076
        {"reference_no": "TX-4711", "party": "CUST-0002"},  # another party's
    ],
)
def test_a_reference_not_recorded_for_the_party_goes_through(
    mcp: Session, arguments: dict[str, Any]
) -> None:
    result = create(mcp, **arguments)
    assert not result.error, result.text
    assert result.data["warnings"] == []


@pytest.mark.parametrize(
    "other",
    [
        # A supplier may have a customer's name
        # REQ-007-D077
        {"party_type": "Supplier", "payment_type": "Pay"},
        # REQ-007-D078
        {"company": "Other AG"},
    ],
)
def test_a_reference_of_another_party_type_or_company_goes_through(
    mcp: Session, erp: FakeErpnext, other: dict[str, str]
) -> None:
    erp.add("Payment Entry", payment_entry("ACC-PAY-2026-00020", reference_no="TX-4900", **other))
    result = create(mcp, reference_no="TX-4900")
    assert not result.error, result.text
    assert result.data["warnings"] == []


# REQ-001-D030, REQ-001-D031
def test_allow_duplicate_warns(mcp: Session, erp: FakeErpnext) -> None:
    result = create(mcp, reference_no="TX-4711", allow_duplicate=True).data
    assert result["warnings"] == [BY_REFERENCE.warning("ACC-PAY-2026-00001")]
    assert len(erp.comments) == 1


# Warnings (REQ-007-PRS-F007)


# REQ-007-D083
@pytest.mark.parametrize(("allocated", "unallocated"), [(20, 10), (29.5, 0.5)])
def test_a_part_not_allocated_warns(
    mcp: Session, erp: FakeErpnext, allocated: float, unallocated: float
) -> None:
    references = [{"reference_name": INVOICE, "allocated_amount": allocated}]
    result = create(mcp, paid_amount=30, references=references).data
    assert result["unallocated_amount"] == unallocated
    [warning] = result["warnings"]
    assert warning.startswith(f"{unallocated} of the paid amount")
    assert "advance" in warning
    [comment] = erp.comments
    assert comment["reference_doctype"] == "Payment Entry"
    assert f"{unallocated} of the paid amount" in comment["content"]


# REQ-007-D086
def test_a_payment_without_references_doesnt_warn(mcp: Session) -> None:
    result = create(mcp, paid_amount=30).data
    assert result["unallocated_amount"] == 30
    assert result["warnings"] == []


# REQ-007-D087
@pytest.mark.parametrize(
    "party",
    [
        {"party_type": "Customer", "party": "CUST-0001"},  # the bank is paid_to
        {"party_type": "Supplier", "party": "SUPP-0001"},  # the bank is paid_from
    ],
)
def test_two_currencies_warn(mcp: Session, erp: FakeErpnext, party: dict[str, str]) -> None:
    erp.add("Account", account(BANK, account_currency="USD"))
    result = create(mcp, **party).data
    [warning] = result["warnings"]
    assert "The bank account is in USD, the party's account in EUR" in warning
    assert "received_amount" in warning
    assert "exchange rates" in warning
    assert "sent" not in warning
    [comment] = erp.comments
    assert "The bank account is in USD, the party's account in EUR" in comment["content"]


# update_draft_payment_entry


# REQ-001-D016
# REQ-007-D048, REQ-007-D049, REQ-007-D050
def test_an_update_sends_exactly_the_catalogued_body(mcp: Session, erp: FakeErpnext) -> None:
    result = update(
        mcp,
        bank_account="Savings - Example Bank",
        paid_amount=100,
        reference_no="TX-4801",
        reference_date="2026-10-26",
        posting_date="2026-10-28",
        references=[{"reference_name": INVOICE, "allocated_amount": 100}],
    )
    assert not result.error, result.text
    [put] = erp.writes(PATH)
    assert (put.method, put.path) == ("PUT", f"{PATH}/{DRAFT}")
    assert put.body == {
        "bank_account": "Savings - Example Bank",
        "paid_to": "1210 - Savings - EX",
        "paid_to_account_currency": None,
        "paid_to_account_type": None,
        "paid_amount": 100,
        "received_amount": 100,
        "reference_no": "TX-4801",
        "reference_date": "2026-10-26",
        "posting_date": "2026-10-28",
        "references": [
            {
                "reference_doctype": "Sales Invoice",
                "reference_name": INVOICE,
                "allocated_amount": 100,
            }
        ],
        "paid_from": None,
        "paid_from_account_currency": None,
        "paid_from_account_type": None,
        "modified": MODIFIED,
    }


# REQ-007-D048
def test_an_update_of_a_payment_to_a_supplier_sends_its_bank_as_paid_from(
    mcp: Session, erp: FakeErpnext
) -> None:
    erp.docs["Payment Entry"][DRAFT].update(
        payment_type="Pay", party_type="Supplier", party="SUPP-0001", references=[]
    )
    update(mcp, bank_account="Savings - Example Bank")
    [put] = erp.writes(PATH)
    assert put.body == {
        "bank_account": "Savings - Example Bank",
        "paid_from": "1210 - Savings - EX",
        "paid_from_account_currency": None,
        "paid_from_account_type": None,
        "modified": MODIFIED,
    }


@pytest.mark.parametrize(
    "bank",
    [
        # REQ-007-D035
        "Main - Other Bank",  # another company's
        # REQ-007-D037
        "Customer - Their Bank",  # a party's
        # REQ-007-D039
        "Old - Example Bank",  # disabled
    ],
)
def test_an_update_takes_only_an_enabled_bank_account_of_the_company(
    mcp: Session, erp: FakeErpnext, bank: str
) -> None:
    # REQ-007-PRS-F004 holds for the update's bank account as for the create's
    result = update(mcp, bank_account=bank)
    assert result.error
    assert result.text.startswith("bank_account: ")
    assert bank in result.text
    assert erp.writes() == []


# REQ-007-D050, REQ-007-D051
def test_an_empty_list_removes_the_references(mcp: Session, erp: FakeErpnext) -> None:
    result = update(mcp, references=[])
    assert not result.error, result.text
    [put] = erp.writes(PATH)
    assert put.body == {
        "references": [],
        "paid_from": None,
        "paid_from_account_currency": None,
        "paid_from_account_type": None,
        "modified": MODIFIED,
    }
    assert result.data["references"] == []
    assert result.data["paid_from"] == "1400 - Debtors - EX"


# REQ-007-D050, REQ-007-D053
def test_new_references_let_erpnext_set_the_party_account_again(
    mcp: Session, erp: FakeErpnext
) -> None:
    # A company booking advances apart gave the draft its advance account (REQ-007-PRS-F004)
    erp.docs["Payment Entry"][DRAFT].update(
        payment_type="Pay",
        party_type="Supplier",
        party="SUPP-0001",
        paid_to="1610 - Advances Paid - EX",
        paid_from=BANK,
        references=[],
    )
    references = [{"reference_name": BILL, "allocated_amount": 80}]
    result = update(mcp, references=references)
    assert not result.error, result.text
    [put] = erp.writes(PATH)
    assert put.body == {
        "references": [
            {
                "reference_doctype": "Purchase Invoice",
                "reference_name": BILL,
                "allocated_amount": 80,
            }
        ],
        "paid_to": None,
        "paid_to_account_currency": None,
        "paid_to_account_type": None,
        "modified": MODIFIED,
    }
    assert result.data["paid_to"] == "1600 - Creditors - EX"
    assert erp.lists("/api/resource/Sales Invoice") == []


# REQ-007-D060
def test_an_update_checks_the_references_for_the_drafts_party(
    mcp: Session, erp: FakeErpnext
) -> None:
    references = [{"reference_name": "ACC-SINV-2026-00003", "allocated_amount": 10}]
    result = update(mcp, references=references)
    assert result.error
    assert result.text.startswith("references: ")
    assert "ACC-SINV-2026-00003" in result.text
    assert erp.writes() == []


# REQ-007-D089
def test_an_update_of_neither_references_nor_amount_leaves_the_allocations_unchecked(
    mcp: Session, erp: FakeErpnext
) -> None:
    erp.docs["Payment Entry"][DRAFT].update(paid_amount=50.0, received_amount=50.0)
    result = update(mcp, reference_no="TX-6000")
    assert not result.error, result.text


# REQ-007-D071
def test_an_update_lowering_the_amount_below_the_allocations_is_refused(
    mcp: Session, erp: FakeErpnext
) -> None:
    result = update(mcp, paid_amount=70)
    assert result.error
    assert result.text.startswith("paid_amount: ")
    assert "80" in result.text
    assert "70" in result.text
    assert erp.writes() == []


# REQ-007-D072
def test_an_update_lowering_the_amount_with_references_within_it_goes_through(
    mcp: Session, erp: FakeErpnext
) -> None:
    # REQ-007-PRS-F005: the given references replace the draft's 80 as saved in the check
    references = [{"reference_name": INVOICE, "allocated_amount": 50}]
    result = update(mcp, paid_amount=50, references=references)
    assert not result.error, result.text
    [put] = erp.writes(PATH)
    assert put.body == {
        "references": [
            {
                "reference_doctype": "Sales Invoice",
                "reference_name": INVOICE,
                "allocated_amount": 50,
            }
        ],
        "paid_from": None,
        "paid_from_account_currency": None,
        "paid_from_account_type": None,
        "paid_amount": 50,
        "received_amount": 50,
        "modified": MODIFIED,
    }


# REQ-007-D070
def test_references_above_the_drafts_amount_are_refused(mcp: Session, erp: FakeErpnext) -> None:
    result = update(mcp, references=PAID)  # 119 against the draft's 80
    assert result.error
    assert result.text.startswith("references: ")
    assert "119" in result.text
    assert "80" in result.text
    assert erp.writes() == []


@pytest.mark.parametrize(
    ("arguments", "named"),
    [
        ({"party": "CUST-0002"}, "party"),
        ({"party_type": "Supplier"}, "party_type"),
        ({"allow_duplicate": True}, "allow_duplicate"),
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


# REQ-001-D018, REQ-001-D019, REQ-001-D020
# REQ-007-D040, REQ-007-D041, REQ-007-D042, REQ-007-D043, REQ-007-D044, REQ-007-D045, REQ-007-D046
@pytest.mark.parametrize(
    "kind",
    [
        {"payment_type": "Internal Transfer", "party_type": None, "party": None},
        {"payment_type": "Pay"},  # a refund to a customer
        {"payment_type": "Receive", "party_type": "Supplier", "party": "SUPP-0001"},
        {"payment_type": "Receive", "party_type": "Employee", "party": "E-1"},
    ],
    ids=["internal transfer", "to a customer", "from a supplier", "from an employee"],
)
# The refusal comes before the draft's state and `modified` are checked
@pytest.mark.parametrize(
    ("docstatus", "modified"),
    [(0, MODIFIED), (1, MODIFIED), (0, "2026-01-01 00:00:00.000000")],
    ids=["as read", "submitted", "stale"],
)
def test_another_kind_of_payment_is_refused_naming_the_ones_enterich_changes(
    mcp: Session, erp: FakeErpnext, kind: dict[str, Any], docstatus: int, modified: str
) -> None:
    # REQ-001-PRS-F003: the agent can read it, so it learns why it can't change it
    stored = {"docstatus": docstatus, "owner": AGENT, "modified": MODIFIED, **kind}
    erp.add("Payment Entry", payment_entry("ACC-PAY-2026-00012", **stored))
    result = update(mcp, "ACC-PAY-2026-00012", modified, reference_no="X")
    assert result.error
    assert result.text == (
        "name: ACC-PAY-2026-00012 isn't a payment received from a customer or made to a "
        "supplier, the only kind Enterich changes; a person changes it in ERPNext."
    )
    assert erp.writes() == []


# REQ-001-D013, REQ-001-D021, REQ-001-D047
# REQ-007-D047
@pytest.mark.parametrize("payment_type", ["Receive", "Pay"])  # one Enterich changes, one not
def test_another_companys_payment_entry_answers_as_unknown(
    mcp: Session, erp: FakeErpnext, payment_type: str
) -> None:
    stored = {"docstatus": 0, "owner": AGENT, "payment_type": payment_type}
    erp.add("Payment Entry", payment_entry("ACC-PAY-2026-00012", company="Other AG", **stored))
    result = update(mcp, "ACC-PAY-2026-00012", "2026-01-01 00:00:00.000000", reference_no="X")
    unknown = update(mcp, "ACC-PAY-2026-09999", reference_no="X")
    assert result.error
    assert result.text.startswith("name: ")
    assert result.text.replace("00012", "") == unknown.text.replace("09999", "")
    assert erp.writes() == []


# REQ-001-D014
def test_a_draft_another_user_created_isnt_updated(mcp: Session, erp: FakeErpnext) -> None:
    erp.docs["Payment Entry"][DRAFT]["owner"] = "bookkeeper@example.com"
    result = update(mcp, reference_no="TX-4801")
    assert result.error
    assert "created by another user" in result.text
    assert erp.writes() == []


# REQ-001-D023, REQ-001-D024
def test_a_stale_update_changes_nothing(mcp: Session, erp: FakeErpnext) -> None:
    result = update(mcp, modified="2026-10-28 10:00:00.000000", reference_no="TX-4801")
    assert result.error
    assert "changed" in result.text
    assert erp.writes() == []


@pytest.mark.parametrize("kind", ["create", "update"])
def test_a_written_payment_whose_result_fails_keeps_its_duplicate_warning(
    mcp: Session, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    # REQ-001-PRS-F015: the match, known before the write, still reaches the agent
    failing_after_the_write(monkeypatch)
    if kind == "create":
        result = create(mcp, reference_no="TX-4711", allow_duplicate=True)
    else:
        result = update(mcp, reference_no="TX-4711")
    assert result.data["warnings"] == [BY_REFERENCE.warning("ACC-PAY-2026-00001"), FAILED_RESULT]


# REQ-007-D080
def test_an_update_to_a_recorded_bank_reference_warns(mcp: Session, erp: FakeErpnext) -> None:
    result = update(mcp, reference_no="TX-4711").data
    assert result["warnings"] == [BY_REFERENCE.warning("ACC-PAY-2026-00001")]
    [check] = erp.lists(PATH)
    assert check.param("filters") == [
        ["company", "=", COMPANY],
        ["docstatus", "in", [0, 1]],
        ["party_type", "=", "Customer"],
        ["party", "=", "CUST-0001"],
        ["reference_no", "=", "TX-4711"],
        ["name", "!=", DRAFT],
    ]
    [comment] = erp.comments
    assert comment["reference_name"] == DRAFT
    assert "ACC-PAY-2026-00001" in comment["content"]


# REQ-007-D079
def test_an_update_to_a_drafts_bank_reference_warns(mcp: Session, erp: FakeErpnext) -> None:
    other = payment_entry("ACC-PAY-2026-00011", reference_no="TX-4801", docstatus=0)
    erp.add("Payment Entry", other)
    result = update(mcp, reference_no="TX-4801").data
    assert result["warnings"] == [BY_REFERENCE.warning("ACC-PAY-2026-00011")]
    [comment] = erp.comments
    assert comment["reference_name"] == DRAFT
    assert "ACC-PAY-2026-00011" in comment["content"]


# REQ-007-D081
def test_an_update_to_a_cancelled_payments_reference_doesnt_warn(mcp: Session) -> None:
    result = update(mcp, reference_no="TX-4712").data
    assert result["warnings"] == []


# REQ-007-D082
def test_the_drafts_own_reference_doesnt_warn(mcp: Session) -> None:
    result = update(mcp, reference_no="TX-4800").data
    assert result["warnings"] == []


# REQ-007-D084
def test_an_update_warns_of_a_part_not_allocated(mcp: Session, erp: FakeErpnext) -> None:
    result = update(mcp, paid_amount=100).data  # 80 allocated
    [warning] = result["warnings"]
    assert warning.startswith("20 of the paid amount")
    [comment] = erp.comments
    assert (comment["reference_name"], "20 of the paid" in comment["content"]) == (DRAFT, True)


def test_an_update_of_a_large_draft_cuts_its_references(mcp: Session, erp: FakeErpnext) -> None:
    """REQ-001-PRS-NF003: an update's result cuts its child tables as a get does."""
    [row] = erp.docs["Payment Entry"][DRAFT]["references"]
    erp.docs["Payment Entry"][DRAFT]["references"] = [row] * 101
    result = update(mcp, reference_no="TX-4801").data
    assert len(result["references"]) == 100
    assert result["truncated"] == ["references"]
    assert len(erp.docs["Payment Entry"][DRAFT]["references"]) == 101


# REQ-007-D088
def test_an_update_warns_of_two_currencies(mcp: Session, erp: FakeErpnext) -> None:
    erp.add("Account", account(BANK, account_currency="USD"))
    result = update(mcp, reference_no="TX-4801").data
    [warning] = result["warnings"]
    assert "The bank account is in USD, the party's account in EUR" in warning
    [comment] = erp.comments
    assert "The bank account is in USD, the party's account in EUR" in comment["content"]


# Drafts per hour (REQ-001-PRS-F019)


# REQ-001-D153
def test_the_limit_counts_payment_entries_on_their_own(limited: Session, erp: FakeErpnext) -> None:
    for number in range(DRAFTS_PER_HOUR):
        name = f"ACC-SINV-2026-{30 + number:05d}"
        erp.add("Sales Invoice", sales_invoice(name, creation="2026-10-29 01:30:00.000000"))
    assert not create(limited).error
    for number in range(DRAFTS_PER_HOUR - 1):
        name = f"ACC-PAY-2026-{30 + number:05d}"
        doc = payment_entry(name, owner=AGENT, creation="2026-10-29 01:30:00.000000")
        erp.add("Payment Entry", doc)
    result = create(limited, reference_no="TX-5001")
    assert result.error
    assert result.text.startswith(
        f"The agent user created {DRAFTS_PER_HOUR} payment entries in the last hour, "
    )
