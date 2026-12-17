import io
import re
from datetime import date, datetime, time
from pathlib import Path

import pandas as pd

from src.audit_engine.thai_time import local_day_start


REQUIRED_COLUMNS = {
    "staff_termination_register": [
        "hr_record_id", "employee_id", "employee_name",
        "termination_effective_at", "last_working_day",
        "department", "position",
        "hr_submitted_at", "hr_submitted_by_id", "hr_submitted_by_name",
        "exception_approved_by_id", "exception_approved_by_name",
        "exception_approved_position", "exception_approved_at",
        "exception_until",
    ],
    "it_action_tickets": [
        "ticket_id", "employee_id", "employee_name", "hr_record_id",
        "ticket_type", 
        "ticket_status",   "completed_at",
        "closure_note",
        "created_at", "created_by_id", "created_by_name",
        "closed_by_id", "closed_by_name",
    ],
    "iam_events": [
        "event_id", "employee_id", "account_id", "system", "action",
        "event_timestamp", "event_status", "ticket_id",
        "performed_by_id", "performed_by_name",
    ],
    "account_inventory": [
        "inventory_id", "employee_id", "employee_name", "system",
        "account_id", "account_status", "last_updated_at", "snapshot_at",
        "account_type", "access_type",
    ],
}


ALLOWED_VALUES = {
    "account_inventory": {
        "account_type": ["Normal", "Privileged"],
        "access_type": ["Logical", "Physical"],
    },
}

ALLOWED_FILE_FORMAT = {".xlsx", ".xls", ".csv"}

IDENTIFIER_COLUMNS = {
    "hr_record_id", "employee_id", "employee_name", "ticket_id",
    "event_id", "account_id", "system", "action", "event_status",
    "account_status", "ticket_status", "inventory_id",
    "hr_submitted_by_id", "exception_approved_by_id", "created_by_id",
    "closed_by_id", "performed_by_id", "account_type", "access_type",
}



CSV_ENCODINGS = ("utf-8-sig", "cp874")


def _file_bytes(uploaded_file):
    uploaded_file.seek(0)
    data = uploaded_file.read()
    uploaded_file.seek(0)
    return data if isinstance(data, bytes) else str(data).encode("utf-8")


def _csv_text(uploaded_file):
    data = _file_bytes(uploaded_file)
    for encoding in CSV_ENCODINGS:
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError(
        "The CSV file cannot be read. Save it as CSV UTF-8 and upload again."
    )


def _read_csv(uploaded_file, **options):
    return pd.read_csv(io.StringIO(_csv_text(uploaded_file)), dtype=str, **options)


def _cell_text(cell):
    value = cell.value
    if value is None:
        return None
    if isinstance(value, datetime):
        number_format = str(cell.number_format or "").lower()
        has_time = any(mark in number_format for mark in ("h", "s", "am/pm"))
        if not has_time and value.time() == time(0, 0):
            return value.date().isoformat()
        return value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, time):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _read_xlsx(uploaded_file, header_row):
    from openpyxl import load_workbook

    workbook = load_workbook(
        io.BytesIO(_file_bytes(uploaded_file)), read_only=True, data_only=True
    )
    try:
        sheet = workbook.worksheets[0]
        rows = [[_cell_text(cell) for cell in row] for row in sheet.iter_rows()]
    finally:
        workbook.close()

    if header_row is None:
        width = max((len(row) for row in rows[:1]), default=0)
        return pd.DataFrame(rows[:1], columns=range(width), dtype=object)

    if len(rows) <= header_row:
        return pd.DataFrame()
    header = rows[header_row]
    body = [
        row + [None] * (len(header) - len(row))
        for row in rows[header_row + 1:]
        if any(value not in (None, "") for value in row)
    ]
    columns = [
        f"Unnamed: {position}" if name in (None, "") else str(name)
        for position, name in enumerate(header)
    ]
    return pd.DataFrame([row[:len(columns)] for row in body], columns=columns, dtype=object)


def _read_table(uploaded_file, extension, header_row):
    if extension == ".csv":
        if header_row is None:
            return _read_csv(uploaded_file, header=None, nrows=1)
        return _read_csv(uploaded_file, header=header_row)
    if extension == ".xlsx":
        return _read_xlsx(uploaded_file, header_row)
    uploaded_file.seek(0)
    if header_row is None:
        return pd.read_excel(uploaded_file, header=None, nrows=1, dtype=str)
    return pd.read_excel(uploaded_file, header=header_row, dtype=str)


