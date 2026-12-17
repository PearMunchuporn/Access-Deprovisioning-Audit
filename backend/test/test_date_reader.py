import io
from datetime import datetime

import pandas as pd
import pytest

from date_styles import (
    load_bytes, outcome, restyle, run_audit, to_csv_bytes, to_xlsx_bytes,
)
from src.audit_engine.assessment_access_disabled import assess_deprovisioning
from src.audit_engine.data_quality import review_data
from src.audit_engine.thai_time import file_order, read_value, standardize_dates
from test_eee_expected import POLICY, load_sample

TS = "2026-10-27T20:00:00+07:00"


@pytest.mark.parametrize("raw", [
    "2026-10-27T20:00:00+07:00",
    "2026-10-27T13:00:00Z",
    "2026-10-27T13:00:00z",
    "2026-10-27 13:00:00 UTC",
    "2026-10-27T13:00:00+00:00",
    "2026-10-27 13:00:00+0000",
    "2026-10-27T20:00:00+0700",
    "2026-10-27 20:00",
    "2026-10-27 20:00:00",
    "2026/10/27 20:00:00",
    "27/10/2026 20:00",
    "27-10-2026 20:00:00",
    "27.10.2026 20:00",
    "27/10/2569 20:00",
    "27/10/2569 20.00 น.",
    "2569-10-27 20:00:00",
    "27 ต.ค. 2569 20:00",
    "27 ตุลาคม 2569 20:00",
    "๒๗/๑๐/๒๕๖๙ ๒๐:๐๐",
    "27/10/69 20:00",
    "27-Oct-2026 20:00",
    "27 Oct 2026 8:00 PM",
    "Oct 27, 2026 8:00 pm",
    "\u00a02026-10-27 20:00\u200b ",
    "  2026-10-27   20:00  ",
])
def test_timestamp_forms_read_to_thai_time(raw):
    assert read_value(raw, "timestamp") == (TS, None)


def test_us_month_first_timestamp():
    assert read_value("10/27/2026 8:00 PM", "timestamp") == (TS, None)


@pytest.mark.parametrize("raw, expected", [
    ("2026-10-27T18:00:00Z", "2026-10-28T01:00:00+07:00"),
    ("2026-12-31T20:00:00Z", "2027-01-01T03:00:00+07:00"),
    ("2026-10-27 20:00:00.123", "2026-10-27T20:00:00.123000+07:00"),
    ("2026-10-27 12:00 AM", "2026-10-27T00:00:00+07:00"),
    ("2026-10-27 12:30 PM", "2026-10-27T12:30:00+07:00"),
])
def test_timestamp_edges(raw, expected):
    assert read_value(raw, "timestamp") == (expected, None)


@pytest.mark.parametrize("raw", [
    "2026-10-27", "27/10/2026", "2026-10-27 00:00:00", "27/10/2569", "2569-10-27",
    "27 ต.ค. 2569", "27 ตุลาคม 2569", "๒๗/๑๐/๒๕๖๙", "27/10/69", "27-Oct-2026",
    "Oct 27, 2026", "27.10.2026", "2026/10/27", "2026-10-27T00:00:00+07:00",
])
def test_date_forms(raw):
    assert read_value(raw, "date") == ("2026-10-27", None)


@pytest.mark.parametrize("raw, expected", [
    ("29/02/2028", "2028-02-29"),
    ("31/12/2026", "2026-12-31"),
    ("01/01/2027", "2027-01-01"),
])
def test_calendar_edges(raw, expected):
    assert read_value(raw, "date") == (expected, None)


@pytest.mark.parametrize("raw, kind", [
    ("1,ldslfsd", "date"), ("46000", "date"), ("46000.5", "timestamp"),
    ("31/02/2026", "date"), ("29/02/2027", "date"), ("2026-13-01", "date"),
    ("32/01/2026", "date"), ("27/10/2026 25:00", "timestamp"),
    ("27/10/2026 20:61", "timestamp"), ("13:00 PM 27/10/2026", "timestamp"),
    ("next Monday", "date"), ("-", "date"), ("N/A", "timestamp"),
    ("27/10/1850", "date"), ("27/10/50", "date"),
])
def test_unreadable_values_are_not_guessed(raw, kind):
    standard, problem = read_value(raw, kind)
    assert standard is None
    assert "not a date" in problem


@pytest.mark.parametrize("raw", ["2026-10-27", "27/10/2026", "27 ต.ค. 2569", "Oct 27, 2026"])
def test_timestamp_without_time_is_not_guessed(raw):
    standard, problem = read_value(raw, "timestamp")
    assert standard is None
    assert "no time" in problem


@pytest.mark.parametrize("raw", ["", "   ", None, float("nan"), "\u00a0"])
def test_blank_is_blank_not_invalid(raw):
    assert read_value(raw, "date") == (None, None)


