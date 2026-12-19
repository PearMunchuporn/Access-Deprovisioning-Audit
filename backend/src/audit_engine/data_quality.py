import pandas as pd

from src.audit_engine.thai_time import local_day_start, standardize_dates

FILE_LABELS = {
    "staff_termination_register": "Staff Termination Register",
    "it_action_tickets": "IT Tickets",
    "iam_events": "IAM Events",
    "account_inventory": "Account Inventory",
}


ROW_ID = {
    "staff_termination_register": "hr_record_id",
    "it_action_tickets": "ticket_id",
    "iam_events": "event_id",
    "account_inventory": "inventory_id",
}
KEY_IDS = {
    "staff_termination_register": ["employee_id", "hr_record_id"],
    "it_action_tickets": ["employee_id", "ticket_id", "hr_record_id"],
    "iam_events": ["employee_id", "event_id", "account_id"],
    "account_inventory": ["employee_id", "inventory_id", "account_id"],
}

BLANK_CHECKED = {
    "staff_termination_register": [
        "employee_name", "termination_effective_at", "department", "position",
        "hr_submitted_by_id", "hr_submitted_by_name",
    ],
    "it_action_tickets": [
        "employee_name", "ticket_type", "ticket_status", "completed_at", "closure_note",
        "created_by_id", "created_by_name", "closed_by_id", "closed_by_name",
    ],
    "iam_events": [
        "system", "action", "event_timestamp", "event_status",
        "performed_by_id", "performed_by_name",
    ],
    "account_inventory": [
        "employee_name", "system", "account_status", "last_updated_at", "snapshot_at",
    ],
}

ALLOWED_VALUES = {
    "account_type": ("Normal", "Privileged"),
    "access_type": ("Logical", "Physical"),
}


def is_blank(value):
    return value is None or (not isinstance(value, str) and pd.isna(value)) \
        or str(value).strip() == ""


def clean_value(value):
    return "" if is_blank(value) else " ".join(str(value).split())


def file_row(index, position):
    """The row number in the client's file."""
    return int(index) + 3 if isinstance(index, (int,)) else position + 3


def _record(row):
    """Every column of a row as text, for the finding (blank shown as Blank)."""
    return [
        (str(column), "Blank" if is_blank(value) else str(value))
        for column, value in row.items()
    ]


def _issue(issue, dataset_type, rows, employee_id, employee_name, record_id, columns, problem,
           records=None):
    return {
        "records": records or [],
        "issue": issue,
        "file": FILE_LABELS[dataset_type],
        "rows": rows,
        "employee_id": employee_id,
        "employee_name": employee_name,
        "record_id": record_id,
        "columns": columns,
        "problem": problem,
    }


def _value(row, column):
    value = row.get(column)
    return None if is_blank(value) else value