def read_engagement_metadata(uploaded_file, extension):
    """Read A1:C1 metadata: EngagementId | value | Client Name."""
    first_row = _read_table(uploaded_file, extension, None)

    if first_row.empty or first_row.shape[1] < 3:
        raise ValueError(
            "File metadata is missing. Expected A1=EngagementId (Field Name), "
            "B1=Engagement ID, and C1=Client Name."
        )

    label = str(first_row.iat[0, 0] or "").strip()
    engagement_id = str(first_row.iat[0, 1] or "").strip()
    client_name = str(first_row.iat[0, 2] or "").strip()

    if label.casefold() != "engagementid":
        raise ValueError(
            "Invalid file metadata in A1. Expected 'EngagementId'."
        )

    if not engagement_id or engagement_id.casefold() == "nan":
        raise ValueError("EngagementId value in B1 is required.")

    if not client_name or client_name.casefold() == "nan":
        raise ValueError("Client Name in C1 is required.")

    return {
        "engagement_id": engagement_id,
        "client_name": client_name,
    }


def validate_columns(dataframe, dataset_type):
    """Validate required columns for an uploaded dataset."""
    if dataset_type not in REQUIRED_COLUMNS:
        raise ValueError(f"Unknown dataset type: {dataset_type}")

    missing_columns = [
        column for column in REQUIRED_COLUMNS[dataset_type]
        if column not in dataframe.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns in {dataset_type}: "
            f"{', '.join(missing_columns)}"
        )

    return dataframe


def _normalize_identifier(value):
    if pd.isna(value):
        return value

    if isinstance(value, float) and value.is_integer():
        return str(int(value))

    value = str(value).strip()

    if value.endswith(".0") and value[:-2].isdigit():
        value = value[:-2]

    return value


def normalize_uploaded_data(dataframe):
    """Normalize whitespace and identifier types before reconciliation."""
    dataframe = dataframe.copy()

    for column in dataframe.columns:
        if column in IDENTIFIER_COLUMNS:
            dataframe[column] = dataframe[column].map(
                _normalize_identifier
            )
        elif dataframe[column].dtype == object:
            dataframe[column] = dataframe[column].map(
                lambda value: value.strip()
                if isinstance(value, str) else value
            )

    canonical_values = {
        "system": {
            "email": "Email",
            "e mail": "Email",
            "mail": "Email",
            "sso": "SSO",
            "single sign on": "SSO",
            "active directory": "Active Directory",
            "ad": "Active Directory",
            "vpn": "VPN",
        },
      
        "action": {
            "disable": "Disable",
            "disabled": "Disable",
            "inactive": "Disable",
            "deactivate": "Disable",
            "deactivated": "Disable",
            "revoke": "Disable",
            "revoked": "Disable",
            "remove": "Disable",
            "removed": "Disable",
            "deprovision": "Disable",
            "deprovisioned": "Disable",
            "terminate": "Disable",
            "terminated": "Disable",
            "enable": "Enable",
            "password reset": "Password Reset",
            "reset password": "Password Reset",
            "pwd reset": "Password Reset",
            "credential reset": "Password Reset",
        },
        "event_status": {
            "success": "Success",
            "failed": "Failed",
            "failure": "Failed",
        },
 
        "account_status": {
            "active": "Active",
            "enabled": "Active",
            "disabled": "Disabled",
            "inactive": "Disabled",
            "deactivated": "Disabled",
            "suspended": "Disabled",
            "revoked": "Disabled",
            "removed": "Disabled",
            "deprovisioned": "Disabled",
            "terminated": "Disabled",
        },
        "account_type": {
            "normal": "Normal",
            "privileged": "Privileged",
        },
        "access_type": {
            "logical": "Logical",
            "physical": "Physical",
        },
    }

    for column, values in canonical_values.items():
        if column in dataframe.columns:
            dataframe[column] = dataframe[column].map(
          
                lambda value: values.get(
                    re.sub(r"[\s_-]+", " ", str(value).strip().lower()), value
                )
                if not pd.isna(value) else value
            )

    return dataframe


