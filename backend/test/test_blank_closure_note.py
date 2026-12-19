import pytest

from date_styles import run_audit
from test_eee_expected import POLICY, load_sample

EMPLOYEE = "EEE00001"


@pytest.fixture(scope="module")
def eee():
    return load_sample()


def audit_with_note(eee, note):
    data = {kind: frame.copy() for kind, frame in eee.items()}
    tickets = data["it_action_tickets"]
    tickets.loc[tickets["employee_id"] == EMPLOYEE, "closure_note"] = note
    reports = run_audit(data, POLICY)
    status = reports["final_summary"].set_index("employee_id").at[EMPLOYEE, "overall_status"]
    findings = reports["evidence_consistency"]
    findings = findings[findings["employee_id"] == EMPLOYEE]
    return status, findings


@pytest.mark.parametrize("note", [None, "", "   "])
def test_blank_closure_note_is_a_blank_value(eee, note):
    status, findings = audit_with_note(eee, note)
    assert status == "Reviewed_Required"
    assert list(findings["issue"]) == ["Blank or Invalid Value"]
    assert "closure_note" in findings.iloc[0]["details"]


@pytest.mark.parametrize("note", ["done", "-", "Completed as requested."])
def test_note_without_a_system_name_is_insufficient_detail(eee, note):
    status, findings = audit_with_note(eee, note)
    assert status == "Reviewed_Required"
    assert list(findings["issue"]) == ["Ticket Note Insufficient Detail"]