import pandas as pd

from src.audit_engine.thai_time import LOCAL_TIMEZONE, local_day_start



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


REQUIRED_SYSTEMS = [
    "Email",
]

DEFAULT_POLICY = {
    "HrRecordDeadline": "18:00",
    "TicketOpenHours": 2,
    "PrivilegedDeadline": "20:00",
    "NormalDeadline": "23:59",
    "StaffBadgeRequired": False,
    "FingerprintRequired": False,
    "FaceScanRequired": False,
}

# Physical access
PHYSICAL_METHODS = {
    "StaffBadgeRequired": "Staff Badge",
    "FingerprintRequired": "Fingerprint",
    "FaceScanRequired": "Face Scan",
}

# Late disable approval (columns of the Staff Termination Register).
APPROVAL_FIELDS = [
    "exception_approved_by_id",
    "exception_approved_by_name",
    "exception_approved_position",
    "exception_approved_at",
    "exception_until",
]
APPROVER_POSITIONS = ("Manager", "Director", "Executive")


def full_policy(policy):
    """The company policy with the suggested values for anything not given."""
    return {**DEFAULT_POLICY, **(policy or {})}


def required_physical_methods(policy):
    """['Staff Badge', 'Fingerprint'] when the policy ticks those boxes."""
    policy = full_policy(policy)
    return [name for key, name in PHYSICAL_METHODS.items() if policy.get(key)]


def time_on_day(day_start, clock_text):
    """00:00 of a day + "20:00" -> that day at 20:00:59 (the whole minute counts)."""
    if pd.isna(day_start):
        return pd.NaT
    hours, minutes = str(clock_text).split(":")[:2]
    return day_start + pd.Timedelta(hours=int(hours), minutes=int(minutes), seconds=59)


def _blank(value):
    return value is None or (not isinstance(value, str) and pd.isna(value)) or str(value).strip() == ""


def thai_text(value):
    """2026-03-10 20:00 (Thai time), for messages."""
    if value is None or pd.isna(value):
        return "-"
    return pd.Timestamp(value).tz_convert(LOCAL_TIMEZONE).strftime("%Y-%m-%d %H:%M")


def late_disable_approval(employee):
    """The approval columns of one register row, or None when all are blank."""
    values = {field: employee.get(field) for field in APPROVAL_FIELDS}
    if all(_blank(value) for value in values.values()):
        return None
    return values


def approval_problems(approval, employee_id, deadline):
    """Reasons why a late disable approval cannot be used (empty = valid).

    Valid: all 5 columns filled, approver is a Manager, Director or Executive,
    the approver is not the leaver, and it was approved by the deadline.
    """
    problems = []

    missing = [field for field in APPROVAL_FIELDS if _blank(approval[field])]
    if missing:
        problems.append(f"Approval details are incomplete: {', '.join(missing)} missing.")

    position = approval["exception_approved_position"]
    if not _blank(position) and str(position).strip() not in APPROVER_POSITIONS:
        problems.append(
            f"Approver position '{str(position).strip()}' is not Manager, Director or Executive."
        )

    approver = approval["exception_approved_by_id"]
    if not _blank(approver) and str(approver).strip() == str(employee_id):
        problems.append("The approval was given by the leaver.")

    for field in ("exception_approved_at", "exception_until"):
        if not _blank(approval[field]) and pd.isna(_normalize_timestamp(approval[field])):
            problems.append(f"{field} is not a valid date and time.")

    approved_at = _normalize_timestamp(approval["exception_approved_at"])
    if (
        not pd.isna(approved_at)
        and not pd.isna(deadline)
        and approved_at > deadline
    ):
        problems.append(
            f"The approval was given at {thai_text(approved_at)}, after the "
            f"deadline ({thai_text(deadline)})."
        )

    return problems


def deadline_for(last_working_date, account_type, access_type, policy):
    """Deadline of one account: a time on the last working day.

    Privileged logical accounts use the privileged deadline. Normal accounts
    and all physical access (badge, fingerprint, rooms) use the normal one.
    "By 20:00" includes the whole minute, up to 20:00:59.
    """
    if pd.isna(last_working_date):
        return pd.NaT

    policy = full_policy(policy)
    use_privileged = account_type == "Privileged" and access_type != "Physical"

    return time_on_day(
        last_working_date,
        policy["PrivilegedDeadline" if use_privileged else "NormalDeadline"],
    )


