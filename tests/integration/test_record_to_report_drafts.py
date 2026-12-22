"""Journal entry drafts (REQ-006-PRS-F005, REQ-006-PRS-F006, REQ-006-PRS-F007,
REQ-006-PRS-F008). REQ-001's draft rules are tested through the sales drafts; these tests
show the journal entry's bodies, its rules before ERPNext, its duplicate match, its
rounding warning, and that the limit of drafts per hour counts journal entries
(REQ-001-PRS-F019)."""

from typing import Any

import pytest

from tests.fakes.erpnext import (
    AGENT,
    COMPANY,
    FakeErpnext,
    account,
    customer,
    journal_entry,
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

PATH = "/api/resource/Journal Entry"
DRAFT = "ACC-JV-2026-00010"
MODIFIED = "2026-10-28 11:00:00.000000"
BY_ROWS = Duplicate("draft", "posting date and rows")
RENT = "6310 - Rent - EX"
BANK = "1200 - Bank - EX"
DEBTORS = "1400 - Debtors - EX"
PAY_RENT = [{"account": RENT, "debit": 800}, {"account": BANK, "credit": 800}]


@pytest.fixture
def erp(erpnext: FakeErpnext) -> FakeErpnext:
    erpnext.add("Account", account(RENT, root_type="Expense", account_type="Expense Account"))
    erpnext.add("Account", account(BANK))
    erpnext.add("Account", account(DEBTORS, account_type="Receivable"))
    erpnext.add("Account", account("1210 - USD Bank - EX", account_currency="USD"))
    erpnext.add("Customer", customer("CUST-0001"))
    erpnext.add("Journal Entry", journal_entry("ACC-JV-2026-00001"))
    erpnext.add(
        "Journal Entry",
        journal_entry(
            DRAFT,
            docstatus=0,
            owner=AGENT,
            posting_date=TODAY,
            modified=MODIFIED,
            cheque_no=None,
            cheque_date=None,
        ),
    )
    return erpnext


def create(mcp: Session, **arguments: Any) -> Result:
    return mcp.call("create_draft_journal_entry", {"accounts": PAY_RENT, **arguments})


def update(mcp: Session, name: str = DRAFT, modified: str = MODIFIED, **arguments: Any) -> Result:
    return mcp.call("update_draft_journal_entry", {"name": name, "modified": modified, **arguments})


# create_draft_journal_entry (REQ-006-PRS-F005)


# REQ-001-D004, REQ-001-D044
# REQ-006-D054
def test_a_create_sends_exactly_the_catalogued_body(mcp: Session, erp: FakeErpnext) -> None:
    rows = [
        {
            "account": BANK,
            "debit": 119,
            "cost_center": "Main - EX",
            "user_remark": "Transfer of 2 Nov",
        },
        {
            "account": DEBTORS,
            "credit": 119,
            "party_type": "Customer",
            "party": "CUST-0001",
            "reference_type": "Sales Invoice",
            "reference_name": "ACC-SINV-2026-00001",
        },
    ]
    result = create(
        mcp,
        posting_date="2026-11-02",
        cheque_no="TX-4711",
        cheque_date="2026-11-02",
        user_remark="Payment of ACC-SINV-2026-00001",
        accounts=rows,
    )
    assert not result.error, result.text
    [post] = erp.writes(PATH)
    assert (post.method, post.path) == ("POST", PATH)
    assert post.body == {
        "posting_date": "2026-11-02",
        "cheque_no": "TX-4711",
        "cheque_date": "2026-11-02",
        "user_remark": "Payment of ACC-SINV-2026-00001",
        "accounts": [
            {
                "account": BANK,
                "debit_in_account_currency": 119,
                "cost_center": "Main - EX",
                "user_remark": "Transfer of 2 Nov",
            },
            {
                "account": DEBTORS,
                "credit_in_account_currency": 119,
                "party_type": "Customer",
                "party": "CUST-0001",
                "reference_type": "Sales Invoice",
                "reference_name": "ACC-SINV-2026-00001",
            },
        ],
        "voucher_type": "Journal Entry",
        "multi_currency": 0,
        "company": COMPANY,
        "docstatus": 0,
    }


# REQ-006-D054, REQ-006-D056
def test_a_create_without_a_posting_date_sends_today(mcp: Session, erp: FakeErpnext) -> None:
    result = create(mcp)
    assert not result.error, result.text
    [post] = erp.writes(PATH)
    assert post.body == {
        "posting_date": TODAY,
        "accounts": [
            {"account": RENT, "debit_in_account_currency": 800},
            {"account": BANK, "credit_in_account_currency": 800},
        ],
        "voucher_type": "Journal Entry",
        "multi_currency": 0,
        "company": COMPANY,
        "docstatus": 0,
    }


# REQ-001-D010
# REQ-006-D094
# REQ-006-D101
def test_a_create_returns_the_draft(mcp: Session, erp: FakeErpnext) -> None:
    result = create(mcp).data
    name = result["name"]
    assert name.startswith("ACC-JV-")
    assert result == {
        "name": name,
        "modified": erp.docs["Journal Entry"][name]["modified"],
        "docstatus": 0,
        "company": COMPANY,
        "posting_date": TODAY,
        "total_debit": 800,
        "total_credit": 800,
        "row_count": 2,
        "url": f"https://erp.example.com/desk/journal-entry/{name}",
        "warnings": [],
        "truncated": [],
        "outside_text": {},
    }


def test_the_create_says_how_to_retry(mcp: Session) -> None:
    tools = {t["name"]: t for t in mcp.tools()}
    description = tools["create_draft_journal_entry"]["description"]
    assert "`list_journal_entries` with `state` draft" in description


# The rules before ERPNext (REQ-006-PRS-F006)


ONE_SIDE = "accounts.0: Value error, give exactly one of debit and credit, above 0"
PARTY = "accounts.0: Value error, party_type and party come together"
REFERENCE = "accounts.0: Value error, reference_type and reference_name come together"


@pytest.mark.parametrize(
    ("arguments", "says"),
    [
        # REQ-006-D065
        ({"accounts": [{"account": RENT, "debit": 1, "credit": 1}, PAY_RENT[1]]}, ONE_SIDE),
        # REQ-006-D066
        ({"accounts": [{"account": RENT}, PAY_RENT[1]]}, ONE_SIDE),
        # REQ-006-D067
        ({"accounts": [{"account": RENT, "debit": 0}, PAY_RENT[1]]}, ONE_SIDE),
        # REQ-006-D068
        (
            {"accounts": [{"account": RENT, "debit": 799.99}, PAY_RENT[1]]},
            "accounts: Value error, the debits (799.99) and the credits (800) must be equal",
        ),
        # REQ-006-D070
        ({"accounts": [{**PAY_RENT[0], "party": "CUST-0001"}, PAY_RENT[1]]}, PARTY),
        # REQ-006-D071
        ({"accounts": [{**PAY_RENT[0], "party_type": "Customer"}, PAY_RENT[1]]}, PARTY),
        # REQ-006-D072
        ({"accounts": [{**PAY_RENT[0], "reference_name": "X"}, PAY_RENT[1]]}, REFERENCE),
        # REQ-006-D073
        (
            {"accounts": [{**PAY_RENT[0], "reference_type": "Sales Invoice"}, PAY_RENT[1]]},
            REFERENCE,
        ),
        (
            {"accounts": [{**PAY_RENT[0], "party_type": "Employee", "party": "E"}, PAY_RENT[1]]},
            "accounts.0.party_type: ",
        ),
        ({"accounts": [{**PAY_RENT[0], "debit": 800.0001}, PAY_RENT[1]]}, "accounts.0.debit: "),
        ({"accounts": PAY_RENT[:1]}, "accounts: List should have at least 2 items"),
        ({"accounts": PAY_RENT * 11}, "accounts: List should have at most 20 items"),
        # REQ-006-D074
        ({"cheque_no": "TX-1"}, "cheque_date: a reference number (cheque_no) needs its date"),
        # REQ-006-D075
        (
            {"cheque_date": "2026-11-02"},
            "cheque_no: a reference date (cheque_date) needs its number",
        ),
        ({"voucher_type": "Bank Entry"}, "voucher_type: Extra inputs are not permitted"),
        (
            {"accounts": [{**PAY_RENT[0], "debit_in_account_currency": 800}, PAY_RENT[1]]},
            "accounts.0.debit_in_account_currency: Extra inputs are not permitted",
        ),
    ],
)
def test_a_broken_rule_is_refused_before_erpnext(
    mcp: Session, erp: FakeErpnext, arguments: dict[str, Any], says: str
) -> None:
    result = create(mcp, **arguments)
    assert result.error
    assert says in result.text
    assert erp.received == []


# REQ-001-D088
# REQ-006-D069
def test_debits_and_credits_balance_as_exact_decimals(mcp: Session) -> None:
    # As floats, 0.1 + 0.2 isn't 0.3.
    rows = [
        {"account": RENT, "debit": 0.1},
        {"account": RENT, "debit": 0.2},
        {"account": BANK, "credit": 0.3},
    ]
    result = create(mcp, accounts=rows)
    assert not result.error, result.text


@pytest.mark.parametrize(
    ("rows", "says"),
    [
        (
            [{"account": "1210 - USD Bank - EX", "debit": 800}, PAY_RENT[1]],
            "Multi Currency",
        ),
        ([{"account": DEBTORS, "debit": 800}, PAY_RENT[1]], "Party Type and Party is required"),
    ],
)
def test_erpnexts_refusals_reach_the_agent(
    mcp: Session, rows: list[dict[str, Any]], says: str
) -> None:
    result = create(mcp, accounts=rows)
    assert result.error
    assert says in result.text


# Duplicates (REQ-006-PRS-F007)


# REQ-006-D102
def test_the_duplicate_check_sends_exactly_the_catalogued_call(
    mcp: Session, erp: FakeErpnext
) -> None:
    create(mcp, posting_date="2026-11-02")
    [check] = erp.lists(PATH)
    assert check.param("fields") == [
        "name",
        "accounts.account",
        "accounts.debit_in_account_currency",
        "accounts.credit_in_account_currency",
    ]
    assert check.param("filters") == [
        ["company", "=", COMPANY],
        ["docstatus", "=", 0],
        ["posting_date", "=", "2026-11-02"],
    ]
    assert check.params["order_by"] == "name asc"


# REQ-006-D083
def test_a_create_with_the_drafts_rows_is_refused_naming_it(mcp: Session, erp: FakeErpnext) -> None:
    # The fixture draft: rent 500 against the bank, today; given in another order.
    rows = [{"account": BANK, "credit": 500}, {"account": RENT, "debit": 500}]
    result = create(mcp, accounts=rows)
    assert result.error
    assert result.text == BY_ROWS.refusal(DRAFT)
    assert erp.writes() == []


# REQ-006-D090
def test_an_account_in_another_case_still_matches(mcp: Session, erp: FakeErpnext) -> None:
    # REQ-001-PRS-F027: the draft's rows hold the accounts as stored
    rows = [{"account": RENT.lower(), "debit": 500}, {"account": BANK.upper(), "credit": 500}]
    result = create(mcp, accounts=rows)
    assert result.error
    assert result.text == BY_ROWS.refusal(DRAFT)
    assert erp.writes() == []


# REQ-006-D091
def test_an_account_without_its_accents_still_matches(mcp: Session, erp: FakeErpnext) -> None:
    # REQ-001-PRS-F027: ERPNext finds the account, whose stored name has the accent
    cash, plain = "1000 - Kassé - EX", "1000 - Kasse - EX"
    erp.add("Account", account(cash, account_type="Cash"))
    first = create(mcp, accounts=[PAY_RENT[0], {"account": cash, "credit": 800}]).data
    again = create(mcp, accounts=[PAY_RENT[0], {"account": plain, "credit": 800}])
    assert again.error
    assert again.text == BY_ROWS.refusal(first["name"])
    assert len(erp.writes(PATH)) == 1


# REQ-006-D084, REQ-006-D085
@pytest.mark.parametrize("other", [{"docstatus": 1}, {"docstatus": 0, "company": "Other AG"}])
def test_a_submitted_entry_or_another_companys_draft_isnt_a_duplicate(
    mcp: Session, erp: FakeErpnext, other: dict[str, Any]
) -> None:
    erp.docs["Journal Entry"].pop(DRAFT)
    erp.add("Journal Entry", journal_entry("ACC-JV-2026-00012", posting_date=TODAY, **other))
    rows = [{"account": RENT, "debit": 500}, {"account": BANK, "credit": 500}]
    result = create(mcp, accounts=rows)
    assert not result.error, result.text
    assert result.data["warnings"] == []


# REQ-001-D033, REQ-001-D034
def test_a_duplicate_check_that_reads_its_bound_warns(
    mcp: Session, erp: FakeErpnext, monkeypatch: pytest.MonkeyPatch
) -> None:
    # REQ-001-PRS-F005: the fixture draft fills the check's bound; a match beyond it is missed
    bounded(monkeypatch, 2)
    rows = [{"account": RENT, "debit": 501}, {"account": BANK, "credit": 501}]
    result = create(mcp, accounts=rows)
    assert not result.error, result.text
    assert result.data["warnings"] == [capped(2)]
    [comment] = erp.comments
    assert capped(2) in comment["content"]


# REQ-001-D035
def test_a_draft_cut_off_at_the_bound_does_not_match(
    mcp: Session, erp: FakeErpnext, monkeypatch: pytest.MonkeyPatch
) -> None:
    # REQ-001-PRS-F005: the bound takes the fixture draft's two rows and the next draft's first two
    first = [{"account": RENT, "debit": 501}, {"account": BANK, "credit": 501}]
    create(mcp, accounts=[*first, {"account": RENT, "debit": 1}, {"account": BANK, "credit": 1}])
    bounded(monkeypatch, 4)
    result = create(mcp, accounts=first)
    assert not result.error, result.text
    assert result.data["warnings"] == [capped(4)]


# REQ-001-D029
# REQ-006-D086, REQ-006-D087
@pytest.mark.parametrize(
    "arguments",
    [
        {"accounts": [{"account": RENT, "debit": 501}, {"account": BANK, "credit": 501}]},
        {
            "accounts": [
                {"account": RENT, "debit": 500},
                {
                    "account": DEBTORS,
                    "credit": 500,
                    "party_type": "Customer",
                    "party": "CUST-0001",
                },
            ]
        },
        {
            "accounts": [{"account": RENT, "debit": 500}, {"account": BANK, "credit": 500}],
            "posting_date": "2026-11-02",
        },
    ],
)
def test_a_create_differing_in_a_row_or_the_date_goes_through(
    mcp: Session, arguments: dict[str, Any]
) -> None:
    result = create(mcp, **arguments)
    assert not result.error, result.text
    assert result.data["warnings"] == []


# REQ-001-D026, REQ-001-D027
# REQ-006-D088
def test_a_repeated_create_with_cents_matches(mcp: Session, erp: FakeErpnext) -> None:
    rows = [{"account": RENT, "debit": 100.25}, {"account": BANK, "credit": 100.25}]
    first = create(mcp, accounts=rows).data
    again = create(mcp, accounts=rows)
    assert again.error
    assert again.text == BY_ROWS.refusal(first["name"])
    assert len(erp.writes(PATH)) == 1


# REQ-006-D089
@pytest.mark.parametrize("side", ["debit", "credit"])
def test_an_amount_of_three_decimal_places_is_refused(
    mcp: Session, erp: FakeErpnext, side: str
) -> None:
    # REQ-001's common inputs: ERPNext rounds each row, so 100.004 would save as 100.0
    other = "credit" if side == "debit" else "debit"
    rows = [{"account": RENT, side: 100.004}, {"account": BANK, other: 100.004}]
    result = create(mcp, accounts=rows)
    assert result.error
    assert f"accounts.0.{side}" in result.text
    assert erp.received == []


# REQ-001-D030, REQ-001-D031
def test_allow_duplicate_creates_and_says_so(mcp: Session, erp: FakeErpnext) -> None:
    rows = [{"account": RENT, "debit": 500}, {"account": BANK, "credit": 500}]
    result = create(mcp, accounts=rows, allow_duplicate=True).data
    assert result["warnings"] == [BY_ROWS.warning(DRAFT)]
    [comment] = erp.comments
    assert comment["reference_doctype"] == "Journal Entry"


def test_a_written_journal_entry_whose_result_fails_keeps_its_duplicate_warning(
    mcp: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    # REQ-001-PRS-F015: the match, known before the write, still reaches the agent
    failing_after_the_write(monkeypatch)
    rows = [{"account": RENT, "debit": 500}, {"account": BANK, "credit": 500}]
    result = create(mcp, accounts=rows, allow_duplicate=True)
    assert result.data["warnings"] == [BY_ROWS.warning(DRAFT), FAILED_RESULT]


# Rounding (REQ-006-PRS-F008)


# In a currency without decimal places, as the yen, each row is rounded to whole units
ROUNDED_APART = [
    {"account": RENT, "debit": 10.4},
    {"account": RENT, "debit": 5.4},
    {"account": BANK, "credit": 15.8},
]


# REQ-006-D092
def test_totals_erpnext_rounded_apart_warn(mcp: Session, erp: FakeErpnext) -> None:
    erp.currency_precision = 0
    result = create(mcp, accounts=ROUNDED_APART).data
    assert (result["total_debit"], result["total_credit"]) == (15.0, 16.0)
    assert result["warnings"] == [
        "ERPNext rounded the rows to the currency's precision and saved a total debit of 15 "
        "against a total credit of 16; adjust the rows so that they balance, or ERPNext "
        "refuses to submit the entry."
    ]
    [comment] = erp.comments
    assert "total debit of 15 against a total credit of 16;" in comment["content"]


# update_draft_journal_entry


# REQ-001-D016
# REQ-006-D055
def test_an_update_sends_exactly_the_catalogued_body(mcp: Session, erp: FakeErpnext) -> None:
    rows = [
        {"account": RENT, "debit": 650, "cost_center": "Main - EX"},
        {"account": BANK, "credit": 650},
    ]
    result = update(
        mcp,
        posting_date="2026-11-02",
        cheque_no="TX-4712",
        cheque_date="2026-11-01",
        user_remark="Rent November",
        accounts=rows,
    )
    assert not result.error, result.text
    [put] = erp.writes(PATH)
    assert (put.method, put.path) == ("PUT", f"{PATH}/{DRAFT}")
    assert put.body == {
        "posting_date": "2026-11-02",
        "cheque_no": "TX-4712",
        "cheque_date": "2026-11-01",
        "user_remark": "Rent November",
        "accounts": [
            {"account": RENT, "debit_in_account_currency": 650, "cost_center": "Main - EX"},
            {"account": BANK, "credit_in_account_currency": 650},
        ],
        "modified": MODIFIED,
    }


# REQ-006-D078
def test_clearing_the_reference_clears_its_date(mcp: Session, erp: FakeErpnext) -> None:
    dated = update(mcp, cheque_no="TX-1", cheque_date="2026-10-28").data
    result = update(mcp, modified=dated["modified"], cheque_no="", user_remark="")
    assert not result.error, result.text
    put = erp.writes(PATH)[-1]
    assert put.body == {
        "cheque_no": "",
        "cheque_date": None,
        "user_remark": "",
        "modified": dated["modified"],
    }


# REQ-006-D079
def test_a_date_for_a_draft_with_a_reference_goes_through(mcp: Session, erp: FakeErpnext) -> None:
    dated = update(mcp, cheque_no="TX-1", cheque_date="2026-10-28").data
    result = update(mcp, modified=dated["modified"], cheque_date="2026-10-27")
    assert not result.error, result.text
    put = erp.writes(PATH)[-1]
    assert put.body == {"cheque_date": "2026-10-27", "modified": dated["modified"]}


@pytest.mark.parametrize(
    ("arguments", "says"),
    [
        # REQ-006-D080
        ({"cheque_date": "2026-10-27"}, "cheque_no: a reference date (cheque_date) needs its"),
        # REQ-006-D096
        (
            {"cheque_no": "", "cheque_date": "2026-10-27"},
            "cheque_no: a reference date (cheque_date) needs its number",
        ),
        # REQ-006-D077
        ({"cheque_no": "TX-2"}, "cheque_date: a reference number (cheque_no) needs its date"),
        # REQ-006-D076
        (
            {"accounts": [{"account": RENT, "debit": 1}, {"account": BANK, "credit": 2}]},
            "accounts: Value error, the debits (1) and the credits (2) must be equal",
        ),
        ({"cheque_date": ""}, "cheque_date: "),
        ({"accounts": []}, "accounts: List should have at least 2 items"),
        ({}, "give at least one of posting_date, cheque_no, cheque_date, user_remark, accounts"),
    ],
)
def test_an_update_breaking_a_rule_is_refused_before_a_write(
    mcp: Session, erp: FakeErpnext, arguments: dict[str, Any], says: str
) -> None:
    result = update(mcp, **arguments)
    assert result.error
    assert says in result.text
    assert erp.writes() == []


# REQ-006-D100
@pytest.mark.parametrize(
    ("row", "says"),
    [
        ({"account": RENT, "debit": 1, "credit": 1}, ONE_SIDE),
        ({"account": RENT}, ONE_SIDE),
        ({"account": RENT, "debit": 0}, ONE_SIDE),
        ({**PAY_RENT[0], "party": "CUST-0001"}, PARTY),
        ({**PAY_RENT[0], "party_type": "Customer"}, PARTY),
        ({**PAY_RENT[0], "reference_name": "X"}, REFERENCE),
        ({**PAY_RENT[0], "reference_type": "Sales Invoice"}, REFERENCE),
    ],
)
def test_an_updates_row_breaking_a_rule_reaches_no_erpnext(
    mcp: Session, erp: FakeErpnext, row: dict[str, Any], says: str
) -> None:
    result = update(mcp, accounts=[row, PAY_RENT[1]])
    assert result.error
    assert says in result.text
    assert erp.received == []


# REQ-006-D076
def test_an_update_with_unbalanced_rows_reaches_no_erpnext(mcp: Session, erp: FakeErpnext) -> None:
    result = update(mcp, accounts=[{"account": RENT, "debit": 1}, {"account": BANK, "credit": 2}])
    assert "the debits (1) and the credits (2) must be equal" in result.text
    assert erp.received == []


# REQ-006-D081
def test_an_update_without_rows_needs_the_drafts_rows_to_balance(
    mcp: Session, erp: FakeErpnext
) -> None:
    # A person saved it unbalanced; ERPNext checks the balance only on submit.
    erp.docs["Journal Entry"][DRAFT].update(total_debit=500.0, total_credit=499.5)
    result = update(mcp, user_remark="Changed")
    assert result.error
    assert result.text == (
        "accounts: the draft's rows don't balance (total debit 500 against total credit "
        "499.5); give the rows."
    )
    assert erp.writes() == []
    rows = [{"account": RENT, "debit": 500}, {"account": BANK, "credit": 500}]
    assert not update(mcp, accounts=rows).error


# REQ-006-D082
def test_a_drafts_date_without_a_number_says_how_to_clear_it(
    mcp: Session, erp: FakeErpnext
) -> None:
    erp.docs["Journal Entry"][DRAFT]["cheque_date"] = "2026-10-20"
    result = update(mcp, user_remark="Changed")
    assert result.error
    assert result.text == (
        "cheque_no: the draft has a reference date (2026-10-20) without a reference number; "
        "give cheque_no, or an empty cheque_no to clear the date."
    )
    assert erp.writes() == []
    assert not update(mcp, cheque_no="").error


# REQ-001-D018, REQ-001-D019, REQ-001-D020
# REQ-006-D057, REQ-006-D058, REQ-006-D059, REQ-006-D060, REQ-006-D061, REQ-006-D062
@pytest.mark.parametrize(
    ("docstatus", "modified"),
    [(0, MODIFIED), (1, MODIFIED), (0, "2026-01-01 00:00:00.000000")],
    ids=["as read", "submitted", "stale"],
)
@pytest.mark.parametrize("voucher_type", ["Bank Entry", "Opening Entry"])
def test_another_voucher_type_is_refused_naming_the_one_enterich_changes(
    mcp: Session, erp: FakeErpnext, voucher_type: str, docstatus: int, modified: str
) -> None:
    # REQ-001-PRS-F003: the agent can read it, so it learns why it can't change it
    stored = {"voucher_type": voucher_type, "docstatus": docstatus, "modified": MODIFIED}
    erp.add("Journal Entry", journal_entry("ACC-JV-2026-00012", owner=AGENT, **stored))
    # The refusal comes before the draft's state and `modified` are checked
    result = update(mcp, "ACC-JV-2026-00012", modified, user_remark="X")
    assert result.error
    assert result.text == (
        "name: ACC-JV-2026-00012 isn't a journal entry of voucher type Journal Entry, the only "
        "kind Enterich changes; a person changes it in ERPNext."
    )
    assert erp.writes() == []


# REQ-001-D013, REQ-001-D021, REQ-001-D047
# REQ-006-D063
@pytest.mark.parametrize("docstatus", [0, 1])
@pytest.mark.parametrize("voucher_type", ["Journal Entry", "Bank Entry"])
def test_another_companys_journal_entry_answers_as_unknown(
    mcp: Session, erp: FakeErpnext, docstatus: int, voucher_type: str
) -> None:
    other = journal_entry(
        "ACC-JV-2026-00012", docstatus=docstatus, company="Other AG", voucher_type=voucher_type
    )
    erp.add("Journal Entry", other)
    result = update(mcp, "ACC-JV-2026-00012", "2026-01-01 00:00:00.000000", user_remark="X")
    unknown = update(mcp, "ACC-JV-2026-09999", user_remark="X")
    assert result.error
    assert result.text.startswith("name: ")
    assert result.text.replace("00012", "") == unknown.text.replace("09999", "")
    assert erp.writes() == []


# REQ-006-D064
def test_a_multi_currency_draft_isnt_changed(mcp: Session, erp: FakeErpnext) -> None:
    erp.docs["Journal Entry"][DRAFT]["multi_currency"] = 1
    result = update(mcp, user_remark="Changed")
    assert result.error
    assert result.text == (
        f"name: {DRAFT} has accounts in several currencies; Enterich changes only journal "
        "entries in the company's currency."
    )
    assert erp.writes() == []


# REQ-001-D014
def test_a_draft_another_user_created_isnt_updated(mcp: Session, erp: FakeErpnext) -> None:
    erp.docs["Journal Entry"][DRAFT]["owner"] = "bookkeeper@example.com"
    result = update(mcp, user_remark="Changed")
    assert (result.error, result.text) == (
        True,
        f"name: {DRAFT} was created by another user; only drafts the agent user created can "
        "be updated.",
    )
    assert erp.writes() == []


def test_only_drafts_can_be_updated(mcp: Session, erp: FakeErpnext) -> None:
    stored = erp.docs["Journal Entry"]["ACC-JV-2026-00001"]
    result = update(mcp, "ACC-JV-2026-00001", stored["modified"], user_remark="Changed")
    assert result.error
    assert "submitted" in result.text
    assert erp.writes() == []


# REQ-001-D023, REQ-001-D024
def test_a_stale_update_changes_nothing(mcp: Session, erp: FakeErpnext) -> None:
    result = update(mcp, modified="2026-10-28 10:00:00.000000", user_remark="Changed")
    assert result.error
    assert "changed" in result.text
    assert erp.writes() == []


# REQ-006-D093
def test_an_update_warns_where_totals_were_rounded_apart(mcp: Session, erp: FakeErpnext) -> None:
    erp.currency_precision = 0
    result = update(mcp, accounts=ROUNDED_APART).data
    [warning] = result["warnings"]
    assert "total debit of 15 against a total credit of 16;" in warning
    [comment] = erp.comments
    assert comment["reference_name"] == DRAFT
    assert "total debit of 15 against a total credit of 16;" in comment["content"]


# REQ-006-D095
@pytest.mark.parametrize(
    "arguments",
    [
        {"accounts": [{"account": RENT, "debit": 650}, {"account": BANK, "credit": 650}]},
        {"user_remark": "Rent November"},
    ],
)
def test_an_update_with_equal_totals_warns_nothing(
    mcp: Session, erp: FakeErpnext, arguments: dict[str, Any]
) -> None:
    result = update(mcp, **arguments)
    assert not result.error, result.text
    assert result.data["warnings"] == []
    assert [c["content"].count("<br>") for c in erp.comments] == [0]


def test_a_draft_without_rows_matches_nothing(mcp: Session, erp: FakeErpnext) -> None:
    empty = journal_entry("ACC-JV-2026-00012", docstatus=0, posting_date=TODAY, accounts=[])
    erp.add("Journal Entry", empty)
    result = create(mcp)
    assert not result.error, result.text
    assert result.data["warnings"] == []


# Drafts per hour (REQ-001-PRS-F019)


def test_the_limit_counts_journal_entries(limited: Session, erp: FakeErpnext) -> None:
    for number in range(DRAFTS_PER_HOUR):
        name = f"ACC-JV-2026-{30 + number:05d}"
        doc = journal_entry(name, owner=AGENT, creation="2026-10-29 01:30:00.000000")
        erp.add("Journal Entry", doc)
    result = create(limited)
    assert result.error
    assert result.text.startswith(
        f"The agent user created {DRAFTS_PER_HOUR} journal entries in the last hour, "
    )
    assert erp.writes() == []
