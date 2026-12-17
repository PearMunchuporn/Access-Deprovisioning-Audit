import json

import pandas as pd


NOT_IN_INVENTORY = "Granted System Not Found In Inventory"


def build_final_summary(
    deprovisioning_summary,
    employee_records,
    evidence_consistency=None,
    deprovisioning_details=None,
):
    """Build the employee-level result from the remaining access control."""
    final_report = deprovisioning_summary[
        ["employee_id", "status"]
    ].copy().rename(columns={"status": "deprovisioning_status"})

    employee_name_lookup = employee_records[
        ["employee_id", "employee_name"]
    ].drop_duplicates(subset=["employee_id"])

    final_report = final_report.merge(
        employee_name_lookup,
        on="employee_id",
        how="left",
        validate="one_to_one",
    )

    final_report["overall_status"] = final_report["deprovisioning_status"]

   
    if evidence_consistency is not None and not evidence_consistency.empty:
        employees_with_findings = set(
            evidence_consistency["employee_id"].dropna()
        )
        has_findings = final_report["employee_id"].isin(
            employees_with_findings
        )
        final_report.loc[
            has_findings & (final_report["overall_status"] == "Pass"),
            "overall_status",
        ] = "Reviewed_Required"

    
        not_in_inventory = set(
            evidence_consistency.loc[
                evidence_consistency["issue"] == NOT_IN_INVENTORY, "employee_id"
            ].dropna()
        )
        final_report.loc[
            final_report["employee_id"].isin(not_in_inventory), "overall_status"
        ] = "Fail"

    final_report["fail_cause"] = final_report.apply(
        lambda row: fail_cause(
            row["employee_id"], employee_records, evidence_consistency,
            deprovisioning_details,
        ) if row["overall_status"] == "Fail" else "",
        axis=1,
    )

    return final_report[
        [
            "employee_id",
            "employee_name",
            "deprovisioning_status",
            "overall_status",
            "fail_cause",
        ]
    ]


def _by(row, id_column, name_column):
    parts = [row.get(id_column), row.get(name_column)]
    text = " ".join(str(p).strip() for p in parts if p is not None and not pd.isna(p) and str(p).strip())
    return f" ({text})" if text else ""


def fail_cause(employee_id, employee_records, evidence_consistency, details):
    causes = []

    issues = set()
    if evidence_consistency is not None and not evidence_consistency.empty:
        issues = set(
            evidence_consistency.loc[
                evidence_consistency["employee_id"] == employee_id, "issue"
            ]
        )

    record = employee_records[employee_records["employee_id"] == employee_id]
    record = record.iloc[0] if not record.empty else {}

    if "HR Notification Late" in issues:
        causes.append("HR record late" + _by(record, "hr_submitted_by_id", "hr_submitted_by_name"))
    if "Ticket Opened Late" in issues:
        causes.append("Ticket opened late")
    if NOT_IN_INVENTORY in issues:
        missing = evidence_consistency.loc[
            (evidence_consistency["employee_id"] == employee_id)
            & (evidence_consistency["issue"] == NOT_IN_INVENTORY),
            "evidence_view",
        ]
        systems = []
        for view in missing:
            try:
                systems += [row["label"] for row in json.loads(view)["rows"]]
            except (TypeError, ValueError, KeyError):
                pass
        causes.append(f"{', '.join(systems) or 'A system'} not in the Account Inventory")

    if details is not None and "fail_reason" in details:
        failed = details[
            (details["employee_id"] == employee_id)
            & (details["status"] == "Fail")
            & details["fail_reason"].notna()
        ]
        grouped = {}
        for _, row in failed.iterrows():
            grouped.setdefault(row["fail_reason"], []).append(str(row["system"]))
        for reason, systems in grouped.items():
            causes.append(f"{', '.join(systems)} {reason}")

    return "Root cause: " + "; ".join(causes) if causes else ""