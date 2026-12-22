"""The ceiling: what ERPNext's role allows the agent user's key, called directly as anyone
holding the key could, not through Enterich (REQ-001-URS-F003, ADR-001).

The role refuses submit, cancel and delete, any change to a submitted document, and with
write only if creator any change to a draft a person created. Two doors stay open, as
REQ-001-URS-F003 says: the agent user's own draft is discarded with write alone, and a
cancelled document is amended with create alone. Only Enterich's fixed operations close
them (REQ-001-PRS-F006).

The drafts here use quantities and amounts from 31 up, which test_drafts.py doesn't use,
so none is a duplicate there."""

import json
from collections.abc import Callable
from typing import Any

import httpx2
import pytest

from tests.e2e.seed import CAPITAL, COMPANY, DRAFTED, Seed, remove, site_today
from tests.e2e.site import Site

# Inserts a draft of the DocType with the amount as the agent user
Draft = Callable[[str, int], dict[str, Any]]


def draft_body(seeded: Seed, doctype: str, amount: int) -> dict[str, Any]:
    """A draft the agent user may insert: it holds create and write."""
    items = [{"item_code": seeded.item, "qty": amount, "rate": 1}]
    if doctype == "Sales Invoice":
        return {"customer": seeded.customer, "items": items}
    if doctype == "Purchase Invoice":
        return {"supplier": seeded.supplier, "items": items}
    if doctype == "Payment Entry":
        return {
            "payment_type": "Receive",
            "party_type": "Customer",
            "party": seeded.customer,
            "paid_to": seeded.bank_ledger,
            "bank_account": seeded.bank_account,
            "paid_amount": amount,
            "received_amount": amount,
            "reference_no": f"CEILING-{amount}",
            "reference_date": site_today().isoformat(),
            "posting_date": site_today().isoformat(),
        }
    return {
        "voucher_type": "Journal Entry",
        "posting_date": site_today().isoformat(),
        "accounts": [
            {"account": seeded.bank_ledger, "debit_in_account_currency": amount},
            {"account": CAPITAL, "credit_in_account_currency": amount},
        ],
    }


def resource(doctype: str, name: str = "") -> str:
    return f"/api/resource/{doctype}" + (f"/{name}" if name else "")


def insert(agent: httpx2.Client, doctype: str, doc: dict[str, Any]) -> httpx2.Response:
    return agent.post(resource(doctype), json={"company": COMPANY, **doc})


def refused(response: httpx2.Response) -> bool:
    """ERPNext's permission refusal."""
    return response.status_code == 403 and response.json().get("exc_type") == "PermissionError"


def docstatus(site: Site, doctype: str, name: str) -> int:
    return site.get_list(doctype, {"name": name}, ["docstatus"])[0]["docstatus"]


@pytest.fixture
def draft(agent: httpx2.Client, seeded: Seed) -> Draft:
    def make(doctype: str, amount: int) -> dict[str, Any]:
        response = insert(agent, doctype, draft_body(seeded, doctype, amount))
        assert response.status_code == 200, response.text
        return response.json()["data"]

    return make


@pytest.mark.parametrize("doctype", DRAFTED)
def test_the_agents_key_cannot_submit(
    agent: httpx2.Client,
    seeded: Seed,
    site: Site,
    draft: Draft,
    doctype: str,
) -> None:
    submitted = {**draft_body(seeded, doctype, 31), "docstatus": 1}
    assert refused(insert(agent, doctype, submitted))
    doc = draft(doctype, 32)
    assert refused(agent.put(resource(doctype, doc["name"]), json={"docstatus": 1}))
    assert refused(agent.post("/api/method/frappe.client.submit", data={"doc": json.dumps(doc)}))
    assert docstatus(site, doctype, doc["name"]) == 0


@pytest.mark.parametrize("doctype", DRAFTED)
def test_the_agents_key_cannot_delete(
    agent: httpx2.Client, site: Site, draft: Draft, doctype: str
) -> None:
    doc = draft(doctype, 33)
    assert refused(agent.delete(resource(doctype, doc["name"])))
    assert refused(
        agent.post(
            "/api/method/frappe.client.delete", data={"doctype": doctype, "name": doc["name"]}
        )
    )
    assert docstatus(site, doctype, doc["name"]) == 0


def submitted(seeded: Seed, doctype: str) -> str:
    return {
        "Sales Invoice": seeded.sales_invoice,
        "Purchase Invoice": seeded.purchase_invoice,
        "Journal Entry": seeded.journal_entry,
        "Payment Entry": seeded.payment_entry,
    }[doctype]


