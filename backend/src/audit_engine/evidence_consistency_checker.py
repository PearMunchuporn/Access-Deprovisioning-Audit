import json

import pandas as pd


from src.audit_engine.thai_time import LOCAL_TIMEZONE, local_day_start
from src.audit_engine.ticket_note_interpreter import SYSTEM_ALIASES, named_systems
from src.audit_engine.assessment_access_disabled import (
    approval_problems,
    full_policy,
    late_disable_approval,
    required_physical_methods,
    time_on_day,
)




def group_rows(dataframe, columns):
    """Split a table once into {(value, ...): matching rows}."""
    if dataframe.empty:
        return {}

    return {
        key if isinstance(key, tuple) else (key,): rows
        for key, rows in dataframe.groupby(list(columns), sort=False, dropna=True)
    }


def rows_for(groups, dataframe, *key):
    """Rows whose columns equal `key`, or an empty table with the same columns."""
    rows = groups.get(tuple(key))
    return rows if rows is not None else dataframe.iloc[0:0]


def parse_each_utc(series):
    """Parse each distinct timestamp text once, as UTC (same result as parsing it in the loop)."""
    parsed = {
        value: pd.to_datetime(value, errors="coerce", utc=True)
        for value in pd.unique(series.dropna())
    }
    return pd.to_datetime(series.map(parsed), errors="coerce", utc=True)



# One-line plain summary shown under each finding name on the screen.
FINDING_SUMMARIES = {
    "No Ticket for Terminated Employee": "No IT ticket was found for the employee.",
    "Ticket Linked to Wrong HR Record ID": "The HR record ID on the ticket isn't the employee's record.",
    "Employee Name from HR Differs from IT Ticket File": "The employee name on the IT ticket is not the name in the HR record.",
    "IAM Event Without Ticket": "An account was disabled without a ticket reference.",
    "IAM Event Refers to Missing Ticket": "The ticket ID in IAM isn't in the IT Tickets file.",
    "IAM Event Uses Another Employee's Ticket": "A disable was logged under someone else's ticket.",
    "Ticket Closed Before Disable": "IT closed the ticket before the account was actually disabled in IAM.",
    "Ticket Note Says Disabled, but No Disable in IAM Event for the System": "The note says a system was disabled, but IAM has no disable for it under this ticket.",
    "Ticket Note Completion Not Confirmed": "The note mentions a system but doesn't say it's done.",
    "Ticket Note Requires Verification": "IT says a system still needs to be checked.",
    "Ticket Note Insufficient Detail": "The note doesn't name any system.",
    "Ticket Interpretation Invalid": "The system couldn't read the closure note.",
    "Inventory Disabled Before IAM Disable": "Inventory shows Disabled before IAM recorded the disable.",
    "Inventory Disabled Without Successful IAM Disable": "Inventory shows Disabled, but IAM has no successful disable.",
    "IAM Disabled but Inventory Active": "IAM disabled the account, but the later snapshot still shows Active.",
    "HR Notification Late": "HR recorded the leaver after the HR record deadline.",
    "Ticket Opened Late": "The IT ticket was opened later than allowed after the HR record.",
    "HR Submission Time Not Found": "The register has no time when HR recorded the leaver.",
    "Time of Opening Ticket Not Found": "The IT ticket has no time when it was opened.",
    "Late Disable Approval Not Valid": "An approval to disable late doesn't meet the approval rules.",
    "Late Disable Approved But Disabled On Time": "A late disable was approved, but every account was disabled on time.",
    "Self Deprovisioning": "A step of the leaver process was done by the leaver.",
    "Ticket Note Spelling Incorrect": "A system name in the note is misspelled.",
    "Employee Not Found Termination Register": "Access was removed for someone who isn't in the Termination Register.",
    "Physical Access Not Found": "A physical access the company requires isn't in the inventory.",
    "Granted System Not Found In Inventory": "IAM or a ticket note shows a system that isn't in the employee's inventory.",
    "Email System Not Found In Inventory": "Every leaver is expected to have an Email account, but none is in the inventory.",
    "Password Not Reset Before Deadline": "A late disable was approved, but the password was not reset by the deadline.",
    "Record Without ID": "A row has a blank ID.",
    "Blank or Invalid Value": "A value the audit needs is blank or not valid.",
    "Invalid Date or Time": "A date or time in the client file cannot be read, so it is not used.",
    "Last Working Day After Termination Date": "The last working day is later than the termination date.",
    "Duplicate Record": "More than one row uses the same ID.",
}


def _cell(text, tone=""):
    """One table cell for the screen. tone: "bad", "good" or "" (plain)."""
    return {"text": "—" if text in (None, "") else str(text), "tone": tone}


def _evidence_view(headers, rows, check):
    """Comparison table + follow-up question, stored as JSON for the screen.

    headers: the file names of the columns, e.g. ["IAM Events", "IT Tickets"].
    rows: [(label, [cell, cell]), ...]
    """
    return json.dumps({
        "headers": headers,
        "rows": [{"label": label, "cells": cells} for label, cells in rows],
        "check": check,
    }, ensure_ascii=False)


