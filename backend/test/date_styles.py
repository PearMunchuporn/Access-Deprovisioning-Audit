from datetime import datetime, timedelta, timezone

import pandas as pd

THAI = timezone(timedelta(hours=7))
DATE_COLUMNS = ("termination_effective_at", "last_working_day")
TIMESTAMP_COLUMNS = (
    "hr_submitted_at", "exception_approved_at", "exception_until",
    "created_at", "completed_at", "event_timestamp",
    "last_updated_at", "snapshot_at",
)
THAI_MONTHS = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.",
               "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."]
THAI_DIGITS = str.maketrans("0123456789", "๐๑๒๓๔๕๖๗๘๙")


def as_day(value):
    return pd.Timestamp(value).date()


def as_moment(value):
    moment = pd.Timestamp(value)
    if moment.tzinfo is None:
        moment = moment.tz_localize(THAI)
    return moment.tz_convert(THAI).to_pydatetime()


def _clock(moment, separator=":"):
    text = f"{moment:%H}{separator}{moment:%M}"
    return text + (f"{separator}{moment:%S}" if moment.second or separator == ":" else "")


def render_date(value, style):
    day = as_day(value)
    if style in ("iso", "utc", "utc_offset", "plain"):
        return day.isoformat()
    if style == "excel":
        return datetime(day.year, day.month, day.day)
    if style == "thai":
        return f"{day.day:02d}/{day.month:02d}/{day.year + 543}"
    if style == "thai_text":
        return f"{day.day} {THAI_MONTHS[day.month - 1]} {day.year + 543}"
    if style == "thai_digits":
        return f"{day.day:02d}/{day.month:02d}/{day.year + 543}".translate(THAI_DIGITS)
    if style == "us":
        return f"{day:%d-%b-%Y}"
    if style == "us_long":
        return f"{day:%b} {day.day}, {day.year}"
    if style == "dot":
        return f"{day:%d.%m.%Y}"
    raise ValueError(style)


def render_timestamp(value, style):
    moment = as_moment(value)
    if style == "iso":
        return moment.isoformat()
    if style == "utc":
        return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if style == "utc_offset":
        return moment.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S+0000")
    if style == "excel":
        return moment.replace(tzinfo=None)
    if style == "thai":
        return (f"{moment.day:02d}/{moment.month:02d}/{moment.year + 543} "
                f"{_clock(moment, '.')} น.")
    if style == "thai_text":
        return (f"{moment.day} {THAI_MONTHS[moment.month - 1]} {moment.year + 543} "
                f"{_clock(moment)}")
    if style == "thai_digits":
        return (f"{moment.day:02d}/{moment.month:02d}/{moment.year + 543} "
                f"{_clock(moment)}").translate(THAI_DIGITS)
    if style == "us":
        hour = moment.hour % 12 or 12
        return (f"{moment.month:02d}/{moment.day:02d}/{moment.year} "
                f"{hour}:{moment:%M}:{moment:%S} {'PM' if moment.hour >= 12 else 'AM'}")
    if style == "us_long":
        return render_timestamp(value, "us")
    if style == "plain":
        return moment.strftime("%Y-%m-%d %H:%M:%S")
    if style == "dot":
        return f"{moment:%d.%m.%Y %H:%M:%S}"
    raise ValueError(style)


def restyle(frame, style, chooser=None):
    from src.audit_engine.thai_time import standardize_dates

    standard, problems = standardize_dates(frame)
    frame = frame.copy().astype(object)
    for position, index in enumerate(frame.index):
        row_style = chooser(position) if chooser else style
        for column in frame.columns:
            if column not in DATE_COLUMNS and column not in TIMESTAMP_COLUMNS:
                continue
            if (index, column) in problems:
                continue
            value = standard.at[index, column]
            if value is None or (not isinstance(value, str) and pd.isna(value)):
                continue
            if column in DATE_COLUMNS:
                frame.at[index, column] = render_date(value, row_style)
            else:
                frame.at[index, column] = render_timestamp(value, row_style)
    return frame

FILE_KINDS = {
    "staff_termination_register": "Staff Termination Register",
    "it_action_tickets": "IT Tickets",
    "iam_events": "IAM Events",
    "account_inventory": "Account Inventory",
}


def to_csv_bytes(frame, engagement=("ENG900", "Test Co"), encoding="utf-8-sig"):
    import io

    buffer = io.StringIO()
    buffer.write(f"EngagementId,{engagement[0]},{engagement[1]}\n")
    frame.to_csv(buffer, index=False)
    return buffer.getvalue().encode(encoding)


def to_xlsx_bytes(frame, engagement=("ENG900", "Test Co")):
    import io

    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["EngagementId", engagement[0], engagement[1]])
    sheet.append(list(frame.columns))
    for row in frame.itertuples(index=False):
        sheet.append([None if (not isinstance(v, (str, datetime)) and pd.isna(v)) else v for v in row])
    for column_cells in sheet.iter_cols(min_row=3):
        for cell in column_cells:
            if isinstance(cell.value, datetime):
                has_time = cell.value.time() != datetime.min.time() or \
                    sheet.cell(2, cell.column).value in TIMESTAMP_COLUMNS
                cell.number_format = "yyyy-mm-dd hh:mm:ss" if has_time else "dd/mm/yyyy"
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def load_bytes(data, filename, kind):
    import io

    from src.audit_engine.data_loader import load_uploaded_file

    return load_uploaded_file(io.BytesIO(data), filename, kind)


def run_audit(data, policy):
    from src.audit_engine.consolidated_audit_report import generate_audit_report
    from src.audit_engine.ticket_note_interpreter import interpret_tickets

    return generate_audit_report(
        hr=data["staff_termination_register"],
        tickets=data["it_action_tickets"],
        inventory=data["account_inventory"],
        events=data["iam_events"],
        ticket_interpretation=interpret_tickets(
            data["it_action_tickets"], data["account_inventory"]
        ),
        policy=policy,
    )


def outcome(reports):
    summary = reports["final_summary"].set_index("employee_id")["overall_status"].to_dict()
    accounts = reports["consolidated_report"]
    rows = sorted(
        tuple(str(row.get(column)) for column in (
            "employee_id", "system", "status", "audit_flag", "deadline_at", "disabled_at",
            "late_disable_approved", "password_reset",
        ))
        for _, row in accounts.iterrows()
    )
    findings = sorted(
        (str(row["employee_id"]), row["issue"])
        for _, row in reports["evidence_consistency"].iterrows()
    )
    return summary, rows, findings