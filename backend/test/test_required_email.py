import pytest

from date_styles import run_audit
from test_eee_expected import POLICY, load_sample

EMPLOYEE = "EEE00001"
FINDING = "Email System Not Found In Inventory"


@pytest.fixture(scope="module")
def sample():
    return load_sample()


def without(sample, system, keep_iam=False, note=None):
    data = {kind: frame.copy() for kind, frame in sample.items()}
    kinds = ["account_inventory"] if keep_iam else ["account_inventory", "iam_events"]
    for kind in kinds:
        frame = data[kind]
        data[kind] = frame[~((frame["employee_id"] == EMPLOYEE) & (frame["system"] == system))]
    if note is not None:
        tickets = data["it_action_tickets"]
        tickets.loc[tickets["employee_id"] == EMPLOYEE, "closure_note"] = note
    reports = run_audit(data, POLICY)
    details = reports["consolidated_report"]
    findings = reports["evidence_consistency"]
    own = details[details["employee_id"] == EMPLOYEE]
    issues = set(findings.loc[findings["employee_id"] == EMPLOYEE, "issue"])
    status = reports["final_summary"].set_index("employee_id").at[EMPLOYEE, "overall_status"]
    return own, issues, status


def test_email_in_no_file_is_review_with_finding(sample):
    own, issues, status = without(sample, "Email", note="AD, SSO, VPN, Azure and Linux Server disabled.")
    email = own[own["system"] == "Email"].iloc[0]
    assert email["status"] == "Reviewed_Required"
    assert email["assessment_basis"] == "Inventory record missing"
    assert FINDING in issues
    assert status == "Reviewed_Required"


def test_email_only_in_iam_is_granted_system_finding_not_email_finding(sample):
    own, issues, status = without(sample, "Email", keep_iam=True)
    assert "Granted System Not Found In Inventory" in issues
    assert FINDING not in issues
    assert status == "Fail"


def test_active_directory_is_not_required(sample):
    own, issues, status = without(sample, "Active Directory", note="Email, SSO, VPN, Azure and Linux Server disabled.")
    assert "Active Directory" not in set(own["system"])
    assert issues == set()
    assert status == "Pass"


def test_employee_with_email_has_no_email_finding(sample):
    reports = run_audit(sample, POLICY)
    findings = reports["evidence_consistency"]
    assert FINDING not in set(findings.loc[findings["employee_id"] == EMPLOYEE, "issue"])