def _normalize_timestamp(value):
    """
    Convert a value to pandas Timestamp with nanosecond resolution.
    Invalid or missing values return NaT.
    """
    timestamp = pd.to_datetime(
        value,
        errors="coerce",
        utc=True
    )

    if pd.isna(timestamp):
        return pd.NaT

    return pd.Timestamp(timestamp).as_unit("ns")


def _normalize_termination_date(value):
    """
    Normalize HR termination date to 00:00:00 Thai time (UTC+07:00).
    """
    return local_day_start(value)


def _timestamp_ns(value):
    """
    Convert a valid timestamp to integer nanoseconds.
    Return None for missing timestamps.
    """
    timestamp = _normalize_timestamp(value)

    if pd.isna(timestamp):
        return None

    return timestamp.value


def earlier_leave_end(hr):
    days = pd.DataFrame({
        "employee_id": hr["employee_id"],
        "last_day": hr["last_working_day"].map(local_day_start),
        "end_day": [
            local_day_start(termination) if not pd.isna(local_day_start(termination))
            else local_day_start(last_day)
            for termination, last_day in zip(
                hr["termination_effective_at"], hr["last_working_day"]
            )
        ],
    }, index=hr.index)
    starts = {}
    for _, group in days.groupby("employee_id", sort=False):
        if len(group) < 2:
            continue
        for index, row in group.iterrows():
            if pd.isna(row["last_day"]):
                continue
            earlier = group[(group.index != index) & (group["last_day"] < row["last_day"])]
            ends = earlier["end_day"].dropna()
            if not ends.empty:
                starts[index] = (ends.max() + pd.Timedelta(days=1)).tz_convert("UTC")
    return starts


ACCOUNT_TYPES = ("Normal", "Privileged")
ACCESS_TYPES = ("Logical", "Physical")


def assess_deprovisioning(hr, inventory, events, policy=None):
    """Assess every account; see _assess_details for the rules.

    An account whose account_type or access_type is blank or not a valid
    value has no known deadline, so it is always Review (never guessed).
    """
    details = _assess_details(hr, inventory, events, policy)

    if {"account_type", "access_type"}.issubset(details.columns):
        invalid = (
            ~details["account_type"].isin(ACCOUNT_TYPES)
            | ~details["access_type"].isin(ACCESS_TYPES)
        )
        for position in details.index[invalid]:
            details.at[position, "status"] = "Reviewed_Required"
            details.at[position, "audit_flag"] = None
            details.at[position, "fail_reason"] = None
            details.at[position, "late_disable_approved"] = None
            details.at[position, "password_reset"] = None
            details.at[position, "deadline_at"] = None
            details.at[position, "deadline_hours"] = None
            details.at[position, "evidence"] = (
                "account_type/access_type is blank or not valid, so the "
                f"deadline is not known; {details.at[position, 'evidence']}"
            )

    return details, _summarize(details)


