"""A system shown in IAM or a ticket note, but missing from the inventory.

Uses the EEE sample. EEE00001 has Linux Server in the inventory, in IAM
and in the ticket note; each test removes it from some of the files.
"""

from src.audit_engine.consolidated_audit_report import generate_audit_report
from src.audit_engine.ticket_note_interpreter import interpret_tickets, named_systems
from test_eee_expected import POLICY, load_sample

FINDING = "Granted System Not Found In Inventory"
EMPLOYEE = "EEE00001"
SYSTEM = "Linux Server"


def run(remove_from_iam=False, remove_from_note=False):
    data = load_sample()
    inventory = data["account_inventory"]
    inventory = inventory[~((inventory["employee_id"] == EMPLOYEE) & (inventory["system"] == SYSTEM))]
    events = data["iam_events"]
    if remove_from_iam:
        events = events[~((events["employee_id"] == EMPLOYEE) & (events["system"] == SYSTEM))]
    tickets = data["it_action_tickets"].copy()
    if remove_from_note:
        own = tickets["employee_id"] == EMPLOYEE
        tickets.loc[own, "closure_note"] = tickets.loc[own, "closure_note"].str.replace(
            "Azure and Linux Server", "and Azure", regex=False)
    reports = generate_audit_report(
        hr=data["staff_termination_register"], tickets=tickets, inventory=inventory,
        events=events, ticket_interpretation=interpret_tickets(tickets, inventory), policy=POLICY,
    )
    findings = reports["evidence_consistency"]
    own_findings = findings[(findings["employee_id"] == EMPLOYEE) & (findings["issue"] == FINDING)]
    status = reports["final_summary"].set_index("employee_id")["overall_status"][EMPLOYEE]
    return own_findings, status


def test_system_in_iam_and_note_but_not_in_inventory_fails():
    findings, status = run()
    assert len(findings) == 1
    assert "IAM Events and the ticket note" in findings.iloc[0]["details"]
    assert SYSTEM in findings.iloc[0]["details"]
    assert status == "Fail"


def test_system_only_in_the_note_fails():
    findings, status = run(remove_from_iam=True)
    assert len(findings) == 1
    assert findings.iloc[0]["details"].startswith("The ticket note shows")
    assert status == "Fail"


def test_system_in_no_file_cannot_be_found():
    findings, status = run(remove_from_iam=True, remove_from_note=True)
    assert findings.empty
    assert status == "Pass"


def test_note_names_only_full_names_and_short_names():
    systems = ["Active Directory", "Azure", "PostgreSQL", "SAP", "SAP SuccessFactors"]
    assert named_systems("AD and Azure AD disabled. Database removed.", systems) == [
        "Azure", "Active Directory"]
    assert named_systems("SuccessFactors removed", systems) == ["SAP SuccessFactors"]