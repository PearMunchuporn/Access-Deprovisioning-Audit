"""Edge cases for the deadline rule that the main deprovisioning tests do not cover."""

import pandas as pd

from src.audit_engine.assessment_access_disabled import assess_deprovisioning


def email_row(hr, inventory, events):
    detail, _ = assess_deprovisioning(hr, inventory, events)
    return detail[detail["system"] == "Email"].iloc[0]


def test_failed_disable_does_not_count_when_account_is_active(make_case):
    """A Failed disable is ignored: the account is still Active after the deadline."""
    hr, inventory, events = make_case(
        status="Active", disabled={"Email": "2026-01-10 10:00"},
    )
    events["event_status"] = "Failed"
    row = email_row(hr, inventory, events)
    assert row["status"] == "Fail"
    assert row["audit_flag"] is None


def test_failed_disable_does_not_count_when_account_is_disabled(make_case):
    """Inventory says Disabled, but the only IAM disable failed: no evidence."""
    hr, inventory, events = make_case(disabled={"Email": "2026-01-10 10:00"})
    events["event_status"] = "Failed"
    assert email_row(hr, inventory, events)["status"] == "Reviewed_Required"


def test_disabled_before_last_working_day_but_still_active_fails(make_case):
    """An early disable does not count toward the deadline. The account is
    Active after the deadline, so it fails. A Fail is never lowered."""
    case = make_case(
        last_working_day="2026-01-05", termination="2026-01-10",
        status="Active", disabled={"Email": "2026-01-03 10:00"},
    )
    row = email_row(*case)
    assert row["status"] == "Fail"
    assert row["audit_flag"] == "Disabled Before Last Working Day"


def test_snapshot_taken_before_the_disable_needs_review(make_case):
    """Inventory shows Disabled at 08:00, but IAM disabled it at 10:00."""
    case = make_case(
        disabled={"Email": "2026-01-10 10:00"}, snapshot="2026-01-10 08:00",
    )
    assert email_row(*case)["status"] == "Reviewed_Required"


def test_active_inventory_after_deadline_fails_even_with_iam_disable(make_case):
    """IAM disabled the account on time, but a snapshot after the deadline
    still shows Active: the leaver may still get in, so it is a Fail."""
    case = make_case(status="Active", disabled={"Email": "2026-01-10 10:00"})
    assert email_row(*case)["status"] == "Fail"


def test_active_inventory_before_deadline_with_iam_disable_needs_review(make_case):
    """Snapshot taken before the deadline: still in time, but the two files disagree."""
    case = make_case(
        status="Active", disabled={"Email": "2026-01-10 10:00"}, snapshot="2026-01-10 12:00",
    )
    assert email_row(*case)["status"] == "Reviewed_Required"


def test_two_accounts_in_one_system_are_audited_separately(make_case):
    hr, inventory, events = make_case(disabled={"Email": "2026-01-10 10:00"})
    extra = inventory[inventory["system"] == "Email"].assign(account_id="acc-Email-2")
    inventory = pd.concat([inventory, extra], ignore_index=True)
    detail, _ = assess_deprovisioning(hr, inventory, events)
    email = detail[detail["system"] == "Email"].set_index("account_id")["status"]
    assert email.to_dict() == {"acc-Email": "Pass", "acc-Email-2": "Reviewed_Required"}


def test_same_account_listed_twice_needs_review(make_case):
    hr, inventory, events = make_case(disabled={"Email": "2026-01-10 10:00"})
    extra = inventory[inventory["system"] == "Email"]
    inventory = pd.concat([inventory, extra], ignore_index=True)
    row = email_row(hr, inventory, events)
    assert row["status"] == "Reviewed_Required"
    assert row["evidence"].startswith("Multiple inventory records")


def test_same_day_termination_late_disable_has_no_flag(make_case):
    """last_working_day equals the termination date: a late disable fails,
    but gets no flag because the deadline is obvious."""
    case = make_case(disabled={"Email": "2026-01-11 10:00"})
    row = email_row(*case)
    assert row["status"] == "Fail"
    assert row["audit_flag"] is None


def test_utc_event_time_is_compared_in_thai_time(make_case):
    """18:00 UTC on the last working day is 01:00 the next day in Thai time."""
    hr, inventory, events = make_case(
        last_working_day="2026-01-05", termination="2026-01-10",
        disabled={"Email": "2026-01-05 10:00"},
    )
    events["event_timestamp"] = "2026-01-05 18:00+00:00"
    assert email_row(hr, inventory, events)["status"] == "Fail"