"""Deadline rule: access must be removed by the end of the last working day."""

import pytest

from src.audit_engine.assessment_access_disabled import assess_deprovisioning


def email_row(hr, inventory, events):
    detail, _ = assess_deprovisioning(hr, inventory, events)
    return detail[detail["system"] == "Email"].iloc[0]


@pytest.mark.parametrize("disabled_at, expected", [
    ("2026-01-05 10:00", "Pass"),       # during the last working day
    ("2026-01-05 23:59:59", "Pass"),    # last second of the day
    ("2026-01-06 09:00", "Fail"),       # next morning
    ("2026-01-10 10:00", "Fail"),       # on the termination date: too late
    ("2026-01-04 10:00", "Reviewed_Required"),  # before the last working day
])
def test_deadline_is_end_of_last_working_day(make_case, disabled_at, expected):
    case = make_case(
        last_working_day="2026-01-05",
        termination="2026-01-10",
        disabled={"Email": disabled_at},
    )
    assert email_row(*case)["status"] == expected


def test_deadline_is_inclusive_to_23_59_59(make_case):
    """Normal accounts are disabled "by 23:59" of the last working day: the
    whole minute counts (23:59:59 is on time). 00:00:00 of the next day is late."""
    on_deadline = make_case(
        last_working_day="2026-01-05",
        termination="2026-01-05",
        disabled={"Email": "2026-01-05 23:59:59"},
    )
    next_day = make_case(
        last_working_day="2026-01-05",
        termination="2026-01-05",
        disabled={"Email": "2026-01-06 00:00:00"},
    )
    assert email_row(*on_deadline)["status"] == "Pass"
    assert email_row(*next_day)["status"] == "Fail"


def test_same_day_termination_keeps_24_hour_rule(make_case):
    case = make_case(disabled={"Email": "2026-01-10 15:00"})
    row = email_row(*case)
    assert row["status"] == "Pass"
    assert row["audit_flag"] is None


def test_disabled_before_termination_flag_only_on_pass(make_case):
    on_time = make_case(
        last_working_day="2026-01-05", termination="2026-01-10",
        disabled={"Email": "2026-01-05 18:00"},
    )
    assert email_row(*on_time)["audit_flag"] == "Disabled Before Termination"


def test_disabled_after_last_working_day_flag_on_late_disable(make_case):
    late = make_case(
        last_working_day="2026-01-05", termination="2026-01-10",
        disabled={"Email": "2026-01-08 10:00"},
    )
    row = email_row(*late)
    assert row["status"] == "Fail"
    assert row["audit_flag"] == "Disabled After Last Working Day"


def test_disabled_before_last_working_day_needs_review(make_case):
    case = make_case(
        last_working_day="2026-01-05", termination="2026-01-10",
        disabled={"Email": "2026-01-03 10:00"},
    )
    row = email_row(*case)
    assert row["status"] == "Reviewed_Required"
    assert row["audit_flag"] == "Disabled Before Last Working Day"


def test_active_after_deadline_fails(make_case):
    case = make_case(status="Active", snapshot="2026-01-20 12:00")
    row = email_row(*case)
    assert row["status"] == "Fail"
    assert row["audit_flag"] is None  # never disabled: no flag


def test_active_before_deadline_needs_review(make_case):
    case = make_case(status="Active", snapshot="2026-01-10 12:00")
    assert email_row(*case)["status"] == "Reviewed_Required"


def test_disabled_without_iam_event_needs_review(make_case):
    case = make_case(status="Disabled", disabled={})
    assert email_row(*case)["status"] == "Reviewed_Required"


def test_missing_inventory_record_needs_review(make_case):
    case = make_case(systems=["SSO", "Active Directory", "VPN"])
    row = email_row(*case)
    assert row["status"] == "Reviewed_Required"
    assert row["evidence"] == "Inventory record missing"


def test_employee_summary_takes_worst_result(make_case):
    case = make_case(disabled={
        "Email": "2026-01-10 10:00",
        "SSO": "2026-01-12 10:00",  # late
        "Active Directory": "2026-01-10 10:00",
        "VPN": "2026-01-10 10:00",
    })
    _, summary = assess_deprovisioning(*case)
    row = summary.iloc[0]
    assert row["status"] == "Fail"
    assert (row["pass_count"], row["fail_count"]) == (3, 1)