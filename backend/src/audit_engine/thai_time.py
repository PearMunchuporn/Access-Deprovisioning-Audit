import re
from datetime import date, datetime, timedelta, timezone

import pandas as pd

LOCAL_TIMEZONE = "Asia/Bangkok"
THAI_OFFSET = timezone(timedelta(hours=7))

DATE_COLUMNS = ("termination_effective_at", "last_working_day")
TIMESTAMP_COLUMNS = (
    "hr_submitted_at", "exception_approved_at", "exception_until",
    "created_at", "completed_at", "event_timestamp",
    "last_updated_at", "snapshot_at",
)

MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
    "ม.ค.": 1, "มค": 1, "มกราคม": 1, "ก.พ.": 2, "กพ": 2, "กุมภาพันธ์": 2,
    "มี.ค.": 3, "มีค": 3, "มีนาคม": 3, "เม.ย.": 4, "เมย": 4, "เมษายน": 4,
    "พ.ค.": 5, "พค": 5, "พฤษภาคม": 5, "มิ.ย.": 6, "มิย": 6, "มิถุนายน": 6,
    "ก.ค.": 7, "กค": 7, "กรกฎาคม": 7, "ส.ค.": 8, "สค": 8, "สิงหาคม": 8,
    "ก.ย.": 9, "กย": 9, "กันยายน": 9, "ต.ค.": 10, "ตค": 10, "ตุลาคม": 10,
    "พ.ย.": 11, "พย": 11, "พฤศจิกายน": 11, "ธ.ค.": 12, "ธค": 12, "ธันวาคม": 12,
}
MONTH_PATTERN = "|".join(
    re.escape(name) for name in sorted(MONTHS, key=len, reverse=True)
)

THAI_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")
INVISIBLE = re.compile(r"[\u00a0\u2007\u202f\u200b\u200c\u200d\ufeff\t\r\n]")

TIME = (
    r"(?P<hour>\d{1,2})[:.](?P<minute>\d{2})"
    r"(?:[:.](?P<second>\d{2})(?:[.,](?P<fraction>\d{1,9}))?)?"
    r"\s*(?P<ampm>am|pm|a\.m\.|p\.m\.)?"
    r"\s*(?:น\.|นาฬิกา)?"
    r"\s*(?P<zone>z|utc|gmt|[+-]\d{2}(?::?\d{2})?)?"
)
TIME_TAIL = r"(?:(?:t|\s+|\s*,\s*)" + TIME + r")?"

ISO = re.compile(
    r"^(?P<year>\d{4})[-/.](?P<first>\d{1,2})[-/.](?P<second_part>\d{1,2})"
    + TIME_TAIL + r"$"
)
NUMERIC = re.compile(
    r"^(?P<first>\d{1,2})[-/.](?P<second_part>\d{1,2})[-/.](?P<year>\d{2}|\d{4})"
    + TIME_TAIL + r"$"
)
DAY_MONTH_NAME = re.compile(
    r"^(?P<day>\d{1,2})[\s-]*(?P<month>" + MONTH_PATTERN + r")[\s-]*(?P<year>\d{2}|\d{4})"
    + TIME_TAIL + r"$"
)
MONTH_NAME_DAY = re.compile(
    r"^(?P<month>" + MONTH_PATTERN + r")\s+(?P<day>\d{1,2}),?\s+(?P<year>\d{4})"
    + TIME_TAIL + r"$"
)

NOT_A_DATE = "is not a date or time the system can read"
NO_TIME = "has a date but no time, and this column needs a time"
ORDER_UNCLEAR = "could be day/month or month/day, and the file does not show which"
ORDER_CONFLICT = "uses day/month and month/day in the same file, so the order is not clear"


def clean_text(value):
    if value is None:
        return ""
    if isinstance(value, float) and pd.isna(value):
        return ""
    if value is pd.NaT:
        return ""
    text = INVISIBLE.sub(" ", str(value)).translate(THAI_DIGITS)
    return " ".join(text.split()).strip()


def _full_year(text):
    year = int(text)
    if len(text) == 2:
        if 20 <= year <= 45:
            return 2000 + year
        if 60 <= year <= 90:
            return 2500 + year - 543
        return None
    if year >= 2400:
        year -= 543
    if 1900 <= year <= 2100:
        return year
    return None


