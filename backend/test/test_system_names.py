import pandas as pd
import pytest

from date_styles import run_audit
from src.audit_engine.data_loader import normalize_uploaded_data
from test_eee_expected import POLICY, load_sample

EMPLOYEE = "EEE00001"


@pytest.fixture(scope="module")
def eee():
    return load_sample()


def result(data):
    data = {kind: normalize_uploaded_data(frame) for kind, frame in data.items()}
    reports = run_audit(data, POLICY)
    summary = reports["final_summary"].set_index("employee_id")["overall_status"]
    accounts = reports["consolidated_report"]
    accounts = accounts[accounts["employee_id"] == EMPLOYEE]
    findings = reports["evidence_consistency"]
    issues = sorted(set(findings.loc[findings["employee_id"] == EMPLOYEE, "issue"]))
    return summary[EMPLOYEE], dict(zip(accounts["system"], accounts["status"])), issues


def rename(data, kind, system, new_name):
    data = {k: v.copy() for k, v in data.items()}
    frame = data[kind]
    frame.loc[(frame["employee_id"] == EMPLOYEE) & (frame["system"] == system), "system"] = new_name
    return data


@pytest.mark.parametrize("system, written", [
    ("SSO", "Single Sign-On"),
    ("SSO", "single sign on"),
    ("Email", "E-mail"),
    ("Email", "Mail"),
    ("Active Directory", "AD"),
    ("Active Directory", "active_directory"),
])
@pytest.mark.parametrize("kind", ["iam_events", "account_inventory"])
def test_other_name_of_the_same_system_is_matched(eee, system, written, kind):
    status, systems, issues = result(rename(eee, kind, system, written))
    assert status == "Pass"
    assert systems[system] == "Pass"
    assert issues == []


def add_other_systems(eee, inventory_status):
    data = {k: v.copy() for k, v in eee.items()}
    events = data["iam_events"]
    event = events[(events["employee_id"] == EMPLOYEE) & (events["system"] == "Linux Server")].copy()
    event["event_id"] += "-MY"
    event["system"] = "MySQL"
    event["account_id"] = "mysql-account"
    data["iam_events"] = pd.concat([events, event], ignore_index=True)
    inventory = data["account_inventory"]
    account = inventory[(inventory["employee_id"] == EMPLOYEE) & (inventory["system"] == "Linux Server")].copy()
    account["inventory_id"] += "-SQ"
    account["system"] = "SQL Server"
    account["account_id"] = "sql-account"
    account["account_status"] = inventory_status
    data["account_inventory"] = pd.concat([inventory, account], ignore_index=True)
    return data


def test_mysql_in_iam_and_sql_server_in_inventory_are_different_systems_disabled(eee):
    status, systems, issues = result(add_other_systems(eee, "Disabled"))
    assert status == "Fail"
    assert systems["SQL Server"] == "Reviewed_Required"
    assert "MySQL" not in systems
    assert issues == [
        "Granted System Not Found In Inventory",
        "Inventory Disabled Without Successful IAM Disable",
    ]


def test_mysql_in_iam_and_sql_server_in_inventory_are_different_systems_active(eee):
    status, systems, issues = result(add_other_systems(eee, "Active"))
    assert status == "Fail"
    assert systems["SQL Server"] == "Fail"
    assert issues == ["Granted System Not Found In Inventory"]