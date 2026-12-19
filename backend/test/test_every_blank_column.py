import pandas as pd
import pytest

from date_styles import run_audit
from src.audit_engine.data_loader import REQUIRED_COLUMNS
from test_eee_expected import POLICY, load_sample

EMPLOYEE = "EEE00001"
BLANK_ALLOWED = {
    "exception_approved_by_id", "exception_approved_by_name",
    "exception_approved_position", "exception_approved_at", "exception_until",
}
CASES = [
    (kind, column)
    for kind, columns in REQUIRED_COLUMNS.items()
    for column in columns
    if column not in BLANK_ALLOWED
]


@pytest.fixture(scope="module")
def eee():
    data = load_sample()
    return data, run_audit(data, POLICY)


def findings_of(reports):
    found = reports["evidence_consistency"]
    return set(zip(found["employee_id"].astype(str), found["issue"], found["details"].astype(str)))


@pytest.mark.parametrize("kind, column", CASES, ids=[f"{k}.{c}" for k, c in CASES])
def test_blank_required_column_always_gives_a_finding(eee, kind, column):
    data, baseline = eee
    changed = {name: frame.copy() for name, frame in data.items()}
    frame = changed[kind]
    rows = frame.index[frame["employee_id"] == EMPLOYEE]
    assert len(rows) > 0
    frame.at[rows[0], column] = None
    reports = run_audit(changed, POLICY)
    new = findings_of(reports) - findings_of(baseline)
    assert new, f"{kind}.{column} was blank but no finding was added"