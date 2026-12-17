import pandas as pd

TIME_COLUMNS = (
    "termination_effective_at", "last_working_day", "hr_submitted_at",
    "exception_approved_at", "exception_until", "created_at", "completed_at",
    "event_timestamp", "last_updated_at", "snapshot_at",
)


def _shift(value, days):
    if value is None or (not isinstance(value, str) and pd.isna(value)) or str(value).strip() == "":
        return value
    text = str(value)
    moved = pd.Timestamp(text) + pd.Timedelta(days=days)
    if len(text) == 10:
        return moved.date().isoformat()
    return moved.isoformat()


def _shifted(rows, days):
    rows = rows.copy()
    for column in TIME_COLUMNS:
        if column in rows.columns:
            rows[column] = rows[column].map(lambda value: _shift(value, days))
    return rows


def add_second_leave(data, employee_id, days=180, new_id=None, new_name=None,
                     late_systems=(), suffix="R"):
    data = {kind: frame.copy() for kind, frame in data.items()}
    person_id = new_id or employee_id
    register = data["staff_termination_register"]
    tickets = data["it_action_tickets"]
    events = data["iam_events"]
    inventory = data["account_inventory"]

    first = register[register["employee_id"] == employee_id]
    second = _shifted(first, days)
    second["hr_record_id"] = second["hr_record_id"] + f"-{suffix}"
    second["employee_id"] = person_id
    if new_name:
        second["employee_name"] = new_name

    own_tickets = tickets[tickets["employee_id"] == employee_id]
    new_tickets = _shifted(own_tickets, days)
    new_tickets["ticket_id"] = new_tickets["ticket_id"] + f"-{suffix}"
    new_tickets["hr_record_id"] = new_tickets["hr_record_id"] + f"-{suffix}"
    new_tickets["employee_id"] = person_id
    if new_name:
        new_tickets["employee_name"] = new_name

    own_events = events[events["employee_id"] == employee_id]
    new_events = _shifted(own_events, days)
    new_events["event_id"] = new_events["event_id"] + f"-{suffix}"
    new_events["ticket_id"] = new_events["ticket_id"].map(
        lambda value: value if pd.isna(value) else f"{value}-{suffix}"
    )
    new_events["employee_id"] = person_id
    for system in late_systems:
        late = new_events["system"] == system
        new_events.loc[late, "event_timestamp"] = new_events.loc[late, "event_timestamp"].map(
            lambda value: _shift(value, 2)
        )

    own_inventory = inventory[inventory["employee_id"] == employee_id]
    if new_id:
        enables = own_events.iloc[0:0]
        new_inventory = _shifted(own_inventory, days)
        new_inventory["inventory_id"] = new_inventory["inventory_id"] + f"-{suffix}"
        new_inventory["employee_id"] = person_id
        if new_name:
            new_inventory["employee_name"] = new_name
        inventory = pd.concat([inventory, new_inventory], ignore_index=True)
    else:
        enables = rehire_enables(own_events, days // 2, suffix)
        shifted = _shifted(own_inventory, days)
        inventory = inventory.copy()
        for column in ("snapshot_at", "last_updated_at"):
            inventory.loc[own_inventory.index, column] = shifted[column]
        if new_name:
            inventory.loc[own_inventory.index, "employee_name"] = new_name
        late = inventory.index.isin(own_inventory.index) & inventory["system"].isin(late_systems)
        inventory.loc[late, "snapshot_at"] = inventory.loc[late, "snapshot_at"].map(
            lambda value: _shift(value, 3)
        )

    data["staff_termination_register"] = pd.concat([register, second], ignore_index=True)
    data["it_action_tickets"] = pd.concat([tickets, new_tickets], ignore_index=True)
    data["iam_events"] = pd.concat([events, new_events, enables], ignore_index=True)
    data["account_inventory"] = inventory
    return data


def rehire_enables(own_events, days, suffix):
    disables = own_events[own_events["action"] == "Disable"]
    enables = _shifted(disables, days)
    enables["event_id"] = enables["event_id"] + f"-E{suffix}"
    enables["action"] = "Enable"
    enables["ticket_id"] = None
    return enables


def rejoin_and_still_working(data, employee_id, days=60):
    data = {kind: frame.copy() for kind, frame in data.items()}
    events = data["iam_events"]
    own_events = events[events["employee_id"] == employee_id]
    data["iam_events"] = pd.concat(
        [events, rehire_enables(own_events, days, "W")], ignore_index=True
    )
    inventory = data["account_inventory"]
    own = inventory["employee_id"] == employee_id
    inventory.loc[own, "account_status"] = "Active"
    inventory.loc[own, "snapshot_at"] = inventory.loc[own, "snapshot_at"].map(
        lambda value: _shift(value, days + 10)
    )
    return data