def _time_parts(match):
    if match.group("hour") is None:
        return None
    hour = int(match.group("hour"))
    minute = int(match.group("minute"))
    second = int(match.group("second") or 0)
    fraction = (match.group("fraction") or "").ljust(6, "0")[:6]
    microsecond = int(fraction)
    ampm = (match.group("ampm") or "").replace(".", "")
    if ampm:
        if not 1 <= hour <= 12:
            return False
        hour = hour % 12 + (12 if ampm == "pm" else 0)
    if hour > 23 or minute > 59 or second > 59:
        return False
    return hour, minute, second, microsecond, (match.group("zone") or "")


def _zone_offset(zone):
    if zone in ("", None):
        return THAI_OFFSET
    if zone in ("z", "utc", "gmt"):
        return timezone.utc
    sign = 1 if zone[0] == "+" else -1
    digits = zone[1:].replace(":", "")
    hours = int(digits[:2])
    minutes = int(digits[2:] or 0)
    return timezone(sign * timedelta(hours=hours, minutes=minutes))


def read_parts(value):
    text = clean_text(value).lower()
    if text == "":
        return None
    for pattern, order in ((ISO, "ymd"), (NUMERIC, "numeric"),
                           (DAY_MONTH_NAME, "named"), (MONTH_NAME_DAY, "named")):
        match = pattern.match(text)
        if not match:
            continue
        year = _full_year(match.group("year"))
        if year is None:
            return NOT_A_DATE
        if order == "named":
            first, second = int(match.group("day")), MONTHS[match.group("month")]
        else:
            first, second = int(match.group("first")), int(match.group("second_part"))
        time = _time_parts(match)
        if time is False:
            return NOT_A_DATE
        return year, first, second, order, time
    return NOT_A_DATE


def day_month_evidence(parts):
    if not isinstance(parts, tuple) or parts[3] != "numeric":
        return None
    first, second = parts[1], parts[2]
    if first > 12 and second <= 12:
        return "dmy"
    if second > 12 and first <= 12:
        return "mdy"
    return None


def file_order(values):
    found = {day_month_evidence(read_parts(value)) for value in values}
    found.discard(None)
    if found == {"dmy", "mdy"}:
        return "conflict"
    if found:
        return found.pop()
    return "dmy"


def _build(parts, order, kind):
    year, first, second, style, time = parts
    if style == "ymd":
        month, day = first, second
    elif style == "named":
        day, month = first, second
    else:
        own = day_month_evidence(parts)
        if order == "conflict" and own is None:
            return None, ORDER_CONFLICT
        use = own or order
        day, month = (first, second) if use == "dmy" else (second, first)
    try:
        day_value = date(year, month, day)
    except ValueError:
        return None, NOT_A_DATE

    if kind == "date":
        return day_value.isoformat(), None

    if time is None:
        return None, NO_TIME
    hour, minute, second_value, microsecond, zone = time
    moment = datetime(
        year, month, day, hour, minute, second_value, microsecond,
        tzinfo=_zone_offset(zone),
    ).astimezone(THAI_OFFSET)
    return moment.isoformat(), None


def read_value(value, kind, order="dmy"):
    parts = read_parts(value)
    if parts is None:
        return None, None
    if isinstance(parts, str):
        return None, parts
    return _build(parts, order, kind)


def column_kind(column):
    if column in DATE_COLUMNS:
        return "date"
    if column in TIMESTAMP_COLUMNS:
        return "timestamp"
    return None


def standardize_dates(frame):
    frame = frame.copy()
    columns = [column for column in frame.columns if column_kind(column)]
    order = file_order(
        value for column in columns for value in frame[column].tolist()
    )
    problems = {}
    for column in columns:
        kind = column_kind(column)
        values = []
        for index, value in frame[column].items():
            standard, problem = read_value(value, kind, order)
            if problem:
                problems[(index, column)] = problem
            values.append(standard)
        frame[column] = pd.Series(values, index=frame.index, dtype=object)
    return frame, problems


def local_day_start(value):
    """Return 00:00 (Thai time) of the given date, or NaT if it is not a date."""
    timestamp = pd.to_datetime(value, errors="coerce")

    if pd.isna(timestamp):
        return pd.NaT

    timestamp = pd.Timestamp(timestamp)

    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize(LOCAL_TIMEZONE)
    else:
        timestamp = timestamp.tz_convert(LOCAL_TIMEZONE)

    return timestamp.normalize().as_unit("ns")