@pytest.mark.parametrize("values, order", [
    (["03/04/2026", "13/05/2026"], "dmy"),
    (["03/04/2026", "05/13/2026"], "mdy"),
    (["03/04/2026", "05/06/2026"], "dmy"),
    (["13/05/2026", "05/13/2026"], "conflict"),
    (["2026-04-03", "27 ต.ค. 2569"], "dmy"),
])
def test_day_month_order_comes_from_the_whole_file(values, order):
    assert file_order(values) == order


def test_order_is_used_for_the_unclear_values():
    assert read_value("03/04/2026", "date", "dmy") == ("2026-04-03", None)
    assert read_value("03/04/2026", "date", "mdy") == ("2026-03-04", None)


def test_conflicting_file_keeps_only_values_that_are_clear():
    frame = pd.DataFrame({"last_working_day": ["13/05/2026", "05/13/2026", "03/04/2026"]})
    standard, problems = standardize_dates(frame)
    assert list(standard["last_working_day"]) == ["2026-05-13", "2026-05-13", None]
    assert list(problems) == [(2, "last_working_day")]
    assert "day/month and month/day" in problems[(2, "last_working_day")]


def test_other_columns_are_not_touched():
    frame = pd.DataFrame({"employee_id": ["0012"], "last_working_day": ["27/10/2569"]})
    standard, problems = standardize_dates(frame)
    assert standard.at[0, "employee_id"] == "0012"
    assert standard.at[0, "last_working_day"] == "2026-10-27"
    assert problems == {}


def one_leaver(disabled, account_type="Privileged", lwd="2026-03-10", snapshot="2026-03-12T08:00:00+07:00"):
    hr = pd.DataFrame([{
        "hr_record_id": "HR-1", "employee_id": "E1", "employee_name": "Test Person",
        "termination_effective_at": lwd, "last_working_day": lwd,
    }])
    inventory = pd.DataFrame([{
        "inventory_id": f"INV-{system}", "employee_id": "E1", "employee_name": "Test Person",
        "system": system, "account_id": f"acc-{system}", "account_status": "Disabled",
        "last_updated_at": snapshot, "snapshot_at": snapshot,
        "account_type": account_type if system == "GitHub" else "Normal", "access_type": "Logical",
    } for system in ("Active Directory", "Email", "GitHub")])
    events = pd.DataFrame([{
        "event_id": f"EV-{system}", "employee_id": "E1", "account_id": f"acc-{system}",
        "system": system, "action": "Disable",
        "event_timestamp": disabled if system == "GitHub" else "2026-03-10T15:00:00+07:00",
        "event_status": "Success", "ticket_id": "T-1",
    } for system in ("Active Directory", "Email", "GitHub")])
    tickets = pd.DataFrame(columns=["ticket_id", "employee_id", "hr_record_id"])
    frames, issues, _ = review_data(hr, tickets, events, inventory)
    detail, _ = assess_deprovisioning(
        frames["staff_termination_register"], frames["account_inventory"],
        frames["iam_events"], policy=POLICY,
    )
    return detail.set_index("system").loc["GitHub"], issues


@pytest.mark.parametrize("disabled, expected", [
    ("2026-03-10T19:59:59+07:00", "Pass"),
    ("2026-03-10T20:00:00+07:00", "Pass"),
    ("2026-03-10T20:00:59+07:00", "Pass"),
    ("2026-03-10T20:01:00+07:00", "Fail"),
    ("2026-03-10T12:59:59Z", "Pass"),
    ("2026-03-10T13:00:59Z", "Pass"),
    ("2026-03-10T13:01:00Z", "Fail"),
    ("2026-03-10 20:00:59", "Pass"),
    ("2026-03-10 20:01", "Fail"),
    ("10/03/2569 20.00 น.", "Pass"),
    ("03/10/2026 8:01:00 PM", "Fail"),
])
def test_privileged_deadline_boundary_in_every_form(disabled, expected):
    row, _ = one_leaver(disabled)
    assert row["status"] == expected


@pytest.mark.parametrize("disabled, expected", [
    ("2026-03-10T23:59:59+07:00", "Pass"),
    ("2026-03-11T00:00:00+07:00", "Fail"),
    ("2026-03-10T16:59:59Z", "Pass"),
    ("2026-03-10T17:00:00Z", "Fail"),
])
def test_normal_deadline_boundary(disabled, expected):
    row, _ = one_leaver(disabled, account_type="Normal")
    assert row["status"] == expected


def test_time_without_zone_is_thai_time_not_utc():
    row, _ = one_leaver("2026-03-10 19:00")
    assert row["status"] == "Pass"
    assert str(row["disabled_at"]).startswith("2026-03-10 12:00:00+00:00")


@pytest.mark.parametrize("raw", ["2026-03-10", "1,ldslfsd", "46000", "10 March"])
def test_unreadable_event_time_is_review_with_the_raw_value(raw):
    row, issues = one_leaver(raw)
    assert row["status"] == "Reviewed_Required"
    found = [issue for issue in issues if issue["issue"] == "Invalid Date or Time"]
    assert len(found) == 1
    assert found[0]["columns"] == ["event_timestamp"]
    assert f"'{raw}'" in found[0]["problem"]
    assert found[0]["file"] == "IAM Events"