def reconcile_evidence(
    hr,
    tickets,
    inventory,
    events,
    ticket_interpretation,
    policy=None,
    deprovisioning=None,
    data_issues=None,
):

    findings = []

    parsed_events = events.assign(
        event_timestamp=parse_each_utc(events["event_timestamp"])
    )
    successful_disables = parsed_events[
        (parsed_events["action"] == "Disable")
        & (parsed_events["event_status"] == "Success")
    ]
    disables_by_account = group_rows(
        successful_disables, ["employee_id", "system", "account_id"]
    )
    disables_by_ticket = group_rows(
        successful_disables, ["ticket_id", "employee_id", "system"]
    )
    successful_enables = parsed_events[
        (parsed_events["action"] == "Enable")
        & (parsed_events["event_status"] == "Success")
    ]
    enables_by_account = group_rows(
        successful_enables, ["employee_id", "system", "account_id"]
    )
    tickets_by_employee = group_rows(tickets, ["employee_id"])


    employee_name_lookup = (
        hr[["employee_id", "employee_name"]]
        .dropna(subset=["employee_id"])
        .drop_duplicates(subset=["employee_id"])
        .set_index("employee_id")["employee_name"]
        .to_dict()
    )


    for source in (tickets, inventory):
        if {"employee_id", "employee_name"}.issubset(source.columns):
            for _, employee in source[
                ["employee_id", "employee_name"]
            ].dropna(subset=["employee_id"]).iterrows():
                employee_id = employee["employee_id"]
                employee_name = employee["employee_name"]

                if (
                    employee_id not in employee_name_lookup
                    or pd.isna(employee_name_lookup[employee_id])
                    or not str(employee_name_lookup[employee_id]).strip()
                ):
                    if pd.notna(employee_name) and str(employee_name).strip():
                        employee_name_lookup[employee_id] = employee_name

    def person(employee_id):
        """'Name (ID)' for the screen."""
        name = employee_name_lookup.get(employee_id)
        if name is None or pd.isna(name) or not str(name).strip():
            return str(employee_id)
        return f"{name} ({employee_id})"

    def first_name_of(employee_id):
        name = employee_name_lookup.get(employee_id)
        if name is None or pd.isna(name) or not str(name).strip():
            return str(employee_id)
        return str(name)

    def doer_name(employee_id, given_name):
        """Name of the person who did a step, for the Self Deprovisioning text."""
        if given_name is not None and not pd.isna(given_name) and str(given_name).strip():
            return str(given_name).strip()
        return first_name_of(employee_id)

    def event_text(event):
        return " · ".join(str(part) for part in (
            event.get("event_id"), event.get("system"),
            event.get("event_status"), _thai_time_text(event.get("event_timestamp")),
        ) if part is not None and str(part) != "nan")

    def add_finding(
        employee_id,
        issue,
        details,
        evidence_reference,
        evidence_view=None,
        employee_name=None,
    ):
        findings.append({
            "employee_id": employee_id,
            "employee_name": employee_name or employee_name_lookup.get(
                employee_id, "-"
            ),
            "issue": issue,
            "details": details,
            "evidence_reference": evidence_reference,
            "summary": FINDING_SUMMARIES.get(issue, ""),
            "evidence_view": evidence_view,
        })


    hr_record_map = (
        hr.groupby("employee_id")["hr_record_id"]
        .apply(set)
        .to_dict()
    )


    register_name_by_record = {
        record["hr_record_id"]: record.get("employee_name")
        for _, record in hr.iterrows()
        if not pd.isna(record["hr_record_id"])
    }

    def same_name(first, second):
        """Same name, ignoring upper/lower case and extra spaces."""
        return " ".join(str(first).split()).casefold() == " ".join(str(second).split()).casefold()

    def has_text(value):
        return value is not None and not pd.isna(value) and str(value).strip() != ""

    for _, ticket in tickets.iterrows():
        employee_id = ticket["employee_id"]
        hr_record_id = ticket["hr_record_id"]
        valid_hr_records = hr_record_map.get(employee_id, set())


        ticket_name = ticket.get("employee_name")
        register_name = register_name_by_record.get(hr_record_id)
        if (
            employee_id in hr_record_map
            and hr_record_id in valid_hr_records
            and has_text(ticket_name)
            and has_text(register_name)
            and not same_name(ticket_name, register_name)
        ):
            add_finding(
                employee_id,
                "Employee Name from HR Differs from IT Ticket File",
                f"Staff Termination Register: HR record {hr_record_id} has "
                f"employee_name '{register_name}'. IT Tickets: ticket "
                f"{ticket['ticket_id']} for the same HR record has employee_name "
                f"'{ticket_name}'.",
                f"Termination Register: HR Record {hr_record_id} ({register_name}) | "
                f"IT Ticket: {ticket['ticket_id']} ({ticket_name})",
                _evidence_view(
                    ["Termination Register", "IT Tickets"],
                    [
                        ("hr_record_id", [_cell(hr_record_id), _cell(hr_record_id)]),
                        ("employee_id", [_cell(employee_id), _cell(employee_id)]),
                        ("employee_name", [_cell(register_name, "good"), _cell(ticket_name, "bad")]),
                        ("Ticket", [_cell(""), _cell(ticket["ticket_id"])]),
                    ],
                    f"Is ticket {ticket['ticket_id']} really for {register_name}? "
                    "Ask the client which name is correct.",
                ),
                employee_name=str(register_name),
            )


        if employee_id not in hr_record_map:
            continue

        if hr_record_id not in valid_hr_records:

            register_records = (
                ", ".join(sorted(map(str, valid_hr_records)))
                if valid_hr_records else "Not found"
            )
            add_finding(
                employee_id,
                "Ticket Linked to Wrong HR Record ID",
                f"IT Tickets: ticket {ticket['ticket_id']} for employee "
                f"{employee_id} has hr_record_id {hr_record_id}. "
                f"Staff Termination Register: employee {employee_id} has "
                f"hr_record_id {register_records}.",
                f"IT Ticket: {ticket['ticket_id']} (Employee {employee_id}, "
                f"HR Record {hr_record_id}) | "
                f"Termination Register: Employee {employee_id}, "
                f"HR Record {register_records}",
                _evidence_view(
                    ["IT Tickets", "Termination Register"],
                    [
                        ("hr_record_id", [_cell(hr_record_id, "bad"),
                                          _cell(register_records, "good")]),
                        ("Ticket", [_cell(ticket["ticket_id"]), _cell("")]),
                    ],
                    f"Was {first_name_of(employee_id)}'s ticket raised from the wrong HR record?",
                ),
            )


    ticket_employee_map = (
        tickets.groupby("ticket_id")["employee_id"]
        .apply(set)
        .to_dict()
    )

    employees_with_tickets = set(tickets["employee_id"].dropna())

    physical_accounts = set()
    if "access_type" in inventory.columns:
        physical = inventory[inventory["access_type"] == "Physical"]
        physical_accounts = set(zip(
            physical["employee_id"], physical["system"], physical["account_id"]
        ))

    for _, event in events.iterrows():

        ticket_id = event["ticket_id"]

        if event["action"] == "Enable" and (pd.isna(ticket_id) or not str(ticket_id).strip()):
            continue

        if (
            event["employee_id"], event["system"], event["account_id"]
        ) in physical_accounts and (
            pd.isna(ticket_id) or not str(ticket_id).strip()
        ):
            continue

        if pd.isna(ticket_id) or not str(ticket_id).strip():

  
            if event["employee_id"] in employees_with_tickets:
                add_finding(
                    event["employee_id"],
                    "IAM Event Without Ticket",
                    f"IAM event {event['event_id']} ({event['system']}, "
                    f"{event['action']} at "
                    f"{_thai_time_text(event['event_timestamp'])}) has no "
                    "ticket reference, so it cannot be traced to a request.",
                    f"IAM Event: {event['event_id']} | Ticket: Not found",
                    _evidence_view(
                        ["IAM Events", "IT Tickets"],
                        [
                            ("Event", [_cell(event_text(event)), _cell("")]),
                            ("ticket_id", [_cell("(blank)", "bad"), _cell("")]),
                            ("Own ticket", [_cell(""), _cell(", ".join(
                                rows_for(tickets_by_employee, tickets, event["employee_id"])["ticket_id"]
                                .dropna().astype(str).tolist()), "good")]),
                        ],
                        f"Which request was {first_name_of(event['employee_id'])}'s "
                        f"{event['system']} disable made for?",
                    ),
                )

            continue

        if ticket_id not in ticket_employee_map:

            add_finding(
                event["employee_id"],
                "IAM Event Refers to Missing Ticket",
                f"IAM event {event['event_id']} refers to Ticket "
                f"{ticket_id}, which is not in the IT Tickets file.",
                f"IAM Event: {event['event_id']} | "
                f"Ticket: {ticket_id}",
                _evidence_view(
                    ["IAM Events", "IT Tickets"],
                    [
                        ("Event", [_cell(event_text(event)), _cell("")]),
                        ("Ticket used", [_cell(ticket_id, "bad"), _cell("Not in file", "bad")]),
                        ("Own ticket", [_cell(""), _cell(", ".join(
                            rows_for(tickets_by_employee, tickets, event["employee_id"])["ticket_id"]
                            .dropna().astype(str).tolist()) or "Not found", "good")]),
                    ],
                    f"Is {ticket_id} a typo, or a ticket missing from the IT Tickets export?",
                ),
            )

        elif event["employee_id"] not in ticket_employee_map[ticket_id]:

     
            employee_id = event["employee_id"]
            ticket_owners = ", ".join(sorted(map(str, ticket_employee_map[ticket_id])))
            own_tickets = ", ".join(
                rows_for(tickets_by_employee, tickets, employee_id)["ticket_id"]
                .dropna().astype(str).tolist()
            ) or "Not found"
            add_finding(
                employee_id,
                "IAM Event Uses Another Employee's Ticket",
                f"IAM Event: {event['event_id']} for employee {employee_id} "
                f"uses ticket {ticket_id}. "
                f"IT Tickets: {ticket_id} belongs to employee {ticket_owners}; "
                f"employee {employee_id}'s own ticket is {own_tickets}.",
                f"IAM Event: {event['event_id']} (Employee {employee_id}, "
                f"Ticket {ticket_id}) | "
                f"IT Ticket: {ticket_id} (Employee {ticket_owners}) | "
                f"IT Ticket: {own_tickets} (Employee {employee_id})",
                _evidence_view(
                    ["IAM Events", "IT Tickets"],
                    [
                        ("Ticket used", [_cell(ticket_id, "bad"), _cell(", ".join(
                            person(owner) for owner in sorted(map(str, ticket_employee_map[ticket_id]))))]),
                        ("Own ticket", [_cell(""), _cell(f"{own_tickets} · {person(employee_id)}", "good")]),
                        ("Event", [_cell(event_text(event)), _cell("")]),
                    ],
                    f"Why was {first_name_of(employee_id)}'s {event['system']} disable logged under "
                    f"{', '.join(first_name_of(o) for o in sorted(map(str, ticket_employee_map[ticket_id])))}'s ticket?",
                ),
            )

    successful_by_ticket = group_rows(successful_disables, ["ticket_id"])

    for _, ticket in tickets.iterrows():

        ticket_id = ticket["ticket_id"]

        completed_at = pd.to_datetime(
            ticket["completed_at"],
            errors="coerce",
            utc=True
        )

        ticket_disables = rows_for(
            successful_by_ticket, successful_disables, ticket_id
        ).dropna(subset=["event_timestamp"])

        if ticket_disables.empty or pd.isna(completed_at):
            continue

        last_disable = ticket_disables.loc[
            ticket_disables["event_timestamp"].idxmax()
        ]
        last_disable_at = last_disable["event_timestamp"]

        if completed_at < last_disable_at:

            add_finding(
                ticket["employee_id"],
                "Ticket Closed Before Disable",
                f"Ticket {ticket_id} was closed at "
                f"{_thai_time_text(completed_at)}, but its last successful "
                f"disable ({last_disable['event_id']}, {last_disable['system']}) "
                f"happened later, at {_thai_time_text(last_disable_at)}.",
                f"Ticket: {ticket_id} | "
                f"IAM Event: {last_disable['event_id']}",
                _evidence_view(
                    ["IT Tickets", "IAM Events"],
                    [
                        ("Ticket closed", [_cell(f"{_thai_time_text(completed_at)} · {ticket_id}", "bad"), _cell("")]),
                        ("Last disable", [_cell(""), _cell(event_text(last_disable), "bad")]),
                    ],
                    f"Who closed {first_name_of(ticket['employee_id'])}'s ticket before the "
                    f"{last_disable.get('system')} disable was done?",
                ),
            )

    disable_attempts = parsed_events[parsed_events["action"] == "Disable"]
    attempts_by_account = group_rows(disable_attempts, ["employee_id", "system", "account_id"])

    def failed_attempts_text(employee_id, system, account_id):
        attempts = rows_for(attempts_by_account, disable_attempts, employee_id, system, account_id)
        if attempts.empty:
            return "No disable event"
        return "; ".join(event_text(row) for _, row in attempts.iterrows()) + " (no success)"

    def enabled_again(employee_id, system, account_id, disabled_at, snapshot_at):
        enables = rows_for(enables_by_account, successful_enables, employee_id, system, account_id)
        times = enables["event_timestamp"]
        return bool(((times > disabled_at) & (times <= snapshot_at)).any())

    early_disabled = {}
    if deprovisioning is not None and "inventory_status" in deprovisioning:
        for _, row in deprovisioning.iterrows():
            snapshot = pd.to_datetime(row.get("snapshot_at"), errors="coerce", utc=True)
            last_day = row.get("last_working_day")
            if (
                row.get("audit_flag") == "Disabled Before Last Working Day"
                and row.get("inventory_status") == "Disabled"
                and not pd.isna(snapshot)
                and isinstance(last_day, str)
                and snapshot.tz_convert(LOCAL_TIMEZONE).date().isoformat() < last_day
            ):
                early_disabled[(row["employee_id"], row["system"], row["account_id"])] = last_day

    for _, account in inventory.iterrows():

        employee_id = account["employee_id"]
        system = account["system"]
        account_id = account["account_id"]
        account_status = account["account_status"]

        snapshot_at = pd.to_datetime(
            account["snapshot_at"],
            errors="coerce",
            utc=True
        )

        inventory_reference = (
            f"Inventory: Employee {employee_id} | "
            f"System: {system} | "
            f"Account: {account_id}"
        )

        if pd.isna(snapshot_at):
            continue

        matching_events = rows_for(
            disables_by_account, successful_disables,
            employee_id, system, account_id,
        ).copy()

        matching_events["event_timestamp"] = pd.to_datetime(
            matching_events["event_timestamp"],
            errors="coerce",
            utc=True
        )

        valid_event_timestamps = (
            matching_events["event_timestamp"].notna()
        )

        matching_events["event_timestamp_ns"] = (
            matching_events["event_timestamp"]
            .dt.as_unit("ns")
            .astype("int64")
        )

        snapshot_at_ns = (
            pd.Timestamp(snapshot_at)
            .as_unit("ns")
            .value
        )

        events_before_snapshot = matching_events[
            valid_event_timestamps
            & (
                matching_events["event_timestamp_ns"]
                <= snapshot_at_ns
            )
        ]

        event_ids = ", ".join(
            events_before_snapshot["event_id"].astype(str).tolist()
        )

        snapshot_text = _thai_time_text(snapshot_at)

        events_after_snapshot = matching_events[
            valid_event_timestamps
            & (
                matching_events["event_timestamp_ns"]
                > snapshot_at_ns
            )
        ]

        if (
            account_status == "Disabled"
            and events_before_snapshot.empty
            and not events_after_snapshot.empty
        ):

            first_later_event = events_after_snapshot.loc[
                events_after_snapshot["event_timestamp"].idxmin()
            ]
            last_day = early_disabled.get((employee_id, system, account_id))
            early_rows = [("Last working day", [_cell(last_day), _cell("")])] if last_day else []

            add_finding(
                employee_id,
                "Inventory Disabled Before IAM Disable",
                f"{system} account {account_id} shows Disabled in the "
                f"inventory snapshot ({snapshot_text}), but IAM only "
                "disabled it later, at "
                f"{_thai_time_text(first_later_event['event_timestamp'])}.",
                f"{inventory_reference} | "
                f"IAM Event: {first_later_event['event_id']} (after snapshot)",
                _evidence_view(
                    ["Account Inventory", "IAM Events"],
                    [
                        (system, [_cell(f"{account_status} · snapshot {snapshot_text}", "bad"), _cell("")]),
                        *early_rows,
                        ("First disable", [_cell(""), _cell(event_text(first_later_event), "bad")]),
                    ],
                    (
                        f"Why does the inventory show {first_name_of(employee_id)}'s {system} "
                        f"account Disabled before the last working day ({last_day})? "
                        "Was a timestamp wrong?"
                        if last_day else
                        "Was the inventory export taken after the disable, or is a timestamp wrong?"
                    ),
                ),
            )

        elif (
            account_status == "Disabled"
            and events_before_snapshot.empty
            and (employee_id, system, account_id) in early_disabled
        ):

            last_day = early_disabled[(employee_id, system, account_id)]
            add_finding(
                employee_id,
                "Inventory Disabled Before IAM Disable",
                f"{system} account {account_id} shows Disabled in the "
                f"inventory snapshot ({snapshot_text}), before the last "
                f"working day ({last_day}), and IAM has no successful "
                "disable for this account.",
                f"{inventory_reference} | "
                "IAM Event: No successful disable found",
                _evidence_view(
                    ["Account Inventory", "IAM Events"],
                    [
                        (system, [_cell(f"{account_status} · snapshot {snapshot_text}", "bad"), _cell("")]),
                        ("Last working day", [_cell(last_day), _cell("")]),
                        ("IAM", [_cell(""), _cell(failed_attempts_text(employee_id, system, account_id), "bad")]),
                    ],
                    f"Why was {first_name_of(employee_id)}'s {system} account disabled "
                    "while the employee was still working, and who disabled it outside IAM?",
                ),
            )

        elif (
            account_status == "Disabled"
            and events_before_snapshot.empty
        ):

            add_finding(
                employee_id,
                "Inventory Disabled Without Successful IAM Disable",
                f"{system} account {account_id} shows Disabled in the "
                f"inventory snapshot ({snapshot_text}), but IAM has no "
                "successful disable for this account (no event, or the "
                "disable failed).",
                f"{inventory_reference} | "
                "IAM Event: No successful disable found",
                _evidence_view(
                    ["Account Inventory", "IAM Events"],
                    [
                        (system, [_cell(f"{account_status} · snapshot {snapshot_text}"), _cell("")]),
                        ("IAM", [_cell(""), _cell(failed_attempts_text(employee_id, system, account_id), "bad")]),
                    ],
                    f"Who disabled {first_name_of(employee_id)}'s {system} account outside IAM?",
                ),
            )

        elif (
            account_status == "Active"
            and not events_before_snapshot.empty
            and not enabled_again(employee_id, system, account_id,
                                  events_before_snapshot["event_timestamp"].max(),
                                  snapshot_at)
        ):

            add_finding(
                employee_id,
                "IAM Disabled but Inventory Active",
                f"IAM disabled {system} account {account_id} at "
                f"{_thai_time_text(events_before_snapshot['event_timestamp'].min())}, "
                f"but the inventory snapshot ({snapshot_text}) "
                "still shows Active.",
                f"{inventory_reference} | "
                f"IAM Event: {event_ids}",
                _evidence_view(
                    ["IAM Events", "Account Inventory"],
                    [
                        (system, [_cell(event_text(events_before_snapshot.loc[
                            events_before_snapshot["event_timestamp"].idxmin()])), _cell("")]),
                        ("Snapshot", [_cell(""), _cell(f"{account_status} · {snapshot_text}", "bad")]),
                    ],
                    f"Is {first_name_of(employee_id)}'s {system} account still usable? Check the live system.",
                ),
            )

    events_by_employee = group_rows(parsed_events, ["employee_id"])

    def iam_summary_text(employee_id):
        rows = rows_for(events_by_employee, parsed_events, employee_id)
        if rows.empty:
            return "No IAM events"
        systems = ", ".join(sorted(rows["system"].dropna().astype(str).unique()))
        first = _thai_time_text(rows["event_timestamp"].min())
        return f"{len(rows)} event(s) ({systems}) · first {first}"

    # 5. Check that each terminated employee has an IT deprovisioning ticket.
    for _, employee in hr.iterrows():
        employee_id = employee["employee_id"]
        hr_record_id = employee["hr_record_id"]

        employee_tickets = rows_for(tickets_by_employee, tickets, employee_id)

        if employee_tickets.empty:
            add_finding(
                employee_id,
                "No Ticket for Terminated Employee",
                "No ticket in IT Action Tickets for employee "
                f"{employee_id} (HR record {hr_record_id}).",
                f"HR Record: {hr_record_id} | Ticket: Not found",
                _evidence_view(
                    ["Termination Register", "IT Tickets"],
                    [
                        ("Employee", [_cell(f"{person(employee_id)} · {hr_record_id}"), _cell("")]),
                        ("Ticket", [_cell(""), _cell("Not found", "bad")]),
                        ("IAM events", [_cell(iam_summary_text(employee_id)), _cell("")]),
                    ],
                    f"Who requested {first_name_of(employee_id)}'s disables without a ticket?",
                ),
            )


    for _, interpretation in ticket_interpretation.iterrows():

        ticket_id = interpretation["ticket_id"]
        employee_id = interpretation["employee_id"]
        note_value = interpretation.get("closure_note")
        note_text = (
            f'"{note_value}"'
            if note_value is not None and not pd.isna(note_value) and str(note_value).strip()
            else "(blank)"
        )

        completed_systems_value = interpretation["completed_systems"]

        try:

            if isinstance(completed_systems_value, list):

                completed_systems = completed_systems_value

            elif pd.isna(completed_systems_value):

                completed_systems = None

            else:

                completed_systems = json.loads(
                    completed_systems_value
                )

            if not isinstance(completed_systems, list):
                completed_systems = None

        except (json.JSONDecodeError, TypeError):

            completed_systems = None

        if completed_systems is None:

            add_finding(
                employee_id,
                "Ticket Interpretation Invalid",
                f"Ticket {ticket_id} has missing or invalid "
                "completed_systems data",
                f"Ticket: {ticket_id} | "
                f"Completed Systems: {completed_systems_value}",
                _evidence_view(
                    ["IT Tickets"],
                    [
                        ("Note", [_cell(note_text)]),
                        ("Reader result", [_cell("Invalid", "bad")]),
                    ],
                    f"Review {first_name_of(employee_id)}'s closure note on {ticket_id} manually.",
                ),
            )

        else:

            for system in completed_systems:

                matching_iam_events = rows_for(
                    disables_by_ticket, successful_disables,
                    ticket_id, employee_id, system,
                )

                if matching_iam_events.empty:

                    add_finding(
                        employee_id,
                        "Ticket Note Says Disabled, but No Disable in IAM Event for the System",
                        f"Ticket {ticket_id} closure note says {system} "
                        "was disabled, but IAM has no successful "
                        f"{system} disable for this ticket.",
                        f"Ticket: {ticket_id} | "
                        f"System: {system} | "
                        "IAM Event: Not found",
                        _evidence_view(
                            ["IT Tickets", "IAM Events"],
                            [
                                ("Note", [_cell(f"{note_text} · {ticket_id}"), _cell("")]),
                                (system, [_cell("Claimed disabled"),
                                          _cell(f"No successful disable under {ticket_id}", "bad")]),
                            ],
                            f"Was {first_name_of(employee_id)}'s {system} disabled under another "
                            "ticket, or not at all?",
                        ),
                    )

        mentioned_systems = interpretation.get(
            "mentioned_systems", []
        )
        verification_systems = interpretation.get(
            "verification_systems", []
        )

        if not isinstance(mentioned_systems, list):
            mentioned_systems = []
        if not isinstance(verification_systems, list):
            verification_systems = []

        systems_without_confirmed_status = [
            system for system in mentioned_systems
            if system not in completed_systems
            and system not in verification_systems
        ] if completed_systems is not None else []


        unclear_terms = interpretation.get("unclear_terms", [])
        if not isinstance(unclear_terms, list):
            unclear_terms = []
        unclear_rows = [
            (f"'{term}'", [_cell(f"Not confirmed: {' or '.join(own)}", "bad")])
            for term, own in unclear_terms
        ]

        if systems_without_confirmed_status or unclear_rows:
            unclear_text = "; ".join(
                f"'{term}' could be {' or '.join(own)}" for term, own in unclear_terms
            )
            named = ", ".join(systems_without_confirmed_status)
            add_finding(
                employee_id,
                "Ticket Note Completion Not Confirmed",
                (
                    f"Ticket {ticket_id} mentions {named} but does not explicitly "
                    "confirm their deprovisioning or state that verification is required."
                    if named else ""
                ) + (f"{' ' if named else ''}Ticket {ticket_id}: {unclear_text}." if unclear_text else ""),
                f"Ticket: {ticket_id} | "
                f"Closure Note: {interpretation.get('summary', '-')}",
                _evidence_view(
                    ["IT Tickets"],
                    [("Note", [_cell(f"{note_text} · {ticket_id}")])] + [
                        (system, [_cell("Not confirmed", "bad")])
                        for system in systems_without_confirmed_status
                    ] + unclear_rows,
                    f"Was {named or ' / '.join(' or '.join(own) for _, own in unclear_terms)} "
                    f"disabled for {first_name_of(employee_id)}? Ask IT for confirmation.",
                ),
            )

        spelling_fixes = interpretation.get("spelling_fixes", [])
        if isinstance(spelling_fixes, list) and spelling_fixes:
            readings = "; ".join(
                f"Note spelling '{word}' was read as {system}"
                for word, system in spelling_fixes
            )
            add_finding(
                employee_id,
                "Ticket Note Spelling Incorrect",
                f"Ticket {ticket_id}: {readings}.",
                f"Ticket: {ticket_id} | Closure Note: {note_text}",
                _evidence_view(
                    ["IT Tickets"],
                    [("Note", [_cell(f"{note_text} · {ticket_id}")])] + [
                        (f"'{word}'", [_cell(f"Read as {system}", "bad")])
                        for word, system in spelling_fixes
                    ],
                    f"Ask IT to confirm the system names in {first_name_of(employee_id)}'s note.",
                ),
            )

        insufficient_detail = interpretation.get(
            "insufficient_detail", False
        )

        note_is_blank = "closure_note" in interpretation.index and note_text == "(blank)"
        if str(insufficient_detail).strip().lower() in ("true", "1") and not note_is_blank:
            add_finding(
                employee_id,
                "Ticket Note Insufficient Detail",
                f"Ticket {ticket_id} does not identify a specific "
                "system whose deprovisioning can be reconciled.",
                f"Ticket: {ticket_id} | "
                f"Closure Note: {interpretation.get('summary', '-')}",
                _evidence_view(
                    ["IT Tickets"],
                    [
                        ("Note", [_cell(f"{note_text} · {ticket_id}")]),
                        ("Systems named", [_cell("None", "bad")]),
                    ],
                    f"Ask IT which systems were disabled for {first_name_of(employee_id)}.",
                ),
            )

        requires_verification = interpretation[
            "requires_verification"
        ]

        if str(requires_verification).strip().lower() in (
            "true", "1"
        ):

            add_finding(
                employee_id,
                "Ticket Note Requires Verification",
                f"Ticket {ticket_id} contains a closure note "
                "requiring additional verification",
                f"Ticket: {ticket_id} | "
                f"Closure Note: {interpretation['summary']}",
                _evidence_view(
                    ["IT Tickets"],
                    [("Note", [_cell(f"{note_text} · {ticket_id}")])] + [
                        (system, [_cell("Verification required", "bad")])
                        for system in (verification_systems or ["(not named)"])
                    ],
                    f"Was the verification done for {first_name_of(employee_id)}? Request the result.",
                ),
            )

    policy = full_policy(policy)
    required_methods = required_physical_methods(policy)
    inventory_by_employee = group_rows(inventory, ["employee_id"])
    register_ids = set(hr["employee_id"].dropna())

    late_accounts = (
        deprovisioning[deprovisioning["was_late"] & (deprovisioning["access_type"] == "Logical")]
        if deprovisioning is not None and "was_late" in deprovisioning
        else None
    )

    def by_text(person_id, name):
        return " ".join(
            str(part) for part in (person_id, name)
            if part is not None and not pd.isna(part) and str(part).strip()
        )

    for _, employee in hr.iterrows():
        employee_id = employee["employee_id"]
        name = first_name_of(employee_id)
        last_working_date = local_day_start(employee["last_working_day"])
        hr_record_id = employee["hr_record_id"]

        # --- HR record time ---
        hr_raw = employee.get("hr_submitted_at")
        hr_at = pd.to_datetime(hr_raw, errors="coerce", utc=True)
        hr_by = by_text(employee.get("hr_submitted_by_id"), employee.get("hr_submitted_by_name"))
        hr_deadline = time_on_day(last_working_date, policy["HrRecordDeadline"])

        has_hr_time = "hr_submitted_at" in hr.columns
        if not has_hr_time:
            pass
        elif pd.isna(hr_at):
            add_finding(
                employee_id,
                "HR Submission Time Not Found",
                f"Staff Termination Register: HR record {hr_record_id} has no valid "
                f"hr_submitted_at ({'blank' if pd.isna(hr_raw) or not str(hr_raw).strip() else hr_raw}).",
                f"HR Record: {hr_record_id} | hr_submitted_at: Not found",
                _evidence_view(
                    ["Termination Register"],
                    [
                        ("Employee", [_cell(f"{person(employee_id)} · {hr_record_id}")]),
                        ("hr_submitted_at", [_cell("Not found", "bad")]),
                        ("Recorded by", [_cell(hr_by)]),
                    ],
                    f"When did HR record {name} as a leaver? Ask HR for the record time.",
                ),
            )
        elif not pd.isna(hr_deadline) and hr_at > hr_deadline:
            add_finding(
                employee_id,
                "HR Notification Late",
                f"HR recorded {person(employee_id)} at {_thai_time_text(hr_at)}, after "
                f"the HR record deadline {_thai_time_text(hr_deadline)[:16]}.",
                f"HR Record: {hr_record_id} | hr_submitted_at: {_thai_time_text(hr_at)}",
                _evidence_view(
                    ["Company Policy", "Termination Register"],
                    [
                        ("Last working day", [_cell(""), _cell(employee["last_working_day"])]),
                        ("HR record", [_cell(f"By {_thai_time_text(hr_deadline)[:16]}"),
                                       _cell(_thai_time_text(hr_at), "bad")]),
                        ("Recorded by", [_cell(""), _cell(hr_by)]),
                    ],
                    f"Why did HR record {name} after the deadline?",
                ),
            )

        # --- Ticket opening time ---
        employee_tickets = rows_for(tickets_by_employee, tickets, employee_id)
        if not employee_tickets.empty and "created_at" in employee_tickets:
            created = pd.to_datetime(employee_tickets["created_at"], errors="coerce", utc=True)
            if created.isna().all():
                add_finding(
                    employee_id,
                    "Time of Opening Ticket Not Found",
                    f"IT Tickets: {', '.join(employee_tickets['ticket_id'].astype(str))} "
                    "have no valid created_at.",
                    f"Ticket: {', '.join(employee_tickets['ticket_id'].astype(str))} | created_at: Not found",
                    _evidence_view(
                        ["IT Tickets"],
                        [
                            ("Ticket", [_cell(", ".join(employee_tickets["ticket_id"].astype(str)))]),
                            ("created_at", [_cell("Not found", "bad")]),
                        ],
                        f"When was {name}'s IT ticket opened? Ask the service desk.",
                    ),
                )
            elif not pd.isna(hr_at):
                first = created.idxmin()
                opened_at = created[first]
                ticket = employee_tickets.loc[first]
                ticket_deadline = hr_at + pd.Timedelta(
                    hours=int(policy["TicketOpenHours"]), seconds=59
                )
                if opened_at > ticket_deadline:
                    add_finding(
                        employee_id,
                        "Ticket Opened Late",
                        f"Ticket {ticket['ticket_id']} was opened at {_thai_time_text(opened_at)}, "
                        f"more than {policy['TicketOpenHours']} h after the HR record "
                        f"({_thai_time_text(hr_at)}).",
                        f"Ticket: {ticket['ticket_id']} | created_at: {_thai_time_text(opened_at)}",
                        _evidence_view(
                            ["Termination Register", "IT Tickets"],
                            [
                                ("HR recorded", [_cell(f"{_thai_time_text(hr_at)} · {hr_by}"), _cell("")]),
                                ("Ticket opened", [
                                    _cell(f"By {_thai_time_text(ticket_deadline)[:16]} "
                                          f"({policy['TicketOpenHours']} h)"),
                                    _cell(f"{_thai_time_text(opened_at)} · {ticket['ticket_id']}", "bad"),
                                ]),
                                ("Opened by", [_cell(""), _cell(by_text(
                                    ticket.get("created_by_id"), ticket.get("created_by_name")))]),
                            ],
                            f"Why did the service desk open {name}'s ticket late?",
                        ),
                    )

        approval = late_disable_approval(employee)
        if approval is not None:
            own_late = (
                late_accounts[late_accounts["employee_id"] == employee_id]
                if late_accounts is not None else None
            )
            used = own_late is not None and not own_late.empty
     
            check_deadline = (
                pd.to_datetime(own_late["deadline_at"], utc=True).min() if used
                else time_on_day(last_working_date, policy["NormalDeadline"])
            )
       
            if used:
                privileged = (own_late["account_type"] == "Privileged").any()
                check_deadline = time_on_day(
                    last_working_date,
                    policy["PrivilegedDeadline" if privileged else "NormalDeadline"],
                )
            problems = approval_problems(approval, employee_id, check_deadline)
            approver = (
                f"{by_text(approval['exception_approved_by_id'], approval['exception_approved_by_name'])}"
                f" ({approval['exception_approved_position'] if not pd.isna(approval['exception_approved_position']) else '-'})"
            )
            approval_rows = [
                ("Approved by", [_cell(approver, "bad" if any("position" in p or "leaver" in p for p in problems) else "")]),
                ("Approved at", [_cell(_thai_time_text(approval["exception_approved_at"]) or "Not found",
                                       "bad" if any("after the deadline" in p or "approved_at" in p for p in problems) else "")]),
                ("Until", [_cell(_thai_time_text(approval["exception_until"]) or "Not found",
                                 "bad" if any("exception_until" in p for p in problems) else "")]),
            ]

            if problems:
                add_finding(
                    employee_id,
                    "Late Disable Approval Not Valid",
                    " ".join(problems),
                    f"HR Record: {hr_record_id} | Approval: {approver}",
                    _evidence_view(
                        ["Termination Register"],
                        approval_rows + [("Problem", [_cell(" ".join(problems), "bad")])],
                        f"Who really approved the late disable for {name}, and when?",
                    ),
                )

            if not used:
                add_finding(
                    employee_id,
                    "Late Disable Approved But Disabled On Time",
                    f"A late disable was approved for {person(employee_id)}, but every "
                    "account was disabled by its deadline.",
                    f"HR Record: {hr_record_id} | Approval: {approver}",
                    _evidence_view(
                        ["Termination Register", "IAM Events"],
                        [(label, [cells[0], _cell("")]) for label, cells in approval_rows]
                        + [("Accounts", [_cell(""), _cell("All disabled on time", "good")])],
                        f"Why was a late disable approved for {name} when it wasn't needed?",
                    ),
                )

     
        if str(employee.get("hr_submitted_by_id")).strip() == str(employee_id):
            add_finding(
                employee_id,
                "Self Deprovisioning",
                f"HR record {hr_record_id} for {person(employee_id)} was submitted by "
                f"{doer_name(employee_id, employee.get('hr_submitted_by_name'))}, the leaver, not by HR.",
                f"HR Record: {hr_record_id} | Submitted by: {employee_id}",
                _evidence_view(
                    ["Termination Register"],
                    [
                        ("Leaver", [_cell(person(employee_id))]),
                        ("HR record submitted by", [_cell(hr_by, "bad")]),
                    ],
                    f"Who confirmed {name}'s HR record when {name} recorded it?",
                ),
            )

        for _, ticket in employee_tickets.iterrows():
            for column, verb in (("created_by_id", "created"), ("closed_by_id", "closed")):
                if str(ticket.get(column)).strip() == str(employee_id):
                    by = by_text(ticket.get(column), ticket.get(column.replace("_id", "_name")))
                    add_finding(
                        employee_id,
                        "Self Deprovisioning",
                        f"Ticket {ticket['ticket_id']} for {person(employee_id)} was {verb} by "
                        f"{doer_name(employee_id, ticket.get(column.replace('_id', '_name')))}, the leaver.",
                        f"Ticket: {ticket['ticket_id']} | {verb.title()} by: {employee_id}",
                        _evidence_view(
                            ["Termination Register", "IT Tickets"],
                            [
                                ("Leaver", [_cell(person(employee_id)), _cell("")]),
                                (f"Ticket {verb} by", [_cell(""), _cell(f"{by} · {ticket['ticket_id']}", "bad")]),
                            ],
                            f"Who checked {name}'s ticket when {name} {verb} it?",
                        ),
                    )

        if "performed_by_id" in parsed_events:
            own_events = rows_for(events_by_employee, parsed_events, employee_id)
            for _, event in own_events.iterrows():
                if str(event.get("performed_by_id")).strip() != str(employee_id):
                    continue
                by = by_text(event.get("performed_by_id"), event.get("performed_by_name"))
                what = (
                    f"{event['system']} password of {person(employee_id)} was reset"
                    if event["action"] == "Password Reset"
                    else f"{event['system']} of {person(employee_id)} was disabled"
                )
                add_finding(
                    employee_id,
                    "Self Deprovisioning",
                    f"{what} by {doer_name(employee_id, event.get('performed_by_name'))}, the leaver.",
                    f"IAM Event: {event['event_id']} | Performed by: {employee_id}",
                    _evidence_view(
                        ["Termination Register", "IAM Events"],
                        [
                            ("Leaver", [_cell(person(employee_id)), _cell("")]),
                            ("Done by", [_cell(""), _cell(by, "bad")]),
                            ("Event", [_cell(""), _cell(f"{event_text(event)} · {event['action']}")]),
                        ],
                        f"Who confirmed {name}'s {event['system']} access was fully removed?",
                    ),
                )


        if required_methods:
            own_inventory = rows_for(inventory_by_employee, inventory, employee_id)
            have = set(own_inventory["system"].dropna())
            missing = [method for method in required_methods if method not in have]
            if missing:
                rows = []
                for method in required_methods:
                    found = own_inventory[own_inventory["system"] == method]
                    rows.append((method, [
                        _cell("Required"),
                        _cell("Not found", "bad") if found.empty
                        else _cell(f"{found['account_status'].iloc[0]} · {found['account_id'].iloc[0]}"),
                    ]))
                add_finding(
                    employee_id,
                    "Physical Access Not Found",
                    f"Account Inventory has no {', '.join(missing)} for {person(employee_id)}, "
                    "although the company policy requires it.",
                    f"Inventory: {', '.join(missing)} not found",
                    _evidence_view(
                        ["Company Policy", "Account Inventory"],
                        rows,
                        f"Was {name}'s {', '.join(missing)} access removed? "
                        f"{'It is' if len(missing) == 1 else 'They are'} not in the inventory.",
                    ),
                )


    def system_key(value):
        return str(value).strip().casefold()

    def is_placeholder(value):
        return str(value).strip().startswith("(blank")

    known_systems = list(dict.fromkeys(
        [str(s).strip() for s in inventory["system"].dropna() if str(s).strip()]
        + list(SYSTEM_ALIASES)
    ))
    events_by_employee = group_rows(parsed_events, ["employee_id"])
    has_notes = "closure_note" in tickets.columns

    for employee_id in sorted(register_ids, key=str):
        own = rows_for(inventory_by_employee, inventory, employee_id)
        own_keys = {system_key(s) for s in own["system"].dropna()}
        if any(is_placeholder(s) for s in own["system"].dropna()):
            continue
        missing = {}

        def entry(system):
            key = system_key(system)
            return missing.setdefault(key, {"system": str(system).strip(), "events": [], "tickets": []})

        for _, event in rows_for(events_by_employee, parsed_events, employee_id).iterrows():
            system = event.get("system")
            if pd.isna(system) or not str(system).strip() or system_key(system) in own_keys \
                    or is_placeholder(system):
                continue
            entry(system)["events"].append(event)

        if has_notes:
            others = [s for s in known_systems if system_key(s) not in own_keys]
            own_names = [str(s).strip() for s in own["system"].dropna()]
            for _, ticket in rows_for(tickets_by_employee, tickets, employee_id).iterrows():
                note = ticket.get("closure_note")
                if pd.isna(note) or not str(note).strip():
                    continue
                for system in named_systems(note, own_names + others):
                    if system_key(system) in own_keys:
                        continue
                    found = entry(system)
                    if ticket["ticket_id"] not in found["tickets"]:
                        found["tickets"].append(ticket["ticket_id"])

        if "email" not in own_keys and "email" not in missing:
            add_finding(
                employee_id,
                "Email System Not Found In Inventory",
                f"Account Inventory has no Email account for {person(employee_id)}, "
                "although every leaver is expected to have one.",
                "Inventory: Email not found | IAM: None | Tickets: Not mentioned",
                _evidence_view(
                    ["Account Inventory", "IAM Events", "IT Tickets"],
                    [("Email", [
                        _cell("Not found", "bad"),
                        _cell("No event"),
                        _cell("Not mentioned"),
                    ])],
                    f"Does {first_name_of(employee_id)} have an Email account? If yes, "
                    "why is it missing from the Account Inventory, and was it removed?",
                ),
            )

        for item in missing.values():
            system = item["system"]
            sources = []
            if item["events"]:
                sources.append("IAM Events")
            if item["tickets"]:
                sources.append("the ticket note")
            events_text = "; ".join(
                f"{event_text(e)} ({e.get('action')})" for e in item["events"]
            ) or "No event"
            tickets_text = ", ".join(map(str, item["tickets"])) or "Not mentioned"
            add_finding(
                employee_id,
                "Granted System Not Found In Inventory",
                f"{' and '.join(sources).capitalize() if sources[0] != 'IAM Events' else ' and '.join(sources)} "
                f"show{'s' if len(sources) == 1 else ''} "
                f"{system} for {person(employee_id)}, but the Account Inventory has "
                f"no {system} account for this employee, so it was not audited.",
                f"Inventory: {system} not found | IAM: "
                f"{', '.join(str(e.get('event_id')) for e in item['events']) or 'None'} | "
                f"Tickets: {', '.join(map(str, item['tickets'])) or 'None'}",
                _evidence_view(
                    ["Account Inventory", "IAM Events", "IT Tickets"],
                    [(system, [
                        _cell("Not found", "bad"),
                        _cell(events_text),
                        _cell(tickets_text),
                    ])],
                    f"Does {first_name_of(employee_id)} have a {system} account? If yes, "
                    "why is it missing from the Account Inventory, and was it removed?",
                ),
            )

    if deprovisioning is not None and "password_reset" in deprovisioning:
        late_disabled = deprovisioning[
            deprovisioning["was_late"].fillna(False).astype(bool)
            & (deprovisioning["access_type"] == "Logical")
            & (deprovisioning["late_disable_approved"] == "Yes")
            & (deprovisioning["password_reset"] == "No")
        ]
        for employee_id, accounts in late_disabled.groupby("employee_id", sort=True):
            not_reset = [
                (account, time_on_day(local_day_start(account["last_working_day"]), policy[
                    "PrivilegedDeadline" if account["account_type"] == "Privileged"
                    else "NormalDeadline"]))
                for _, account in accounts.iterrows()
            ]
            if not not_reset:
                continue
            systems = ", ".join(str(account["system"]) for account, _ in not_reset)

            def state_text(account):
                if account["inventory_status"] == "Active":
                    return f"still Active at {_thai_time_text(pd.to_datetime(account['snapshot_at'], utc=True))}"
                return f"disabled {_thai_time_text(pd.to_datetime(account['disabled_at'], utc=True))}"

            add_finding(
                employee_id,
                "Password Not Reset Before Deadline",
                f"{systems} of {person(employee_id)} "
                f"{'has' if len(not_reset) == 1 else 'have'} a late disable approval, "
                "but IAM has no successful password reset by the policy deadline.",
                " | ".join(
                    f"{account['system']}: deadline {_thai_time_text(deadline)}, "
                    f"{state_text(account)}, password reset: None"
                    for account, deadline in not_reset
                ),
                _evidence_view(
                    ["Deadline", "IAM Events"],
                    [
                        (str(account["system"]), [
                            _cell(f"{account['account_type']} · {_thai_time_text(deadline)}"),
                            _cell(f"{state_text(account).capitalize()} · "
                                  "no password reset by the deadline", "bad"),
                        ])
                        for account, deadline in not_reset
                    ],
                    f"Could {first_name_of(employee_id)} still sign in to "
                    f"{'this account' if len(not_reset) == 1 else 'these accounts'} "
                    "after the deadline? Was the password reset in another way?",
                ),
            )

    removal_events = parsed_events[parsed_events["action"].isin(["Disable", "Password Reset"])]
    outsiders = (
        set(tickets["employee_id"].dropna()) | set(removal_events["employee_id"].dropna())
    ) - register_ids
    for employee_id in sorted(outsiders, key=str):
        own_tickets = rows_for(tickets_by_employee, tickets, employee_id)
        name = first_name_of(employee_id)
        add_finding(
            employee_id,
            "Employee Not Found Termination Register",
            f"{person(employee_id)} has IT tickets or IAM disables, but is not in the "
            "Staff Termination Register.",
            f"Termination Register: Not found | Tickets: "
            f"{', '.join(own_tickets['ticket_id'].astype(str)) or 'None'}",
            _evidence_view(
                ["Termination Register", "IT Tickets", "IAM Events"],
                [
                    ("Employee", [_cell("Not found", "bad"), _cell(person(employee_id)), _cell("")]),
                    ("Evidence", [
                        _cell(""),
                        _cell(", ".join(
                            f"{t['ticket_id']} · created {_thai_time_text(t.get('created_at')) or '-'}"
                            for _, t in own_tickets.iterrows()) or "No ticket"),
                        _cell(iam_summary_text(employee_id)),
                    ]),
                ],
                f"Did {name} leave the company? If yes, why is the employee missing from "
                "the Termination Register?",
            ),
        )


    for item in data_issues or []:
        rows_text = ", ".join(str(n) for n in item["rows"])
        where = f"{item['file']} row{'s' if len(item['rows']) > 1 else ''} {rows_text}"
        known = item["employee_id"] is not None
        columns_text = ", ".join(item["columns"])

 
        records = item.get("records") or []
        labels = list(dict.fromkeys(label for record in records for label, _ in record))
        values = [dict(record) for record in records]
        table = []
        for label in labels:
            cells = [record.get(label, "Blank") for record in values]
            differs = len(set(cells)) > 1
            table.append((label, [
                _cell(cell, "bad" if label in item["columns"]
                      or (len(cells) > 1 and differs) else "")
                for cell in cells
            ]))
        headers = (
            [f"{item['file']} · Row {n}" for n in item["rows"]]
            if len(records) > 1 else [f"{item['file']} · Row {rows_text}"]
        )
        problem_cells = [_cell(item.get("short") or item["problem"].split(". ")[0], "bad")] + [
            _cell("") for _ in records[1:]
        ]

        if len(records) >= 5:
            first_employee = values[0].get("employee_id")
            headers = [item["file"]]
            table = [
                (f"Row {number}", [_cell(
                    " · ".join(record.values()),
                    "bad" if record.get("employee_id") != first_employee else "",
                )])
                for number, record in zip(item["rows"], values)
            ]
            problem_cells = [_cell(item.get("short") or item["problem"].split(". ")[0], "bad")]

        add_finding(
            item["employee_id"] if known else where,
            item["issue"],
            f"{where}: {item['problem']}",
            f"{where} | {columns_text}",
            _evidence_view(
                headers,
                table + [("Problem", problem_cells)],
                f"Ask the client to correct {columns_text} in {where}.",
            ),
            employee_name=None if known else (item["employee_name"] or "Unknown employee"),
        )


    report = pd.DataFrame(
        findings,
        columns=[
            "employee_id",
            "employee_name",
            "issue",
            "details",
            "evidence_reference",
            "summary",
            "evidence_view",
        ]
    )

    return report


