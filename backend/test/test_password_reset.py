"""Late disable approval and password reset (logical accounts disabled late).

1. No approval                          -> Fail, no finding
2. Approval not valid                   -> Fail, Late Disable Approval Not Valid
3. Valid approval + reset, by until     -> Review, flag Late Disable Approved
4. Valid approval + reset, after until  -> Fail
5. Valid approval, no reset, by until   -> Fail, Password Not Reset Before Deadline
6. Valid approval, no reset, after until-> Fail, Password Not Reset Before Deadline
7. Valid, no reset, Active before until -> Fail, Password Not Reset Before Deadline
8. Valid, no reset, Active after until  -> Fail, Password Not Reset Before Deadline

The reset must be done by the policy deadline (from 00:00 of the last
working day). Uses the EEE sample: EEE00013 (approved_no_reset) has a
valid Director approval until 2026-02-08 18:00, no reset, and Banking
Portal (privileged, deadline 2026-02-06 20:00) disabled 2026-02-08 09:35.
"""

from pathlib import Path

import pandas as pd

from src.audit_engine.consolidated_audit_report import generate_audit_report
from src.audit_engine.ticket_note_interpreter import interpret_tickets
from test_eee_expected import POLICY, load_sample

FINDING = "Password Not Reset Before Deadline"
EMPLOYEE = "EEE00013"
SYSTEM = "Banking Portal"


def run(data):
    reports = generate_audit_report(
        hr=data["staff_termination_register"], tickets=data["it_action_tickets"],
        inventory=data["account_inventory"], events=data["iam_events"],
        ticket_interpretation=interpret_tickets(data["it_action_tickets"], data["account_inventory"]),
        policy=POLICY,
    )
    findings = reports["evidence_consistency"]
    details = reports["consolidated_report"]
    return findings[findings["issue"] == FINDING], details


def account(details, employee_id=EMPLOYEE, system=SYSTEM):
    return details[(details["employee_id"] == employee_id) & (details["system"] == system)].iloc[0]


def expected_case(case):
    expected = pd.read_csv(Path(__file__).with_name("eee_expected.csv"))
    return expected.loc[expected["case"] == case, "employee_id"].iloc[0]


def set_register(data, column, value):
    hr = data["staff_termination_register"].copy()
    hr.loc[hr["employee_id"] == EMPLOYEE, column] = value
    data["staff_termination_register"] = hr


def test_5_valid_approval_no_reset_disabled_by_until_is_fail_with_finding():
    findings, details = run(load_sample())
    row = account(details)
    assert row["status"] == "Fail"
    assert "password NOT reset" in row["assessment_basis"]
    assert pd.isna(row["audit_flag"]) or row["audit_flag"] != "Late Disable Approved"
    assert (row["late_disable_approved"], row["password_reset"]) == ("Yes", "No")
    assert set(findings["employee_id"]) == {EMPLOYEE}


def test_6_valid_approval_no_reset_disabled_after_until_is_fail_with_finding():
    data = load_sample()
    set_register(data, "exception_until", "2026-02-07T18:00:00+07:00")
    findings, details = run(data)
    assert account(details)["status"] == "Fail"
    assert EMPLOYEE in set(findings["employee_id"])


def make_active(data, snapshot):
    inventory = data["account_inventory"].copy()
    own = (inventory["employee_id"] == EMPLOYEE) & (inventory["system"] == SYSTEM)
    inventory.loc[own, "account_status"] = "Active"
    inventory.loc[own, "snapshot_at"] = snapshot
    data["account_inventory"] = inventory
    events = data["iam_events"]
    data["iam_events"] = events[~((events["employee_id"] == EMPLOYEE) & (events["system"] == SYSTEM))]


def test_7_valid_approval_no_reset_active_before_until_is_fail_with_finding():
    data = load_sample()
    make_active(data, "2026-02-08T08:00:00+07:00")
    findings, details = run(data)
    assert account(details)["status"] == "Fail"
    assert "still Active" in findings.loc[findings["employee_id"] == EMPLOYEE, "evidence_reference"].iloc[0]


def test_8_valid_approval_no_reset_active_after_until_is_fail_with_finding():
    data = load_sample()
    make_active(data, "2026-02-10T08:00:00+07:00")
    findings, details = run(data)
    assert account(details)["status"] == "Fail"
    assert EMPLOYEE in set(findings["employee_id"])


def test_a_reset_by_the_policy_deadline_gives_late_disable_approved():
    data = load_sample()
    events = data["iam_events"]
    reset = events[(events["employee_id"] == EMPLOYEE) & (events["system"] == SYSTEM)].iloc[0].copy()
    reset["event_id"] = "IAM-TEST-RESET"
    reset["action"] = "Password Reset"
    reset["event_timestamp"] = "2026-02-06T19:00:00+07:00"
    data["iam_events"] = pd.concat([events, reset.to_frame().T], ignore_index=True)
    findings, details = run(data)
    row = account(details)
    assert (row["status"], row["audit_flag"]) == ("Reviewed_Required", "Late Disable Approved")
    assert row["password_reset"] == "Yes"
    assert findings.empty


def test_no_finding_without_a_valid_approval_or_with_a_reset():
    findings, _ = run(load_sample())
    for case in ("late_normal", "late_privileged", "self_disable_late", "approved_ok",
                 "reset_no_approval", "approval_supervisor", "not_disabled_active",
                 "physical_late", "clean"):
        assert expected_case(case) not in set(findings["employee_id"]), case


def test_yes_no_columns():
    _, details = run(load_sample())
    no_approval = details[details["employee_id"] == expected_case("late_privileged")]
    assert set(no_approval.loc[no_approval["access_type"] == "Logical", "late_disable_approved"]) == {"No"}
    physical = details[details["access_type"] == "Physical"]
    assert physical["late_disable_approved"].isna().all()
    assert physical["password_reset"].isna().all()