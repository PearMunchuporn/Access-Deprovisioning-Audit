import pandas as pd
import pytest

from date_styles import run_audit
from test_eee_expected import POLICY, load_sample

EMPLOYEE = "EEE00005"
SYSTEM = "Email"
FLAG = "Disabled Before Last Working Day"
SNAPSHOT_BEFORE_LWD = "2026-02-11T12:00:00+07:00"


@pytest.fixture(scope="module")
def sample():
    return load_sample()


def run(sample, iam, status, snapshot):
    data = {kind: frame.copy() for kind, frame in sample.items()}
    inventory = data["account_inventory"]
    own = (inventory["employee_id"] == EMPLOYEE) & (inventory["system"] == SYSTEM)
    inventory.loc[own, "account_status"] = status
    inventory.loc[own, "snapshot_at"] = snapshot
    events = data["iam_events"]
    disable = (
        (events["employee_id"] == EMPLOYEE)
        & (events["system"] == SYSTEM)
        & (events["action"] == "Disable")
    )
    if iam is None:
        data["iam_events"] = events[~disable]
    else:
        events.loc[disable, "event_timestamp"] = iam
    reports = run_audit(data, POLICY)
    details = reports["consolidated_report"]
    row = details[(details["employee_id"] == EMPLOYEE) & (details["system"] == SYSTEM)].iloc[0]
    findings = reports["evidence_consistency"]
    issues = set(findings.loc[findings["employee_id"] == EMPLOYEE, "issue"])
    return row, issues


def test_sample_dates(sample):
    row, _ = run(sample, "2026-02-12T14:00:00+07:00", "Disabled", "2026-02-16T08:00:00+07:00")
    assert row["last_working_day"] == "2026-02-12"
    assert str(row["deadline_at"]).startswith("2026-02-12 23:59")


def test_iam_before_lwd_inventory_active_before_deadline_is_review(sample):
    row, issues = run(sample, "2026-02-11T10:00:00+07:00", "Active", SNAPSHOT_BEFORE_LWD)
    assert row["status"] == "Reviewed_Required"
    assert row["audit_flag"] == FLAG
    assert "IAM Disabled but Inventory Active" in issues


def test_iam_before_lwd_inventory_active_after_deadline_is_fail(sample):
    row, issues = run(sample, "2026-02-11T10:00:00+07:00", "Active", "2026-02-16T08:00:00+07:00")
    assert row["status"] == "Fail"
    assert row["audit_flag"] == FLAG
    assert "IAM Disabled but Inventory Active" in issues


def test_iam_before_snapshot_both_before_lwd_has_no_inventory_finding(sample):
    row, issues = run(sample, "2026-02-11T10:00:00+07:00", "Disabled", SNAPSHOT_BEFORE_LWD)
    assert row["status"] == "Reviewed_Required"
    assert row["audit_flag"] == FLAG
    assert "Inventory Disabled Before IAM Disable" not in issues
    assert "Inventory Disabled Without Successful IAM Disable" not in issues


@pytest.mark.parametrize("iam", [
    None,
    "2026-02-11T15:00:00+07:00",
    "2026-02-12T14:00:00+07:00",
    "2026-02-13T10:00:00+07:00",
])
def test_inventory_disabled_before_lwd_is_review_with_finding_and_flag(sample, iam):
    row, issues = run(sample, iam, "Disabled", SNAPSHOT_BEFORE_LWD)
    assert row["status"] == "Reviewed_Required"
    assert row["audit_flag"] == FLAG
    assert "Inventory Disabled Before IAM Disable" in issues
    assert "Inventory Disabled Without Successful IAM Disable" not in issues


def test_inventory_disabled_after_lwd_without_iam_keeps_old_finding(sample):
    row, issues = run(sample, None, "Disabled", "2026-02-16T08:00:00+07:00")
    assert row["status"] == "Reviewed_Required"
    assert pd.isna(row["audit_flag"])
    assert "Inventory Disabled Without Successful IAM Disable" in issues
    assert "Inventory Disabled Before IAM Disable" not in issues


def test_late_iam_with_inventory_disabled_after_lwd_stays_fail(sample):
    row, issues = run(sample, "2026-02-13T10:00:00+07:00", "Disabled", "2026-02-16T08:00:00+07:00")
    assert row["status"] == "Fail"
    assert row["audit_flag"] != FLAG