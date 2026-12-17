"""Upload validation: metadata row, required columns, IDs and dates."""

import io

import pytest

from src.audit_engine.data_loader import load_uploaded_file

HR_HEADER = (
    "hr_record_id,employee_id,employee_name,termination_effective_at,last_working_day,"
    "department,position,hr_submitted_at,hr_submitted_by_id,hr_submitted_by_name,"
    "exception_approved_by_id,exception_approved_by_name,exception_approved_position,"
    "exception_approved_at,exception_until"
)
# HR record time and person, no late disable approval.
HR_EXTRA = ",IT,Developer,2026-01-05 09:00,HR001,Siam Chidlom,,,,,"

INVENTORY_HEADER = (
    "inventory_id,employee_id,employee_name,system,account_id,account_status,"
    "last_updated_at,snapshot_at,account_type,access_type"
)


def csv_file(*lines, engagement='EngagementId,ENG003,"CCC Example"'):
    return io.BytesIO(("\n".join([engagement, *lines]) + "\n").encode("utf-8"))


def load(*lines, **kwargs):
    return load_uploaded_file(
        csv_file(*lines, **kwargs), "register.csv",
        "staff_termination_register", return_metadata=True,
    )


def test_valid_file_loads_with_metadata():
    data, metadata = load(HR_HEADER, "HR-1,E1,Ann,2026-01-10,2026-01-05" + HR_EXTRA)
    assert len(data) == 1
    assert metadata == {"engagement_id": "ENG003", "client_name": "CCC Example"}


def test_missing_engagement_row_is_rejected():
    with pytest.raises(ValueError, match="A1"):
        load("HR-1,E1,Ann,2026-01-10,2026-01-05" + HR_EXTRA, engagement=HR_HEADER)


def test_missing_required_column_is_rejected():
    header = HR_HEADER.replace("hr_submitted_at,", "")
    with pytest.raises(ValueError, match="hr_submitted_at"):
        load(header, "HR-1,E1,Ann,2026-01-10,2026-01-05,IT,Developer,HR001,Siam Chidlom,,,,,")



def test_duplicate_id_is_kept_not_rejected():
    data, _ = load(
        HR_HEADER,
        "HR-1,E1,Ann,2026-01-10,2026-01-05" + HR_EXTRA,
        "HR-1,E2,Bob,2026-01-10,2026-01-05" + HR_EXTRA,
    )
    assert list(data["employee_id"]) == ["E1", "E2"]


def test_last_working_day_after_termination_is_kept_not_rejected():
    data, _ = load(HR_HEADER, "HR-1,E1,Ann,2026-01-10,2026-01-12" + HR_EXTRA)
    assert list(data["employee_id"]) == ["E1"]


def test_same_employee_can_appear_twice_after_rehire():
    data, _ = load(
        HR_HEADER,
        "HR-1,E1,Ann,2025-01-10,2025-01-10" + HR_EXTRA,
        "HR-2,E1,Ann,2026-01-10,2026-01-10" + HR_EXTRA,
    )
    assert list(data["employee_id"]) == ["E1", "E1"]


def test_unsupported_file_type_is_rejected():
    with pytest.raises(ValueError, match="Unsupported file format"):
        load_uploaded_file(io.BytesIO(b"x"), "register.pdf", "staff_termination_register")

def load_inventory(*rows):
    return load_uploaded_file(
        csv_file(INVENTORY_HEADER, *rows), "inventory.csv", "account_inventory",
    )


def test_inventory_types_are_read():
    data = load_inventory(
        "INV-1,E1,Ann,GitHub,ann,Disabled,,2026-01-06 08:00,privileged,logical",
        "INV-2,E1,Ann,Server Room,SR-1,Disabled,,2026-01-06 08:00,Privileged,Physical",
    )
    assert list(data["account_type"]) == ["Privileged", "Privileged"]
    assert list(data["access_type"]) == ["Logical", "Physical"]

    assert list(data["system"]) == ["GitHub", "Server Room"]


def test_bad_account_type_is_kept_not_rejected():
    data = load_inventory("INV-1,E1,Ann,GitHub,ann,Disabled,,2026-01-06 08:00,Admin,Logical")
    assert list(data["account_id"]) == ["ann"]


def test_blank_access_type_is_kept_not_rejected():
    data = load_inventory("INV-1,E1,Ann,Fingerprint,FP-1,Disabled,,2026-01-06 08:00,Normal,")
    assert list(data["account_id"]) == ["FP-1"]