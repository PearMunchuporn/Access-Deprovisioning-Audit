import pandas as pd
import pytest

from date_styles import run_audit
from rejoin_cases import add_second_leave, rejoin_and_still_working
from test_eee_expected import POLICY, load_sample

EMPLOYEE = "EEE00001"


@pytest.fixture(scope="module")
def eee():
    return load_sample()


def result(data, employee_id):
    reports = run_audit(data, POLICY)
    summary = reports["final_summary"].set_index("employee_id")["overall_status"]
    accounts = reports["consolidated_report"]
    accounts = accounts[accounts["employee_id"] == employee_id]
    findings = reports["evidence_consistency"]
    issues = sorted(set(findings.loc[findings["employee_id"] == employee_id, "issue"]))
    by_leave = {
        day: dict(zip(rows["system"], rows["status"]))
        for day, rows in accounts.groupby("last_working_day")
    }
    flags = set(accounts["audit_flag"].dropna())
    return summary.get(employee_id), by_leave, issues, flags


def test_same_id_same_name_each_leave_uses_its_own_last_working_day(eee):
    status, by_leave, issues, flags = result(add_second_leave(eee, EMPLOYEE), EMPLOYEE)
    assert status == "Pass"
    assert sorted(by_leave) == ["2026-04-14", "2026-10-11"]
    assert all(value == "Pass" for leave in by_leave.values() for value in leave.values())
    assert issues == []
    assert "Disabled Before Last Working Day" not in flags


def test_same_id_new_name(eee):
    data = add_second_leave(eee, EMPLOYEE, new_name="Yaowarat Siam")
    status, by_leave, issues, _ = result(data, EMPLOYEE)
    assert status == "Pass"
    assert len(by_leave) == 2
    assert "Employee Name from HR Differs from IT Ticket File" not in issues


def test_late_second_leave_fails_only_that_leave(eee):
    data = add_second_leave(eee, EMPLOYEE, late_systems=("Email",))
    status, by_leave, _, _ = result(data, EMPLOYEE)
    assert status == "Fail"
    assert by_leave["2026-04-14"]["Email"] == "Pass"
    assert by_leave["2026-10-11"]["Email"] == "Fail"


def test_second_leave_without_disable_does_not_borrow_the_first_leave(eee):
    data = add_second_leave(eee, EMPLOYEE)
    events = data["iam_events"]
    data["iam_events"] = events[~events["event_id"].str.endswith("-R") | (events["system"] != "Email")]
    inventory = data["account_inventory"]
    email = (inventory["employee_id"] == EMPLOYEE) & (inventory["system"] == "Email")
    inventory.loc[email, "account_status"] = "Active"
    status, by_leave, _, _ = result(data, EMPLOYEE)
    assert by_leave["2026-04-14"]["Email"] == "Pass"
    assert by_leave["2026-10-11"]["Email"] == "Fail"
    assert status == "Fail"


@pytest.mark.parametrize("new_name", [None, "Somchai Different"])
def test_new_id_is_another_employee(eee, new_name):
    data = add_second_leave(eee, EMPLOYEE, new_id="EEE09001", new_name=new_name)
    first = result(data, EMPLOYEE)
    second = result(data, "EEE09001")
    assert first[0] == "Pass" and second[0] == "Pass"
    assert list(first[1]) == ["2026-04-14"]
    assert list(second[1]) == ["2026-10-11"]
    assert first[2] == [] and second[2] == []


def test_same_name_but_other_id_did_the_disable_is_not_self_deprovisioning(eee):
    data = add_second_leave(eee, EMPLOYEE, new_id="EEE09001")
    events = data["iam_events"]
    name = eee["staff_termination_register"].set_index("employee_id").at[EMPLOYEE, "employee_name"]
    mine = events["employee_id"] == "EEE09001"
    events.loc[mine, "performed_by_id"] = EMPLOYEE
    events.loc[mine, "performed_by_name"] = name
    second = result(data, "EEE09001")
    assert "Self Deprovisioning" not in second[2]


def test_rejoined_and_still_working_keeps_the_old_leave_result(eee):
    status, by_leave, issues, _ = result(rejoin_and_still_working(eee, EMPLOYEE), EMPLOYEE)
    assert status == "Pass"
    assert set(by_leave["2026-04-14"].values()) == {"Pass"}
    assert "IAM Disabled but Inventory Active" not in issues
    assert "IAM Event Without Ticket" not in issues


def test_enable_without_ticket_is_not_a_disable_without_ticket(eee):
    _, _, issues, _ = result(add_second_leave(eee, EMPLOYEE), EMPLOYEE)
    assert "IAM Event Without Ticket" not in issues