"""The EEE sample (one leaver per case) gives the expected result for every case.

Data: the EEE files in sample_files/input or Sample_Data. Expected: test/eee_expected.csv.
Policy: HR record 18:00, ticket 2 h, privileged 20:00, normal 23:59,
Staff Badge + Fingerprint required.
"""

from pathlib import Path

import pandas as pd

from src.audit_engine.consolidated_audit_report import generate_audit_report
from src.audit_engine.data_loader import load_uploaded_file
from src.audit_engine.ticket_note_interpreter import interpret_tickets

BACKEND = Path(__file__).resolve().parents[1]
# Where the EEE sample files may be. Files of other engagements in the same
# folder are skipped: only paths with "EEE" or "ENG005" in the name are used.
SAMPLE_FOLDERS = [
    BACKEND / "sample_files" / "input",
    BACKEND / "Sample_Data",
    BACKEND.parent / "Sample_Data",
]
SAMPLE_TYPES = {".csv", ".xlsx", ".xls"}
FILES = {
    "Staff Termination Register": "staff_termination_register",
    "IT Tickets": "it_action_tickets",
    "IAM Events": "iam_events",
    "Account Inventory": "account_inventory",
}
POLICY = {
    "HrRecordDeadline": "18:00", "TicketOpenHours": 2,
    "PrivilegedDeadline": "20:00", "NormalDeadline": "23:59",
    "StaffBadgeRequired": True, "FingerprintRequired": True, "FaceScanRequired": False,
}


def eee_files():
    for folder in SAMPLE_FOLDERS:
        if not folder.is_dir():
            continue
        found = [
            path for path in sorted(folder.rglob("*"))
            if path.is_file() and path.suffix.lower() in SAMPLE_TYPES
            and not path.name.startswith("~$")  # Excel lock file of an open workbook
            and ("EEE" in str(path) or "ENG005" in str(path))
        ]
        if found:
            return found
    searched = ", ".join(str(folder) for folder in SAMPLE_FOLDERS)
    raise FileNotFoundError(f"EEE sample files not found. Searched: {searched}")


def load_sample():
    data = {}
    for path in eee_files():
        for label, kind in FILES.items():
            if label in path.name:
                with open(path, "rb") as file:
                    data[kind] = load_uploaded_file(file, path.name, kind)
    missing = [label for label, kind in FILES.items() if kind not in data]
    if missing:
        raise FileNotFoundError(f"EEE sample file missing: {', '.join(missing)}")
    return data


def test_every_eee_case_gives_the_expected_result():
    data = load_sample()
    interpretation = interpret_tickets(data["it_action_tickets"], data["account_inventory"])
    reports = generate_audit_report(
        hr=data["staff_termination_register"],
        tickets=data["it_action_tickets"],
        inventory=data["account_inventory"],
        events=data["iam_events"],
        ticket_interpretation=interpretation,
        policy=POLICY,
    )
    summary = reports["final_summary"].set_index("employee_id")["overall_status"]
    findings = reports["evidence_consistency"]

    expected = pd.read_csv(BACKEND / "test" / "eee_expected.csv").fillna("")
    differences = []
    for _, row in expected.iterrows():
        status = summary.get(row["employee_id"], "(not in summary)")
        found = sorted(set(findings.loc[findings["employee_id"] == row["employee_id"], "issue"]))
        wanted = sorted(item for item in row["expected_findings"].split("; ") if item)
        if status != row["expected_status"] or found != wanted:
            differences.append((row["employee_id"], row["case"], status, found))

    assert differences == []