def review_data(hr, tickets, events, inventory):
    """Find row problems. Returns the frames to audit and the problems found.

    Returns (frames, issues, ticket_positions):
    - frames: dict of the four files, every row kept except rows with a
      blank employee_id (blank IDs get a placeholder so rows still link)
    - issues: one dict per problem, for the findings
    - ticket_positions: positions of the ticket rows that are kept, so the
      ticket interpretation (made earlier) can be lined up with them
    """
    frames = {
        "staff_termination_register": hr.copy(),
        "it_action_tickets": tickets.copy(),
        "iam_events": events.copy(),
        "account_inventory": inventory.copy(),
    }
    issues = []
    ticket_positions = list(range(len(tickets)))

    sources = {"staff_termination_register": hr, "it_action_tickets": tickets,
               "iam_events": events, "account_inventory": inventory}
    unreadable = set()
    for dataset_type in list(frames):
        frame, problems = standardize_dates(frames[dataset_type])
        frames[dataset_type] = frame
        by_row = {}
        for (index, column), problem in problems.items():
            by_row.setdefault(index, []).append((column, problem))
            if dataset_type == "staff_termination_register":
                unreadable.add((index, column))
        source = sources[dataset_type]
        for position, index in enumerate(frame.index):
            if index not in by_row:
                continue
            original = source.loc[index] if index in source.index else frame.loc[index]
            columns = [column for column, _ in by_row[index]]
            details = "; ".join(
                f"{column} '{clean_value(original.get(column))}' {problem}"
                for column, problem in by_row[index]
            )
            issues.append(_issue(
                "Invalid Date or Time", dataset_type, [file_row(index, position)],
                _value(original, "employee_id"), _value(original, "employee_name"),
                _value(original, ROW_ID[dataset_type]), columns,
                f"{details}. The value is not used, so a result that needs it is Review.",
                records=[_record(original)],
            ))
            issues[-1]["short"] = details


    known_accounts = {}
    for dataset_type in ("account_inventory", "iam_events"):
        frame = frames[dataset_type]
        if not {"employee_id", "system", "account_id"}.issubset(frame.columns):
            continue
        for row in frame.itertuples(index=False):
            if is_blank(row.employee_id) or is_blank(row.account_id):
                continue
            known_accounts.setdefault((row.employee_id, row.system), set()).add(row.account_id)

    known_owners = {}
    events_frame = frames["iam_events"]
    if {"employee_id", "system", "account_id"}.issubset(events_frame.columns):
        for row in events_frame.itertuples(index=False):
            if is_blank(row.employee_id) or is_blank(row.account_id) or is_blank(row.system):
                continue
            known_owners.setdefault((row.system, row.account_id), set()).add(row.employee_id)

    for dataset_type, frame in frames.items():
        drop = []
        for position, (index, row) in enumerate(frame.iterrows()):
            columns = [c for c in KEY_IDS[dataset_type] if c in frame.columns and is_blank(row[c])]
            if not columns:
                continue
            number = file_row(index, position)
            employee_id = _value(row, "employee_id")
            record_id = _value(row, ROW_ID[dataset_type])

            filled = []
            owners = known_owners.get((row.get("system"), row.get("account_id")), set()) \
                if dataset_type == "account_inventory" else set()
            if employee_id is None and len(owners) == 1:
                employee_id = next(iter(owners))
                frame.at[index, "employee_id"] = employee_id
                filled.append(f"employee_id matched by system and account_id ({employee_id})")

            if employee_id is None:
                drop.append(index)
                problem = (
                    "employee_id is blank, so the row cannot be linked to an "
                    "employee and its deadline is not checked."
                )
            else:
                for column in columns:
                    if column == "employee_id":
                        continue
                    if column == "account_id":
                        candidates = known_accounts.get((employee_id, row.get("system")), set())
                        if len(candidates) == 1:
                            value = next(iter(candidates))
                            filled.append(f"account_id matched by employee and system ({value})")
                        else:
                            value = f"(blank, row {number})"
                    else:
                        value = f"(blank, row {number})"
                    frame.at[index, column] = value
                    if column == ROW_ID[dataset_type]:
                        record_id = None
                problem = "The row is still audited." + (
                    " " + "; ".join(filled) + "." if filled else ""
                )

            issues.append(_issue(
                "Record Without ID", dataset_type, [number], employee_id,
                _value(row, "employee_name"), record_id, columns,
                f"{', '.join(columns)} is blank. {problem}",
                records=[_record(row)],
            ))

        if drop:
            if dataset_type == "it_action_tickets":
                ticket_positions = [
                    position for position, index in enumerate(frame.index)
                    if index not in set(drop)
                ]
            frames[dataset_type] = frame.drop(index=drop)


    known_systems = {}
    for dataset_type in ("account_inventory", "iam_events"):
        frame = frames[dataset_type]
        for row in frame.itertuples(index=False):
            if not is_blank(row.system):
                known_systems.setdefault((row.employee_id, row.account_id), set()).add(row.system)
    for dataset_type in ("account_inventory", "iam_events"):
        frame = frames[dataset_type]
        for position, (index, row) in enumerate(frame.iterrows()):
            if is_blank(row["system"]):
                candidates = known_systems.get((row["employee_id"], row["account_id"]), set())
                frame.at[index, "system"] = (
                    next(iter(candidates)) if len(candidates) == 1
                    else f"(blank, row {file_row(index, position)})"
                )


    for dataset_type, frame in frames.items():
        checked = [c for c in BLANK_CHECKED.get(dataset_type, []) if c in frame.columns]
        source = {"staff_termination_register": hr, "it_action_tickets": tickets,
                  "iam_events": events, "account_inventory": inventory}[dataset_type]
        for position, (index, row) in enumerate(frame.iterrows()):
            original = source.loc[index] if index in source.index else row
            columns = [c for c in checked if is_blank(original.get(c))]
            if not columns:
                continue
            issues.append(_issue(
                "Blank or Invalid Value", dataset_type, [file_row(index, position)],
                _value(row, "employee_id"), _value(row, "employee_name"),
                _value(row, ROW_ID[dataset_type]), columns,
                f"{', '.join(columns)} is blank. The row is still audited with "
                "the values it has; a result that needs this value is Review.",
                records=[_record(original)],
            ))


    for dataset_type, frame in frames.items():
        column = ROW_ID[dataset_type]
        if column not in frame.columns:
            continue
        rows_by_key = {}
        for position, (index, row) in enumerate(frame.iterrows()):
            key = " ".join(str(row[column]).split()).casefold()
            rows_by_key.setdefault(key, []).append((file_row(index, position), row))
        for items in rows_by_key.values():
            if len(items) < 2:
                continue
            numbers = [number for number, _ in items]
            employees = list(dict.fromkeys(_value(row, "employee_id") for _, row in items))
            first = items[0][1]
            records = [
                [(column, str(row[column])),
                 ("employee_id", "Blank" if is_blank(row.get("employee_id")) else str(row.get("employee_id")))]
                for _, row in items
            ]
            named = [employee for employee in employees if employee is not None] or [None]
            for employee in named:
                owner = next((row for _, row in items if _value(row, "employee_id") == employee), first)
                others = "" if len(named) == 1 else (
                    " It is shared by "
                    + ", ".join(str(e) for e in named) + "."
                )
                issues.append(_issue(
                    "Duplicate Record", dataset_type, numbers,
                    employee, _value(owner, "employee_name") if employee else None,
                    first[column], [column],
                    f"{column} {first[column]} is used by {len(numbers)} rows "
                    f"({', '.join(str(n) for n in numbers)}).{others} All rows are still audited.",
                    records=records,
                ))

    inventory_frame = frames["account_inventory"]
    for position, (index, row) in enumerate(inventory_frame.iterrows()):
        for column, allowed in ALLOWED_VALUES.items():
            if column not in inventory_frame.columns or row[column] in allowed:
                continue
            shown = "blank" if is_blank(row[column]) else f"'{row[column]}'"
            issues.append(_issue(
                "Blank or Invalid Value", "account_inventory", [file_row(index, position)],
                _value(row, "employee_id"), _value(row, "employee_name"),
                _value(row, "inventory_id"), [column],
                f"{column} is {shown}, must be {' or '.join(allowed)}. "
                f"The deadline of the {row.get('system')} account is not known, "
                "so the account is Review.",
                records=[_record(inventory.loc[index] if index in inventory.index else row)],
            ))


    register = frames["staff_termination_register"]
    if "last_working_day" in register.columns:
        for position, (index, row) in enumerate(register.iterrows()):
            if (index, "last_working_day") in unreadable:
                continue
            raw = row["last_working_day"]
            last_day = local_day_start(raw)
            termination_day = local_day_start(row.get("termination_effective_at"))
            if is_blank(raw) or pd.isna(last_day):
                issue = "Blank or Invalid Value"
                shown = "blank" if is_blank(raw) else f"'{raw}', not a date"
                problem = (
                    f"last_working_day is {shown}. The deadline is not known, "
                    "so every account of the leaver is Review."
                )
            elif not pd.isna(termination_day) and last_day > termination_day:
                issue = "Last Working Day After Termination Date"
                problem = (
                    f"last_working_day {raw} is after termination_effective_at "
                    f"{row.get('termination_effective_at')}. The leaver is still "
                    "audited with the last working day given."
                )
            else:
                continue
            issues.append(_issue(
                issue, "staff_termination_register", [file_row(index, position)],
                _value(row, "employee_id"), _value(row, "employee_name"),
                _value(row, "hr_record_id"), ["last_working_day"], problem,
                records=[_record(hr.loc[index] if index in hr.index else row)],
            ))

    return frames, issues, ticket_positions