@pytest.mark.parametrize("raw", ["1,ldslfsd", "31/02/2026"])
def test_unreadable_last_working_day_is_review_not_blank_finding(raw):
    hr = pd.DataFrame([{
        "hr_record_id": "HR-1", "employee_id": "E1", "employee_name": "Test Person",
        "termination_effective_at": "2026-03-10", "last_working_day": raw,
    }])
    empty = pd.DataFrame(columns=["employee_id", "system", "account_id"])
    tickets = pd.DataFrame(columns=["ticket_id", "employee_id", "hr_record_id"])
    _, issues, _ = review_data(hr, tickets, empty.assign(event_id=[]), empty.assign(inventory_id=[]))
    names = [issue["issue"] for issue in issues]
    assert names == ["Invalid Date or Time"]


def test_blank_value_keeps_its_own_finding():
    row, issues = one_leaver("")
    names = {issue["issue"] for issue in issues}
    assert "Invalid Date or Time" not in names
    assert "Blank or Invalid Value" in names


def eee_original():
    return load_sample()


@pytest.fixture(scope="module")
def eee_baseline():
    data = eee_original()
    return data, outcome(run_audit(data, POLICY))


def restyled(data, style, chooser=None):
    return {kind: restyle(frame, style, chooser) for kind, frame in data.items()}


def through_files(data, writer, extension):
    return {
        kind: load_bytes(writer(frame), f"file{extension}", kind)
        for kind, frame in data.items()
    }


@pytest.mark.parametrize("style", [
    "iso", "utc", "utc_offset", "plain", "thai", "thai_text", "thai_digits",
    "us", "us_long", "dot",
])
def test_eee_gives_the_same_result_in_every_company_format(eee_baseline, style):
    data, expected = eee_baseline
    files = through_files(restyled(data, style), to_csv_bytes, ".csv")
    assert outcome(run_audit(files, POLICY)) == expected


def test_eee_gives_the_same_result_from_excel_date_cells(eee_baseline):
    data, expected = eee_baseline
    files = through_files(restyled(data, "excel"), to_xlsx_bytes, ".xlsx")
    assert outcome(run_audit(files, POLICY)) == expected


def test_eee_gives_the_same_result_with_formats_mixed_row_by_row(eee_baseline):
    data, expected = eee_baseline
    styles = ["iso", "utc", "plain", "thai", "thai_text", "thai_digits", "dot", "utc_offset"]
    files = through_files(
        restyled(data, None, lambda position: styles[position % len(styles)]),
        to_csv_bytes, ".csv",
    )
    assert outcome(run_audit(files, POLICY)) == expected


def test_excel_date_cell_and_datetime_cell():
    frame = pd.DataFrame([{
        "hr_record_id": "HR-1", "employee_id": "0012", "employee_name": "Test Person",
        "termination_effective_at": datetime(2026, 10, 27),
        "last_working_day": datetime(2026, 10, 27),
        "department": "IT", "position": "Dev",
        "hr_submitted_at": datetime(2026, 10, 27, 0, 0),
        "hr_submitted_by_id": "H1", "hr_submitted_by_name": "HR Person",
        "exception_approved_by_id": None, "exception_approved_by_name": None,
        "exception_approved_position": None, "exception_approved_at": None,
        "exception_until": None,
    }])
    loaded = load_bytes(to_xlsx_bytes(frame), "file.xlsx", "staff_termination_register")
    assert loaded.at[0, "employee_id"] == "0012"
    assert loaded.at[0, "last_working_day"] == "2026-10-27"
    assert loaded.at[0, "hr_submitted_at"] == "2026-10-27 00:00:00"


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-8", "cp874"])
def test_csv_in_thai_encodings(encoding):
    frame = pd.DataFrame([{
        "hr_record_id": "HR-1", "employee_id": "E1", "employee_name": "สมชาย ใจดี",
        "termination_effective_at": "27 ต.ค. 2569", "last_working_day": "27 ต.ค. 2569",
        "department": "บัญชี", "position": "พนักงาน",
        "hr_submitted_at": "27/10/2569 10.00 น.", "hr_submitted_by_id": "H1",
        "hr_submitted_by_name": "ฝ่ายบุคคล", "exception_approved_by_id": "",
        "exception_approved_by_name": "", "exception_approved_position": "",
        "exception_approved_at": "", "exception_until": "",
    }])
    loaded = load_bytes(to_csv_bytes(frame, encoding=encoding), "file.csv", "staff_termination_register")
    assert loaded.at[0, "employee_name"] == "สมชาย ใจดี"
    standard, problems = standardize_dates(loaded)
    assert standard.at[0, "last_working_day"] == "2026-10-27"
    assert standard.at[0, "hr_submitted_at"] == "2026-10-27T10:00:00+07:00"
    assert problems == {}


def test_csv_that_is_not_text_is_rejected_with_a_clear_message():
    with pytest.raises(ValueError, match="CSV"):
        load_bytes(b"EngagementId,ENG900,Test\n" + bytes(range(128, 256)), "file.csv",
                   "staff_termination_register")