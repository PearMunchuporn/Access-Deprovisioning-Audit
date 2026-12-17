"""Evidence reconciliation between HR, tickets, IAM events and inventory."""

import pandas as pd

from src.audit_engine.evidence_consistency_checker import (
    reconcile_evidence,
    related_iam_events,
)
from src.audit_engine.final_summary import build_final_summary
from src.audit_engine.ticket_note_interpreter import interpret_tickets

SYSTEMS = ["Email", "SSO", "Active Directory", "VPN"]


def ticket(ticket_id="T-1", employee_id="E1", hr_record_id="HR-1",
           note="All four accounts disabled.", completed_at="2026-01-10 23:00"):
    return {
        "ticket_id": ticket_id, "employee_id": employee_id,
        "employee_name": "Test Person", "hr_record_id": hr_record_id,
        "ticket_type": "Deprovisioning", "ticket_status": "Closed",
        "completed_at": f"{completed_at}+07:00", "closure_note": note,
    }


def run(hr, tickets, inventory, events):
    tickets = pd.DataFrame(tickets, columns=list(ticket().keys()))
    interpretation = interpret_tickets(tickets)
    return reconcile_evidence(hr, tickets, inventory, events, interpretation), tickets


def issues(findings):
    return set(findings["issue"])


def all_disabled():
    return {system: "2026-01-10 10:00" for system in SYSTEMS}


def test_clean_evidence_has_no_findings(make_case):
    hr, inventory, events = make_case(disabled=all_disabled())
    findings, _ = run(hr, [ticket()], inventory, events)
    assert findings.empty


def test_missing_ticket_shows_related_iam_events(make_case):
    hr, inventory, events = make_case(disabled=all_disabled())
    events["ticket_id"] = None
    findings, tickets = run(hr, [], inventory, events)

    assert "No Ticket for Terminated Employee" in issues(findings)
    related = related_iam_events(findings, tickets, events)
    assert len(related["E1"]) == 4
    assert {row["ticket"] for row in related["E1"]} == {"Not found"}
    assert related["E1"][0]["event_at"] == "2026-01-10 10:00:00"  # Thai time


def test_inventory_disabled_without_iam_event(make_case):
    hr, inventory, events = make_case(disabled={})
    findings, _ = run(hr, [ticket(note="Account deprovisioning completed.")], inventory, events)
    assert "Inventory Disabled Without Successful IAM Disable" in issues(findings)


def test_inventory_disabled_before_iam_disable(make_case):
    """IAM disabled the account, but only after the inventory snapshot."""
    hr, inventory, events = make_case(disabled=all_disabled())
    events["event_timestamp"] = "2099-01-10 10:00+07:00"
    findings, _ = run(hr, [ticket()], inventory, events)
    assert "Inventory Disabled Before IAM Disable" in issues(findings)
    assert "Inventory Disabled Without Successful IAM Disable" not in issues(findings)


def test_inventory_active_but_iam_says_disabled(make_case):
    hr, inventory, events = make_case(disabled=all_disabled(), status="Active")
    findings, _ = run(hr, [ticket()], inventory, events)
    assert "IAM Disabled but Inventory Active" in issues(findings)


def test_ticket_points_to_wrong_hr_record(make_case):
    hr, inventory, events = make_case(disabled=all_disabled())
    findings, _ = run(hr, [ticket(hr_record_id="HR-999")], inventory, events)
    assert "Ticket Linked to Wrong HR Record ID" in issues(findings)


def test_rehired_employee_has_two_valid_hr_records(make_case):
    """The same employee_id can leave twice: both HR records are valid."""
    hr, inventory, events = make_case(disabled=all_disabled())
    hr = pd.concat([hr, hr.assign(hr_record_id="HR-2")])
    findings, _ = run(
        hr, [ticket(), ticket(ticket_id="T-2", hr_record_id="HR-2")],
        inventory, events,
    )
    assert "Ticket Linked to Wrong HR Record ID" not in issues(findings)


def test_ticket_closed_before_last_iam_event(make_case):
    hr, inventory, events = make_case(disabled=all_disabled())
    findings, _ = run(hr, [ticket(completed_at="2026-01-10 09:00")], inventory, events)
    assert "Ticket Closed Before Disable" in issues(findings)


def test_ticket_closed_after_disable_but_before_password_reset(make_case):
    """Only successful disables count: a later password reset is not a finding."""
    hr, inventory, events = make_case(disabled=all_disabled())
    reset = events.iloc[[0]].assign(
        event_id="EV-RESET", action="Password Reset",
        event_timestamp="2026-01-10 12:00+07:00",
    )
    events = pd.concat([events, reset], ignore_index=True)
    findings, _ = run(hr, [ticket(completed_at="2026-01-10 11:00")], inventory, events)
    assert "Ticket Closed Before Disable" not in issues(findings)


def test_ticket_closed_before_a_failed_disable_is_not_a_finding(make_case):
    hr, inventory, events = make_case(disabled=all_disabled())
    failed = events.iloc[[0]].assign(
        event_id="EV-FAILED", event_status="Failed",
        event_timestamp="2026-01-10 12:00+07:00",
    )
    events = pd.concat([events, failed], ignore_index=True)
    findings, _ = run(hr, [ticket(completed_at="2026-01-10 11:00")], inventory, events)
    assert "Ticket Closed Before Disable" not in issues(findings)


def test_note_requires_verification(make_case):
    hr, inventory, events = make_case(disabled=all_disabled())
    note = "Email, SSO and Active Directory disabled. VPN requires verification."
    findings, _ = run(hr, [ticket(note=note)], inventory, events)
    assert "Ticket Note Requires Verification" in issues(findings)


def test_pass_with_a_finding_becomes_review():
    deprovisioning = pd.DataFrame([{"employee_id": "E1", "status": "Pass"}])
    hr = pd.DataFrame([{"employee_id": "E1", "employee_name": "Test Person"}])
    findings = pd.DataFrame([{"employee_id": "E1", "issue": "No Ticket for Terminated Employee"}])

    summary = build_final_summary(deprovisioning, hr, findings)
    assert summary.iloc[0]["deprovisioning_status"] == "Pass"
    assert summary.iloc[0]["overall_status"] == "Reviewed_Required"