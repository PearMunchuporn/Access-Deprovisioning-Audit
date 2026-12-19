"""Deadlines from the company policy, account types and every inventory account."""

import pandas as pd
import pytest

from src.audit_engine.assessment_access_disabled import assess_deprovisioning

LWD = "2026-03-10"


def case(accounts, policy=None, snapshot="2026-03-12 08:00"):
    """accounts: list of (system, account_type, access_type, status, disabled_at or None)."""
    hr = pd.DataFrame([{
        "hr_record_id": "HR-1", "employee_id": "E1", "employee_name": "Test Person",
        "termination_effective_at": LWD, "last_working_day": LWD,
    }])
    inventory = pd.DataFrame([{
        "inventory_id": f"INV-{n}", "employee_id": "E1", "employee_name": "Test Person",
        "system": system, "account_id": f"acc-{n}", "account_status": status,
        "last_updated_at": "", "snapshot_at": f"{snapshot}+07:00",
        "account_type": account_type, "access_type": access_type,
    } for n, (system, account_type, access_type, status, _) in enumerate(accounts)])
    events = pd.DataFrame([{
        "event_id": f"EV-{n}", "employee_id": "E1", "account_id": f"acc-{n}", "system": system,
        "action": "Disable", "event_timestamp": f"{when}+07:00", "event_status": "Success",
        "ticket_id": "T-1",
    } for n, (system, _, _, _, when) in enumerate(accounts) if when], columns=[
        "event_id", "employee_id", "account_id", "system", "action",
        "event_timestamp", "event_status", "ticket_id",
    ])
    detail, _ = assess_deprovisioning(hr, inventory, events, policy=policy)
    return {row["system"]: row for _, row in detail.iterrows()}


BASE = [("Active Directory", "Normal", "Logical", "Disabled", f"{LWD} 15:00"),
        ("Email", "Normal", "Logical", "Disabled", f"{LWD} 15:00")]


@pytest.mark.parametrize("disabled_at, expected", [
    (f"{LWD} 19:30", "Pass"),
    (f"{LWD} 20:00:59", "Pass"),     # "by 20:00" includes the whole minute
    (f"{LWD} 20:01", "Fail"),        # before midnight, but after the privileged deadline
])
def test_privileged_logical_account_uses_20_00(disabled_at, expected):
    rows = case(BASE + [("GitHub", "Privileged", "Logical", "Disabled", disabled_at)])
    assert rows["GitHub"]["status"] == expected
    assert rows["GitHub"]["deadline_hours"] == 20.0


def test_physical_access_uses_the_normal_deadline_even_when_privileged():
    """Server Room is Privileged but physical: 23:59, people may work late."""
    rows = case(BASE + [("Server Room", "Privileged", "Physical", "Disabled", f"{LWD} 22:00")])
    assert rows["Server Room"]["status"] == "Pass"
    assert rows["Server Room"]["deadline_hours"] == 24.0


def test_deadlines_follow_the_company_policy():
    policy = {"PrivilegedDeadline": "18:00", "NormalDeadline": "21:00"}
    rows = case(BASE + [
        ("GitHub", "Privileged", "Logical", "Disabled", f"{LWD} 18:30"),
        ("VPN", "Normal", "Logical", "Disabled", f"{LWD} 21:30"),
        ("SSO", "Normal", "Logical", "Disabled", f"{LWD} 20:30"),
    ], policy=policy)
    assert rows["GitHub"]["status"] == "Fail"
    assert rows["VPN"]["status"] == "Fail"
    assert rows["SSO"]["status"] == "Pass"


def test_every_inventory_account_is_checked():
    rows = case(BASE + [
        ("Payroll", "Privileged", "Logical", "Disabled", f"{LWD} 16:00"),
        ("Fingerprint", "Normal", "Physical", "Disabled", f"{LWD} 18:00"),
    ])
    assert set(rows) == {"Active Directory", "Email", "Payroll", "Fingerprint"}
    assert all(row["status"] == "Pass" for row in rows.values())


def test_missing_required_account_needs_review_but_optional_systems_do_not():
    """Email is required for everyone; VPN or GitHub are only checked when listed."""
    rows = case([("Active Directory", "Normal", "Logical", "Disabled", f"{LWD} 15:00")])
    assert set(rows) == {"Active Directory", "Email"}
    assert rows["Email"]["status"] == "Reviewed_Required"
    assert rows["Email"]["evidence"] == "Inventory record missing"


def test_active_directory_is_not_a_required_system():
    rows = case([("Email", "Normal", "Logical", "Disabled", f"{LWD} 15:00")])
    assert set(rows) == {"Email"}
    assert rows["Email"]["status"] == "Pass"


def test_active_after_privileged_deadline_fails():
    rows = case(BASE + [("Azure", "Privileged", "Logical", "Active", None)],
                snapshot=f"{LWD} 21:00")
    assert rows["Azure"]["status"] == "Fail"


def test_physical_event_without_ticket_is_not_a_finding():
    from src.audit_engine.evidence_consistency_checker import reconcile_evidence
    from src.audit_engine.ticket_note_interpreter import interpret_tickets
    hr = pd.DataFrame([{"hr_record_id": "HR-1", "employee_id": "E1", "employee_name": "Test Person",
                        "termination_effective_at": LWD, "last_working_day": LWD}])
    tickets = pd.DataFrame([{"ticket_id": "T-1", "employee_id": "E1", "employee_name": "Test Person",
                             "hr_record_id": "HR-1", "ticket_type": "Leaver", "ticket_status": "Closed",
                             "completed_at": f"{LWD} 17:00+07:00", "closure_note": "AD and Email disabled."}])
    inventory = pd.DataFrame([{
        "inventory_id": f"INV-{n}", "employee_id": "E1", "employee_name": "Test Person", "system": system,
        "account_id": f"acc-{n}", "account_status": "Disabled", "last_updated_at": "",
        "snapshot_at": "2026-03-12 08:00+07:00", "account_type": "Normal", "access_type": access,
    } for n, (system, access) in enumerate([("Active Directory", "Logical"), ("Email", "Logical"),
                                            ("Fingerprint", "Physical"), ("VPN", "Logical")])])
    events = pd.DataFrame([{
        "event_id": f"EV-{n}", "employee_id": "E1", "account_id": f"acc-{n}", "system": system,
        "action": "Disable", "event_timestamp": f"{LWD} 15:00+07:00", "event_status": "Success",
        "ticket_id": ticket,
    } for n, (system, ticket) in enumerate([("Active Directory", "T-1"), ("Email", "T-1"),
                                            ("Fingerprint", ""), ("VPN", "")])])
    findings = reconcile_evidence(hr, tickets, inventory, events, interpret_tickets(tickets))
    without_ticket = findings[findings["issue"] == "IAM Event Without Ticket"]
    # Only the logical VPN event is reported; the fingerprint is physical.
    assert list(without_ticket["details"].str.contains("VPN")) == [True]