def _thai_time_text(value):
    """Readable Thai time, e.g. 2025-06-12 11:00:00 (same as Disabled At)."""
    timestamp = pd.to_datetime(value, errors="coerce", utc=True)

    if pd.isna(timestamp):
        return None

    return timestamp.tz_convert(LOCAL_TIMEZONE).strftime("%Y-%m-%d %H:%M:%S")


def related_iam_events(evidence_consistency, tickets, events):
    
    if evidence_consistency.empty:
        return {}

    employee_ids = (
        evidence_consistency.loc[
            evidence_consistency["issue"] == "No Ticket for Terminated Employee",
            "employee_id",
        ]
        .dropna()
        .unique()
    )

    known_tickets = set(tickets["ticket_id"].dropna())
    related = {}

    for employee_id in employee_ids:
        employee_events = events[events["employee_id"] == employee_id].copy()

        if employee_events.empty:
            continue

        employee_events["_sort_time"] = pd.to_datetime(
            employee_events["event_timestamp"], errors="coerce", utc=True
        )
        employee_events = employee_events.sort_values(
            "_sort_time", na_position="last"
        )

        rows = []
        for _, event in employee_events.iterrows():
            ticket_id = event["ticket_id"]

            if pd.isna(ticket_id) or not str(ticket_id).strip():
                ticket = "Not found"
            elif ticket_id in known_tickets:
                ticket = str(ticket_id)
            else:
                ticket = f"{ticket_id} (not found)"

            rows.append({
                "event_id": event["event_id"],
                "system": event["system"],
                "account_id": event["account_id"],
                "action": event["action"],
                "event_at": _thai_time_text(event["event_timestamp"]),
                "event_status": event["event_status"],
                "ticket": ticket,
            })

        related[employee_id] = rows

    return related