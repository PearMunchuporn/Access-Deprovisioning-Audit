import re
from pathlib import Path

import pandas as pd
import pytest

from date_styles import load_bytes, run_audit
from test_eee_expected import FILES, POLICY, SAMPLE_FOLDERS, SAMPLE_TYPES

EXPECTED = Path(__file__).resolve().parent / "expected_results"
ENGAGEMENTS = sorted(path.stem for path in EXPECTED.glob("ENG*.csv"))
FINDINGS_FROM_FILES = 31


def engagement_files(engagement):
    for folder in SAMPLE_FOLDERS:
        if not folder.is_dir():
            continue
        found = [
            path for path in sorted(folder.rglob("*"))
            if path.is_file() and path.suffix.lower() in SAMPLE_TYPES
            and not path.name.startswith("~$") and engagement in str(path)
        ]
        if found:
            return found
    raise FileNotFoundError(f"Sample files of {engagement} not found.")


@pytest.fixture(scope="module", params=ENGAGEMENTS)
def audited(request):
    data = {}
    for path in engagement_files(request.param):
        for label, kind in FILES.items():
            if label in path.name:
                data[kind] = load_bytes(path.read_bytes(), path.name, kind)
    assert sorted(data) == sorted(FILES.values())
    return request.param, run_audit(data, POLICY)


def test_every_employee_gives_the_expected_result(audited):
    engagement, reports = audited
    summary = reports["final_summary"].set_index("employee_id")["overall_status"].to_dict()
    found = {}
    for _, row in reports["evidence_consistency"].iterrows():
        found.setdefault(str(row["employee_id"]), set()).add(row["issue"])
    expected = pd.read_csv(EXPECTED / f"{engagement}.csv", dtype=str).fillna("")
    differences = []
    for row in expected.itertuples():
        status = summary.get(row.employee_id, "(not in summary)")
        findings = found.get(row.employee_id, set())
        wanted = {item for item in row.expected_findings.split("; ") if item}
        if status != row.expected_status or findings != wanted:
            differences.append((row.employee_id, status, sorted(findings ^ wanted)))
    assert len(expected) == len(set(summary) | set(found))
    assert differences == []


def test_every_finding_happens_in_every_company(audited):
    _, reports = audited
    assert reports["evidence_consistency"]["issue"].nunique() == FINDINGS_FROM_FILES


def test_company_files_are_not_clean(audited):
    _, reports = audited
    issues = set(reports["evidence_consistency"]["issue"])
    for name in ("Invalid Date or Time", "Record Without ID", "Blank or Invalid Value", "Duplicate Record"):
        assert name in issues