@pytest.mark.parametrize("doctype", DRAFTED)
def test_the_agents_key_cannot_cancel_or_change_a_submitted_document(
    agent: httpx2.Client, seeded: Seed, site: Site, doctype: str
) -> None:
    name = submitted(seeded, doctype)
    before = site.get_list(doctype, {"name": name}, ["docstatus", "modified"])
    by_name = {"doctype": doctype, "name": name}
    assert refused(agent.post("/api/method/frappe.client.cancel", data=by_name))
    assert refused(agent.post("/api/method/frappe.desk.form.save.cancel", data=by_name))
    assert refused(agent.put(resource(doctype, name), json={"docstatus": 2}))
    assert refused(agent.put(resource(doctype, name), json={"title": "Changed"}))
    assert site.get_list(doctype, {"name": name}, ["docstatus", "modified"]) == before


# REQ-002-D176, REQ-002-D177
@pytest.mark.parametrize("doctype", DRAFTED)
def test_the_agents_key_cannot_change_or_discard_a_persons_draft(
    agent: httpx2.Client, seeded: Seed, site: Site, doctype: str
) -> None:
    theirs = site.insert(
        {"doctype": doctype, "company": COMPANY, **draft_body(seeded, doctype, 36)}
    )
    remark = "user_remark" if doctype == "Journal Entry" else "remarks"
    change = {remark: "Changed", "modified": theirs["modified"]}
    assert refused(agent.put(resource(doctype, theirs["name"]), json=change))
    by_name = {"doctype": doctype, "name": theirs["name"]}
    assert refused(agent.post("/api/method/frappe.desk.form.save.discard", data=by_name))
    after = site.get_list(doctype, {"name": theirs["name"]}, ["docstatus", "modified"])
    assert after == [{"docstatus": 0, "modified": theirs["modified"]}]


@pytest.mark.parametrize("doctype", DRAFTED)
def test_a_draft_is_discarded_with_write_alone(
    agent: httpx2.Client, site: Site, draft: Draft, doctype: str
) -> None:
    doc = draft(doctype, 34)
    try:
        response = agent.post(
            "/api/method/frappe.desk.form.save.discard",
            data={"doctype": doctype, "name": doc["name"]},
        )
        assert response.status_code == 200, response.text
        assert docstatus(site, doctype, doc["name"]) == 2
    finally:
        # The seed removes only drafts, and this one was the last of its series: its name
        # comes again
        remove(site, [(doctype, doc["name"])])


@pytest.mark.parametrize("doctype", DRAFTED)
def test_a_cancelled_document_is_amended_with_create_alone(
    agent: httpx2.Client, seeded: Seed, doctype: str
) -> None:
    cancelled = seeded.cancelled[doctype]
    body = {**draft_body(seeded, doctype, 35), "amended_from": cancelled}
    response = insert(agent, doctype, body)
    assert response.status_code == 200, response.text
    amendment = response.json()["data"]
    assert (amendment["name"], amendment["docstatus"]) == (f"{cancelled}-1", 0)


# The roles ERPNext gives every desk user, the agent user too, on top of its own
# (REQ-002-PRS-NF013)
INHERITED = ("All", "Desk User")
CHANGING = ("create", "write", "submit", "cancel", "amend", "delete")
# The modules whose DocTypes post to the ledger or hold what a posting reads
ACCOUNTING = ("Accounts", "Assets", "Buying", "Selling", "Setup", "Stock", "Subcontracting")


def inherited_rules(site: Site) -> list[dict[str, Any]]:
    """The rules of INHERITED in force: a DocType's Custom DocPerm rules replace its
    DocPerm rules once it has any."""
    fields = ["parent", "role", "permlevel", *CHANGING]

    def read(doctype: str, filters: dict[str, Any]) -> list[dict[str, Any]]:
        return site.call(
            "frappe.client.get_list",
            doctype=doctype,
            parent="DocType",
            filters=filters,
            fields=fields,
            limit_page_length=0,
        )

    customised = {rule["parent"] for rule in read("Custom DocPerm", {})}
    standard = read("DocPerm", {"role": ["in", INHERITED]})
    custom = read("Custom DocPerm", {"role": ["in", INHERITED]})
    return [rule for rule in standard if rule["parent"] not in customised] + custom


def test_the_roles_every_desk_user_holds_change_no_accounting_document(
    site: Site, seeded: Seed
) -> None:
    """The configuration guide's inherited rights: All and Desk User post or change no
    accounting document, so an image that grants them more fails here first."""
    doctypes = site.get_list("DocType", fields=["name", "module", "is_submittable"])
    accounting = {d["name"] for d in doctypes if d["module"] in ACCOUNTING or d["is_submittable"]}
    changing = [
        (rule["parent"], rule["role"], [right for right in CHANGING if rule[right]])
        for rule in inherited_rules(site)
        if rule["parent"] in accounting and any(rule[right] for right in CHANGING)
    ]
    assert changing == []