def _assess_details(hr, inventory, events, policy=None):

    details = []


    inventory_by_system = group_rows(inventory, ["employee_id", "system"])
    inventory_by_employee = group_rows(inventory, ["employee_id"])
    successful_disables = events[
        (events["action"] == "Disable")
        & (events["event_status"] == "Success")
    ]
    successful_disables = successful_disables.assign(
        event_timestamp=parse_each_utc(successful_disables["event_timestamp"])
    )
    disables_by_account = group_rows(
        successful_disables, ["employee_id", "system", "account_id"]
    )

    # Password resets: when an account cannot be disabled in time, a reset
    # by the deadline keeps the terminated employee out until it is disabled.
    successful_resets = events[
        (events["action"] == "Password Reset")
        & (events["event_status"] == "Success")
    ]
    successful_resets = successful_resets.assign(
        event_timestamp=parse_each_utc(successful_resets["event_timestamp"])
    )
    resets_by_account = group_rows(
        successful_resets, ["employee_id", "system", "account_id"]
    )

    successful_enables = events[
        (events["action"] == "Enable")
        & (events["event_status"] == "Success")
    ]
    successful_enables = successful_enables.assign(
        event_timestamp=parse_each_utc(successful_enables["event_timestamp"])
    )
    enables_by_account = group_rows(
        successful_enables, ["employee_id", "system", "account_id"]
    )

    leave_start = earlier_leave_end(hr)

    for hr_index, employee in hr.iterrows():

        employee_id = employee["employee_id"]
        employee_name = employee["employee_name"]

        # HR termination date is Date Only (00:00:00 Thai time).
        terminated_date = _normalize_termination_date(
            employee["termination_effective_at"]
        )

        # Compare calendar dates (Thai time) for Disabled Before Termination.
        termination_day = (
            terminated_date.date()
            if not pd.isna(terminated_date)
            else None
        )
        
             
        termination_day_next = (
            termination_day.isoformat()
            if termination_day is not None
            else None
        )

        # Last working day (Thai time). If it is missing, use the
        # termination date, which keeps the original behaviour.
        last_working_date = local_day_start(
            employee.get("last_working_day")
        )

        # Missing or not a date: the termination date is the latest possible
        # last working day, so a Fail stays Fail but a Pass becomes Review.
        last_working_day_missing = pd.isna(last_working_date)
        if last_working_day_missing:
            last_working_date = terminated_date

        last_working_day = (
            last_working_date.date()
            if not pd.isna(last_working_date)
            else None
        )  
        
        last_working_day_text = (
            last_working_day.isoformat()
            if last_working_day is not None
            else None
        )

        # Approval to disable after the deadline (None when there is none).
        approval = late_disable_approval(employee)

        # Every account the employee has in the inventory, plus the
        # required systems (a missing required account is reported).
        employee_inventory = rows_for(
            inventory_by_employee, inventory, employee_id
        )
        systems = list(dict.fromkeys(employee_inventory["system"].dropna()))
        systems += [s for s in REQUIRED_SYSTEMS if s not in systems]

        units = []
        for system in systems:
            accounts = rows_for(inventory_by_system, inventory, employee_id, system)
            account_ids = [str(value).strip() for value in accounts["account_id"]] \
                if "account_id" in accounts else []
            separate = (
                len(accounts) > 1
                and all(account_ids)
                and len(set(account_ids)) == len(account_ids)
            )
            if separate:
                units += [(system, accounts.iloc[[position]]) for position in range(len(accounts))]
            else:
                units.append((system, accounts))

        for system, matching_accounts in units:

            matching_accounts = matching_accounts.copy()

        
            if matching_accounts.empty:
                account_type, access_type = "Normal", "Logical"
            else:
                account_type = matching_accounts["account_type"].iloc[0] \
                    if "account_type" in matching_accounts else "Normal"
                access_type = matching_accounts["access_type"].iloc[0] \
                    if "access_type" in matching_accounts else "Logical"

            deadline = deadline_for(
                last_working_date, account_type, access_type, policy
            )

            # Hours from 00:00 of the last working day to the deadline,
            # for the Timing column ("14.5 h / 20 h").
            deadline_hours = (
                round((deadline - last_working_date).total_seconds() / 3600, 1)
                if not pd.isna(deadline) else None
            )

            status = "Reviewed_Required"
            evidence = "Insufficient evidence"
            audit_flag = None

            account_id = None
            account_status = None
            snapshot_at = None

            disabled_at = None
            reenabled_at = None
            disabled_event_id = None
            ticket_id = None

            first_disabled_at = None

            assessment_at = None
            assessment_elapsed_hours = None
            fail_reason = None
            was_late = False
            disabled_by = None

       

            if pd.isna(terminated_date):

                evidence = (
                    "Invalid or missing termination effective date"
                )

        

            elif matching_accounts.empty:

                evidence = "Inventory record missing"

            elif len(matching_accounts) > 1:

                account_references = ", ".join(
                    matching_accounts["account_id"]
                    .dropna()
                    .astype(str)
                    .tolist()
                )

                evidence = (
                    "Multiple inventory records found for "
                    f"employee {employee_id} in {system}; "
                    f"accounts: {account_references}"
                )

                details.append({
                    "employee_id": employee_id,
                    "employee_name": employee_name,
                    "system": system,
                    "account_type": account_type,
                    "access_type": access_type,
                    "deadline_hours": deadline_hours,
                    "account_id": account_references,
                    "status": status,
                    "audit_flag": audit_flag,
                    "termination_effective_at": termination_day_next,
                    "last_working_day": last_working_day_text,
                    "deadline_at": deadline,
                    "inventory_status": None,
                    "snapshot_at": None,
                    "disabled_at": None,
                    "assessment_at": None,
                    "assessment_elapsed_hours": None,
                    "evidence": evidence,
                    "iam_event_id": None,
                    "ticket_id": None,
                    "was_late": False,
                    "fail_reason": None,
                })

                continue

            else:

                account = matching_accounts.iloc[0]

                account_id = account["account_id"]
                account_status = account["account_status"]

                # Snapshot keeps its actual date and time.
                snapshot_at = _normalize_timestamp(
                    account["snapshot_at"]
                )

                # ---------------------------------
                # Find successful Disable events
                # ---------------------------------

                system_events = rows_for(
                    disables_by_account, successful_disables,
                    employee_id, system, account_id,
                ).copy()

                system_events["event_timestamp"] = pd.to_datetime(
                    system_events["event_timestamp"],
                    errors="coerce",
                    utc=True
                )

                system_events = system_events.dropna(
                    subset=["event_timestamp"]
                )

                window_start = leave_start.get(hr_index)
                if window_start is not None:
                    system_events = system_events[
                        system_events["event_timestamp"] >= window_start
                    ]

                system_events["event_timestamp"] = (
                    system_events["event_timestamp"]
                    .dt.as_unit("ns")
                )


                event_days = (
                    system_events["event_timestamp"]
                    .dt.tz_convert(LOCAL_TIMEZONE)
                    .dt.date
                )

                before_last_working_day_events = system_events[
                    event_days < last_working_day
                ]

                early_events = system_events[
                    (event_days >= last_working_day)
                    & (event_days < termination_day)
                ]

                if not before_last_working_day_events.empty:
                    audit_flag = "Disabled Before Last Working Day"
                elif not early_events.empty:
                    audit_flag = "Disabled Before Termination"


                if not system_events.empty:
                    first_disabled_at = _normalize_timestamp(
                        system_events["event_timestamp"].min()
                    )

                qualifying_start_ns = _timestamp_ns(last_working_date)

                event_timestamps_ns = (
                    system_events["event_timestamp"].astype("int64")
                )

                system_events = system_events[
                    event_timestamps_ns >= qualifying_start_ns
                ].copy()

                system_events = system_events.sort_values(
                    "event_timestamp"
                )
                
                if not system_events.empty:

                    selected_event = system_events.iloc[0]

                    disabled_at = _normalize_timestamp(
                        selected_event["event_timestamp"]
                    )

                    disabled_event_id = selected_event["event_id"]
                    ticket_id = selected_event["ticket_id"]
                    if "performed_by_id" in selected_event:
                        disabled_by = " ".join(
                            str(part) for part in (
                                selected_event.get("performed_by_id"),
                                selected_event.get("performed_by_name"),
                            ) if not _blank(part)
                        ) or None

                if disabled_at is not None:
                    enables = rows_for(
                        enables_by_account, successful_enables,
                        employee_id, system, account_id,
                    )
                    enables = enables[
                        enables["event_timestamp"].notna()
                        & (enables["event_timestamp"] > disabled_at)
                    ]
                    if not enables.empty:
                        reenabled_at = _normalize_timestamp(
                            enables["event_timestamp"].min()
                        )

                if reenabled_at is not None:

                    assessment_at = disabled_at
                    rejoin_text = (
                        f"; the account was enabled again at {thai_text(reenabled_at)} "
                        "(rejoined), so the inventory snapshot is not used for this leave"
                    )
                    if _timestamp_ns(disabled_at) > _timestamp_ns(deadline):
                        status = "Fail"
                        evidence = (
                            "Successful IAM disable event occurred after the deadline"
                            + rejoin_text
                        )
                    else:
                        status = "Pass"
                        evidence = (
                            "Successful IAM disable event occurred by the deadline"
                            + rejoin_text
                        )

                elif pd.isna(snapshot_at):

                    evidence = (
                        "Invalid or missing inventory snapshot timestamp"
                    )

 

                elif account_status == "Active":

                    assessment_at = snapshot_at

                    if (
                        _timestamp_ns(snapshot_at)
                        > _timestamp_ns(deadline)
                    ):

                        status = "Fail"

                        evidence = (
                            "Account still Active at the inventory snapshot "
                            "after the deadline"
                            + (
                                " although IAM shows a successful disable"
                                if disabled_at is not None
                                and _timestamp_ns(disabled_at)
                                <= _timestamp_ns(snapshot_at)
                                else ""
                            )
                        )

                    elif (
                        disabled_at is not None
                        and _timestamp_ns(disabled_at)
                        <= _timestamp_ns(snapshot_at)
                    ):

                        status = "Reviewed_Required"

                        evidence = (
                            "Inventory shows Active despite a successful "
                            "IAM disable event at or before the snapshot; "
                            "evidence is inconsistent"
                        )

                    else:

                        status = "Reviewed_Required"

                        evidence = (
                            "Account Active at inventory snapshot; "
                            "the deadline had not passed"
                        )

                # ---------------------------------
                # Disabled account assessment
                # ---------------------------------

                elif account_status == "Disabled":

                    if disabled_at is None:

                        status = "Reviewed_Required"

                        evidence = (
                            "Disabled in inventory but no successful "
                            "matching IAM disable event on or after "
                            "the last working day was found"
                        )

                    elif (
                        _timestamp_ns(disabled_at)
                        > _timestamp_ns(deadline)
                    ):

                        status = "Fail"
                        assessment_at = disabled_at

                        evidence = (
                            "Successful IAM disable event occurred "
                            "after the deadline"
                        )

                    elif (
                        _timestamp_ns(disabled_at)
                        > _timestamp_ns(snapshot_at)
                    ):

                        status = "Reviewed_Required"

                        evidence = (
                            "IAM disable event occurred after inventory "
                            "snapshot; snapshot and event timing "
                            "are inconsistent"
                        )

                    else:

                        status = "Pass"
                        assessment_at = disabled_at

                        evidence = (
                            "Successful IAM disable event occurred "
                            "by the deadline and "
                            "at or before inventory snapshot"
                        )

                else:

                    status = "Reviewed_Required"

                    evidence = (
                        f"Unrecognized account status: {account_status}"
                    )


            if not pd.isna(deadline) and reenabled_at is not None:
                was_late = _timestamp_ns(disabled_at) > _timestamp_ns(deadline)
            elif not pd.isna(deadline):
                was_late = (
                    (
                        account_status == "Disabled"
                        and disabled_at is not None
                        and _timestamp_ns(disabled_at) > _timestamp_ns(deadline)
                    )
                    or (
                        account_status == "Active"
                        and not pd.isna(snapshot_at)
                        and _timestamp_ns(snapshot_at) > _timestamp_ns(deadline)
                    )
                )

            deadline_text = thai_text(deadline)[-5:]

            late_disable_approved = None
            password_reset = None
            reset_events = None
            if access_type == "Logical" and not pd.isna(deadline):
                reset_events = rows_for(
                    resets_by_account, successful_resets,
                    employee_id, system, account_id,
                )
                reset_events = reset_events[
                    reset_events["event_timestamp"].notna()
                    & (reset_events["event_timestamp"] <= deadline)
                ]
                window_start = leave_start.get(hr_index)
                if window_start is not None:
                    reset_events = reset_events[
                        reset_events["event_timestamp"] >= window_start
                    ]
                password_reset = "Yes" if not reset_events.empty else "No"
                late_disable_approved = (
                    "Yes" if approval is not None
                    and not approval_problems(approval, employee_id, deadline)
                    else "No"
                )

            if was_late and access_type == "Logical" and approval is not None:

                problems = approval_problems(approval, employee_id, deadline)
                until = _normalize_timestamp(approval["exception_until"])
                reset_done = not reset_events.empty

                if problems:
                    fail_reason = "disabled late; late disable approval not valid"

                elif (
                    account_status == "Disabled"
                    and _timestamp_ns(disabled_at) <= _timestamp_ns(until)
                ) or (
                    account_status == "Active"
                    and _timestamp_ns(snapshot_at) <= _timestamp_ns(until)
                ):
              
                    status = "Reviewed_Required"
                    approval_text = (
                        f"with a late disable approval "
                        f"by {approval['exception_approved_by_name']} "
                        f"({approval['exception_approved_position']}); "
                    )
                    reset_text = (
                        f"password reset at {thai_text(reset_events['event_timestamp'].min())}; "
                        if reset_done else
                        f"password NOT reset by {deadline_text}; "
                    )
                    evidence = (
                        ("Still Active at the snapshot, within the approved date, "
                         if account_status == "Active" else
                         "Disabled after the deadline ")
                        + approval_text + reset_text
                        + f"approved until {thai_text(until)}"
                    )
                    if reset_done:
                        audit_flag = "Late Disable Approved"
                        deadline = until
                    else:
                        status = "Fail"
                        fail_reason = (
                            "disabled late with a valid approval; "
                            f"password not reset by {deadline_text}"
                        )

                else:
                    fail_reason = f"not disabled by the approved date ({thai_text(until)})"
                    if not reset_done:
                        fail_reason += f"; password not reset by {deadline_text}"

            if status == "Fail" and fail_reason is None:
                if account_status == "Active":
                    fail_reason = f"still Active after the deadline ({deadline_text})"
                elif was_late:
                    fail_reason = "disabled late" + (f" ({disabled_by})" if disabled_by else "")
                else:
                    fail_reason = evidence


            inventory_disabled_early = (
                reenabled_at is None
                and account_status == "Disabled"
                and not pd.isna(snapshot_at)
                and last_working_day is not None
                and pd.Timestamp(snapshot_at).tz_convert(LOCAL_TIMEZONE).date()
                < last_working_day
            )
            if inventory_disabled_early:
                audit_flag = "Disabled Before Last Working Day"
                status = "Reviewed_Required"
                fail_reason = None
                evidence = (
                    f"Inventory shows Disabled at the snapshot {thai_text(snapshot_at)}; "
                    + evidence
                )

            if not pd.isna(deadline) and not pd.isna(last_working_date):
                deadline_hours = round(
                    (deadline - last_working_date).total_seconds() / 3600, 1
                )

 
            if audit_flag == "Disabled Before Last Working Day":

                if status == "Pass":
                    status = "Reviewed_Required"

                evidence = (
                    f"{evidence}; the account was disabled before the "
                    "last working day, reason must be confirmed"
                )

            if (
                audit_flag == "Disabled Before Termination"
                and status != "Pass"
            ):
                audit_flag = None
            

            if (
                status == "Fail"
                and account_status == "Disabled"
                and audit_flag is None
                and last_working_day is not None
                and termination_day is not None
                and last_working_day < termination_day
            ):
                audit_flag = "Disabled After Last Working Day"



            if (
                assessment_at is not None
                and not pd.isna(last_working_date)
            ):

              
                assessment_elapsed_hours = round(
                    (
                        assessment_at - last_working_date
                    ).total_seconds() / 3600,
                    2
                )

            if audit_flag == "Disabled Before Last Working Day":
                disabled_at_display = first_disabled_at
            else:
                disabled_at_display = disabled_at

       
            if last_working_day_missing:
                status = "Reviewed_Required"
                audit_flag = None
                fail_reason = None
                late_disable_approved = None
                password_reset = None
                deadline = pd.NaT
                deadline_hours = None
                evidence = (
                    "last_working_day is blank or not a date, so the deadline "
                    f"is not known; {evidence}"
                )

     

            details.append({

                "employee_id": employee_id,
                "employee_name": employee_name,
                "system": system,
                "account_type": account_type,
                "access_type": access_type,
                "deadline_hours": deadline_hours,
                "account_id": account_id,
                "status": status,
                "audit_flag": audit_flag,
                "termination_effective_at": termination_day_next,
                "last_working_day": last_working_day_text,
                "deadline_at": deadline,
                "inventory_status": account_status,
                "snapshot_at": snapshot_at,
                "disabled_at": disabled_at_display,
                "assessment_at": assessment_at,
                "assessment_elapsed_hours": assessment_elapsed_hours,
                "evidence": evidence,
                "iam_event_id": disabled_event_id,
                "ticket_id": ticket_id,
                "was_late": was_late,
                "fail_reason": fail_reason,
                "late_disable_approved": late_disable_approved,
                "password_reset": password_reset,

            })


    detail_report = pd.DataFrame(
        details,
        columns=[
            "employee_id",
            "employee_name",
            "system",
            "account_type",
            "access_type",
            "deadline_hours",
            "account_id",
            "status",
            "audit_flag",
            "termination_effective_at",
            "last_working_day",
            "deadline_at",
            "inventory_status",
            "snapshot_at",
            "disabled_at",
            "assessment_at",
            "assessment_elapsed_hours",
            "evidence",
            "iam_event_id",
            "ticket_id",
            "was_late",
            "fail_reason",
            "late_disable_approved",
            "password_reset",
        ]
    )

    return detail_report


def _summarize(detail_report):



    summary = []

    for employee_id, group in detail_report.groupby("employee_id"):

        statuses = set(group["status"])

        if "Fail" in statuses:
            overall_status = "Fail"

        elif "Reviewed_Required" in statuses:
            overall_status = "Reviewed_Required"

        else:
            overall_status = "Pass"

        summary.append({

            "employee_id": employee_id,
            "employee_name": group["employee_name"].iloc[0],
            "status": overall_status,
            "pass_count": (
                group["status"] == "Pass"
            ).sum(),
            "fail_count": (
                group["status"] == "Fail"
            ).sum(),
            "review_count": (
                group["status"] == "Reviewed_Required"
            ).sum()

        })

    summary_report = pd.DataFrame(
        summary,
        columns=[
            "employee_id",
            "employee_name",
            "status",
            "pass_count",
            "fail_count",
            "review_count"
        ]
    )

    return summary_report