def _join_rows(rows):
    """[9] -> '9', [9, 14] -> '9 and 14', [9, 14, 20] -> '9, 14 and 20'."""
    texts = [str(row) for row in rows]
    if len(texts) <= 1:
        return "".join(texts)
    return ", ".join(texts[:-1]) + " and " + texts[-1]


def _check_duplicate_ids(dataframe, column, dataset_type):
    """The first column of each file is the row ID and must be unique.

    Row numbers are Excel row numbers: row 1 is the EngagementId line,
    row 2 is the header, so the first data row is row 3.
    """
    keys = dataframe[column].map(
        lambda value: None if _is_blank(value)
        else " ".join(str(value).split()).casefold()
    )

    rows_by_key = {}
    for position, key in enumerate(keys):

        if key is None:
            continue
        rows_by_key.setdefault(key, []).append(position + 3)

    messages = []
    for key, rows in rows_by_key.items():
        if len(rows) > 1:
            first_position = rows[0] - 3
            value = dataframe[column].iloc[first_position]
            messages.append(
                f"{column} {value} is duplicated at rows {_join_rows(rows)}"
            )

    if messages:
        shown = messages[:5]
        extra = (
            f" (and {len(messages) - 5} more duplicated values)"
            if len(messages) > 5 else ""
        )
        raise ValueError(
            f"Duplicate IDs found in {dataset_type}: "
            + "; ".join(shown) + extra + "."
        )


def _check_last_working_day(dataframe):
    """last_working_day is required and cannot be after the termination date."""
    for position, row in dataframe.iterrows():
        excel_row = position + 3
        raw_value = row["last_working_day"]

        if pd.isna(raw_value) or str(raw_value).strip() == "":
            raise ValueError(
                "staff_termination_register.last_working_day is required "
                f"(blank at row {excel_row})."
            )

        last_working_day = local_day_start(raw_value)
        if pd.isna(last_working_day):
            raise ValueError(
                "staff_termination_register.last_working_day is not a valid "
                f"date at row {excel_row}: {raw_value}."
            )

        termination_day = local_day_start(row["termination_effective_at"])
        if not pd.isna(termination_day) and last_working_day > termination_day:
            raise ValueError(
                f"last_working_day {raw_value} is after termination_effective_at "
                f"{row['termination_effective_at']} at row {excel_row} "
                "of staff_termination_register."
            )


def _check_allowed_values(dataframe, dataset_type):
    """account_type and access_type decide the deadline, so they must be valid."""
    for column, allowed in ALLOWED_VALUES.get(dataset_type, {}).items():
        bad_rows = [
            (position + 3, value)
            for position, value in enumerate(dataframe[column])
            if value not in allowed
        ]
        if bad_rows:
            shown = ", ".join(
                f"row {row} ({'blank' if pd.isna(value) or value == '' else value})"
                for row, value in bad_rows[:5]
            )
            extra = f" and {len(bad_rows) - 5} more" if len(bad_rows) > 5 else ""
            raise ValueError(
                f"{dataset_type}.{column} must be {' or '.join(allowed)}: "
                f"{shown}{extra}."
            )


def read_file_metadata(uploaded_file, filename):
    """Read only the EngagementId line (row 1) of an uploaded file."""
    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_FILE_FORMAT:
        raise ValueError(
            "Unsupported file format. Please upload CSV, XLS, or XLSX."
        )

    metadata = read_engagement_metadata(uploaded_file, extension)
    uploaded_file.seek(0)
    return metadata


def load_uploaded_file(uploaded_file, filename, dataset_type, return_metadata=False):
    """Load one CSV/Excel file with metadata in row 1 and headers in row 2."""
    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_FILE_FORMAT:
        raise ValueError(
            "Unsupported file format. Please upload CSV, XLS, or XLSX."
        )

    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)

    metadata = read_engagement_metadata(uploaded_file, extension)

    dataframe = _read_table(uploaded_file, extension, 1)


    dataframe = dataframe.loc[
        :, ~dataframe.columns.astype(str).str.match(r"^Unnamed:")
    ]
    dataframe.columns = [str(column).strip() for column in dataframe.columns]

    validate_columns(dataframe, dataset_type)

    if dataframe.empty:
        raise ValueError(f"The uploaded file for {dataset_type} contains no data.")

    dataframe = normalize_uploaded_data(dataframe)


    if return_metadata:
        return dataframe, metadata
    return dataframe