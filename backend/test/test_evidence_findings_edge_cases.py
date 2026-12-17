"""Evidence findings that the main evidence tests do not cover.

These tests build the closure-note interpretation by hand, so each finding
is tested on its own, without the closure-note reader.
"""

import pandas as pd

from src.audit_engine.evidence_consistency_checker import reconcile_evidence

SYSTEMS = ["Email", "SSO", "Active Directory", "VPN"]


def all_disabled():
    return {system: "2026-01-10 10:00" for system in SYSTEMS}


def tickets(*rows):
    rows = rows or ({"ticket_id": "T-1", "employee_id": "E1"},)
    return pd.DataFrame([{
        "hr_record_id": "HR-1",
        "completed_at": "2026-01-10 23:00+07:00",
        **row,
    } for row in rows])


def interpretation(completed=SYSTEMS, mentioned=None, verification=None,
                   insufficient=False, requires=False, ticket_id="T-1"):
    return pd.DataFrame([{
        "ticket_id": ticket_id,
        "employee_id": "E1",
        "completed_systems": completed,
        "mentioned_systems": list(completed) if mentioned is None else mentioned,
        "verification_systems": verification or [],
        "insufficient_detail": insufficient,
        "requires_verification": requires,
        "summary": "closure note",
    }])


def issues(hr, ticket_table, inventory, events, interp):
    findings = reconcile_evidence(hr, ticket_table, inventory, events, interp)
    return set(findings["issue"])


def test_iam_event_points_to_missing_ticket(make_case):
    hr, inventory, events = make_case(disabled=all_disabled())
    events["ticket_id"] = "T-999"
    found = issues(hr, tickets(), inventory, events, interpretation(completed=[]))
    assert "IAM Event Refers to Missing Ticket" in found


def test_iam_event_points_to_another_employees_ticket(make_case):
    hr, inventory, events = make_case(disabled=all_disabled())
    ticket_table = tickets({"ticket_id": "T-1", "employee_id": "E2"})
    found = issues(hr, ticket_table, inventory, events, interpretation(completed=[]))
    assert "IAM Event Uses Another Employee's Ticket" in found


def test_iam_event_without_ticket_id_is_a_finding(make_case):
    """The employee has a ticket, but an IAM event has no ticket reference."""
    hr, inventory, events = make_case(disabled=all_disabled())
    events.loc[events["system"] == "VPN", "ticket_id"] = None
    findings = reconcile_evidence(
        hr, tickets(), inventory, events, interpretation(completed=[]),
    )
    without_ticket = findings[findings["issue"] == "IAM Event Without Ticket"]
    assert list(without_ticket["details"].str.contains("VPN")) == [True]
    assert "IAM Event Refers to Missing Ticket" not in set(findings["issue"])


def test_employee_with_no_ticket_is_not_reported_twice(make_case):
    """No ticket at all is already "No Ticket for Terminated Employee"."""
    hr, inventory, events = make_case(disabled=all_disabled())
    events["ticket_id"] = None
    empty_tickets = tickets().iloc[0:0]
    found = issues(hr, empty_tickets, inventory, events, interpretation(completed=[]).iloc[0:0])
    assert "No Ticket for Terminated Employee" in found
    assert "IAM Event Without Ticket" not in found


def test_note_says_done_but_iam_has_no_disable(make_case):
    hr, inventory, events = make_case(disabled={"Email": "2026-01-10 10:00"})
    findings = reconcile_evidence(
        hr, tickets(), inventory, events, interpretation(completed=["Email", "VPN"]),
    )
    mismatch = findings[findings["issue"] == "Ticket Note Says Disabled, but No Disable in IAM Event for the System"]
    assert list(mismatch["details"].str.contains("VPN")) == [True]


def test_note_mentions_system_without_confirming_it(make_case):
    hr, inventory, events = make_case(disabled=all_disabled())
    interp = interpretation(completed=["Email"], mentioned=["Email", "VPN"])
    assert "Ticket Note Completion Not Confirmed" in issues(
        hr, tickets(), inventory, events, interp,
    )


def test_note_without_specific_system_is_a_finding(make_case):
    hr, inventory, events = make_case(disabled=all_disabled())
    interp = interpretation(completed=[], mentioned=[], insufficient=True)
    assert "Ticket Note Insufficient Detail" in issues(
        hr, tickets(), inventory, events, interp,
    )


def test_invalid_completed_systems_is_a_finding(make_case):
    hr, inventory, events = make_case(disabled=all_disabled())
    interp = interpretation(completed="not a list", mentioned=[])
    assert "Ticket Interpretation Invalid" in issues(
        hr, tickets(), inventory, events, interp,
    )


def test_inventory_disabled_with_only_failed_iam_disable(make_case):
    hr, inventory, events = make_case(disabled=all_disabled())
    events["event_status"] = "Failed"
    found = issues(hr, tickets(), inventory, events, interpretation(completed=[]))
    assert "Inventory Disabled Without Successful IAM Disable" in found
    assert "Inventory Disabled Before IAM Disable" not in found


NAME_FINDING = "Employee Name from HR Differs from IT Ticket File"


def test_ticket_name_differs_from_hr_record(make_case):
    hr, inventory, events = make_case(disabled=all_disabled())
    ticket_table = tickets({"ticket_id": "T-1", "employee_id": "E1", "employee_name": "Other Person"})
    findings = reconcile_evidence(hr, ticket_table, inventory, events, interpretation())
    found = findings[findings["issue"] == NAME_FINDING]
    assert len(found) == 1
    assert "Other Person" in found.iloc[0]["details"]
    assert "Test Person" in found.iloc[0]["details"]


def test_name_case_and_extra_spaces_are_not_a_finding(make_case):
    hr, inventory, events = make_case(disabled=all_disabled())
    ticket_table = tickets({"ticket_id": "T-1", "employee_id": "E1", "employee_name": "  test   PERSON "})
    found = issues(hr, ticket_table, inventory, events, interpretation())
    assert NAME_FINDING not in found


def test_one_letter_different_is_a_finding(make_case):
    hr, inventory, events = make_case(disabled=all_disabled())
    ticket_table = tickets({"ticket_id": "T-1", "employee_id": "E1", "employee_name": "Test Persen"})
    assert NAME_FINDING in issues(hr, ticket_table, inventory, events, interpretation())


def test_wrong_hr_record_is_not_also_a_name_finding(make_case):
    """A ticket on another HR record is already "Ticket Linked to Wrong HR Record ID"."""
    hr, inventory, events = make_case(disabled=all_disabled())
    ticket_table = tickets({"ticket_id": "T-1", "employee_id": "E1",
                            "hr_record_id": "HR-999", "employee_name": "Other Person"})
    found = issues(hr, ticket_table, inventory, events, interpretation())
    assert "Ticket Linked to Wrong HR Record ID" in found
    assert NAME_FINDING not in found