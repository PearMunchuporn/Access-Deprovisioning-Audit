"""last_working_day after the termination date: its own finding, not a rejection."""

import pandas as pd

from src.audit_engine.data_quality import review_data

TICKET_COLUMNS = ["ticket_id", "employee_id", "employee_name", "hr_record_id"]


def issues_for(make_case, last_working_day, termination="2026-01-10"):
    hr, inventory, events = make_case(
        last_working_day=last_working_day, termination=termination,
        disabled={"Email": "2026-01-10 10:00"},
    )
    tickets = pd.DataFrame(columns=TICKET_COLUMNS)
    frames, issues, _ = review_data(hr, tickets, events, inventory)
    found = {issue["issue"] for issue in issues if issue["columns"] == ["last_working_day"]}
    return found, frames


def test_last_working_day_after_termination_has_its_own_finding(make_case):
    found, frames = issues_for(make_case, last_working_day="2026-01-12")
    assert found == {"Last Working Day After Termination Date"}
    assert list(frames["staff_termination_register"]["employee_id"]) == ["E1"]


def test_blank_last_working_day_is_blank_or_invalid_value(make_case):
    found, _ = issues_for(make_case, last_working_day="")
    assert found == {"Blank or Invalid Value"}


def test_last_working_day_on_or_before_termination_has_no_finding(make_case):
    assert issues_for(make_case, last_working_day="2026-01-10")[0] == set()
    assert issues_for(make_case, last_working_day="2026-01-05")[0] == set()