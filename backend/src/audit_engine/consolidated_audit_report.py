import os
from pathlib import Path

import pandas as pd

from src.audit_engine.data_quality import review_data
from src.audit_engine.assessment_access_disabled import assess_deprovisioning
from src.audit_engine.evidence_consistency_checker import (
    reconcile_evidence,
    related_iam_events,
)
from src.audit_engine.final_summary import build_final_summary
from src.audit_engine.finding_explainer import generate_finding_explanations
from src.audit_engine.thai_time import LOCAL_TIMEZONE


def _thai_time_text(value):
    """Readable Thai time for the screen, e.g. 2025-05-07 10:10:00."""
    if pd.isna(value):
        return None

    return (
        pd.Timestamp(value)
        .tz_convert(LOCAL_TIMEZONE)
        .strftime("%Y-%m-%d %H:%M:%S")
    )


def generate_audit_report(
    hr,
    tickets,
    inventory,
    events,
    ticket_interpretation,
    output_dir=None,
    policy=None,
):
    """Generate the remaining employee leaver access audit reports."""

    # 0. Row problems (blank IDs, invalid values, duplicate IDs) never stop
    # the audit: every row is kept where it can be audited, and each
    # problem becomes a finding (see data_quality.py).
    frames, data_issues, ticket_positions = review_data(hr, tickets, events, inventory)
    hr = frames["staff_termination_register"]
    tickets = frames["it_action_tickets"]
    events = frames["iam_events"]
    inventory = frames["account_inventory"]
    if ticket_interpretation is not None and len(ticket_interpretation) and \
            "ticket_id" in ticket_interpretation:
        ticket_interpretation = ticket_interpretation.iloc[ticket_positions].copy()
        ticket_interpretation["ticket_id"] = list(tickets["ticket_id"])
        ticket_interpretation["employee_id"] = list(tickets["employee_id"])

    # 1. Assess account deprovisioning using HR, IAM events and inventory.
    # Deadlines come from the engagement's company policy.
    disabled_access_details, disabled_access_summary = assess_deprovisioning(
        hr,
        inventory,
        events,
        policy=policy,
    )

    # 2. Reconcile HR, IT ticket, IAM event and inventory evidence.
    evidence_consistency = reconcile_evidence(
        hr,
        tickets,
        inventory,
        events,
        ticket_interpretation,
        policy=policy,
        deprovisioning=disabled_access_details,
        data_issues=data_issues,
    )

    # IAM events shown under "Ticket Evidence Missing" findings.
    related_events = related_iam_events(
        evidence_consistency,
        tickets,
        events,
    )

    # CSV files on the server are optional. The web page already has its own
    # download buttons (Reports page). Set SAVE_CSV_REPORTS=true in .env to
    # write them again.
    save_csv = os.getenv("SAVE_CSV_REPORTS", "false").lower() == "true"

    output_dir = Path(output_dir) if output_dir else Path.cwd()
    if save_csv:
        output_dir.mkdir(parents=True, exist_ok=True)

    # 3. Explain findings using the existing finding explanation rules.
    finding_explanation_report = generate_finding_explanations(
        evidence_consistency,
        output_path=(
            output_dir / "finding_explanation_report.csv"
            if save_csv
            else False
        ),
    )

    # 4. Prepare the deprovisioning detail report.
    disabled_access_report = disabled_access_details.copy()

    disabled_access_report["control_id"] = "User-Access-Deprovisioning"
    disabled_access_report["assessment_basis"] = (
        disabled_access_report["evidence"]
    )

    # Preserve the audit flag (Disabled Before Termination, Disabled After
    # Last Working Day, ...) as a separate column. It never changes the status.
    if "audit_flag" not in disabled_access_report.columns:
        disabled_access_report["audit_flag"] = None

    event_references = (
        disabled_access_report["iam_event_id"]
        .fillna("Not available")
        .astype(str)
    )

    ticket_references = (
        disabled_access_report["ticket_id"]
        .fillna("Not available")
        .astype(str)
    )

    disabled_access_report["evidence_reference"] = (
        "IAM Event: " + event_references
        + " | Ticket: " + ticket_references
    )

    report_columns = [
        "employee_id",
        "employee_name",
        "control_id",
        "system",
        "account_type",
        "access_type",
        "status",
        "audit_flag",
        "late_disable_approved",
        "password_reset",
        "termination_effective_at",
        "last_working_day",
        "deadline_at",
        "inventory_status",
        "snapshot_at",
        "assessment_elapsed_hours",
        "deadline_hours",
        "disabled_at",
        "assessment_basis",
        "evidence_reference",
    ]

    consolidated_report = disabled_access_report[
        report_columns
    ].copy()

    # Show Disabled At in Thai time, easy to read (display only).
    consolidated_report["disabled_at"] = (
        consolidated_report["disabled_at"].apply(_thai_time_text)
    )

    # Deadline in the same readable Thai time (end of the last working day).
    consolidated_report["deadline_at"] = (
        consolidated_report["deadline_at"].apply(_thai_time_text)
    )

    # Inventory snapshot time, readable Thai time (evidence table).
    consolidated_report["snapshot_at"] = (
        consolidated_report["snapshot_at"].apply(_thai_time_text)
    )

    # 5. Generate final employee-level status from existing rules.
    final_summary = build_final_summary(
        disabled_access_summary,
        hr,
        evidence_consistency,
        disabled_access_details,
    )

    # 6. Export reports (only when SAVE_CSV_REPORTS=true).
    if save_csv:
        consolidated_report.to_csv(
            output_dir / "consolidated_audit_report.csv",
            index=False,
            encoding="utf-8-sig",
        )

        evidence_consistency.to_csv(
            output_dir / "evidence_consistency_report.csv",
            index=False,
            encoding="utf-8-sig",
        )

        disabled_access_summary.to_csv(
            output_dir / "deprovisioning_employee_summary.csv",
            index=False,
            encoding="utf-8-sig",
        )

        final_summary.to_csv(
            output_dir / "final_employee_summary.csv",
            index=False,
            encoding="utf-8-sig",
        )

    return {
        "consolidated_report": consolidated_report,
        "evidence_consistency": evidence_consistency,
        "finding_explanation_report": finding_explanation_report,
        "related_iam_events": related_events,
        "disabled_access_summary": disabled_access_summary,
        "final_summary": final_summary,
    }