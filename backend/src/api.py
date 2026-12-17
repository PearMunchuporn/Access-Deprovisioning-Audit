from pathlib import Path
import json
import os
import sys

import pandas as pd
from fastapi import (
    Depends, FastAPI, File, HTTPException, Query, UploadFile,
)
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starlette.middleware.sessions import SessionMiddleware



PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = Path(__file__).resolve().parents[1]

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))



from src.audit_engine.data_loader import load_uploaded_file, read_file_metadata
from src.audit_engine.consolidated_audit_report import generate_audit_report
from src.audit_engine.ticket_note_interpreter import (
    interpret_tickets,
    ticket_notes_for_display,
)
from src.db import get_connection
from src.session_auth import (
    find_engagement,
    get_auditor_engagements,
    get_current_auditor,
    INACTIVE_ENGAGEMENT_MESSAGE,
    is_inactive_engagement_of,
    log_access,
    require_engagement,
)


app = FastAPI(
    title="AI-Assisted IT Audit API",
    description="API for Access Audit",
    version="1.0.0",
)



app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET"),
    session_cookie="audit_session",
    same_site="lax",
    https_only=False,
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)




app.state.uploaded_data = {}
app.state.upload_metadata = {}
app.state.audit_reports = {}





def dataframe_to_records(df):
    df = df.astype(object).where(pd.notna(df), None)
    return df.to_dict(orient="records")


def _metadata_comparison_value(value):
    return " ".join(str(value).strip().casefold().split())


def validate_upload(uploaded_file, dataset_type):
    if not uploaded_file.filename:
        raise ValueError(f"No file selected for {dataset_type}.")

    if uploaded_file.size == 0:
        raise ValueError(f"The uploaded file for {dataset_type} is empty.")

    try:
        dataframe, metadata = load_uploaded_file(
            uploaded_file.file,
            uploaded_file.filename,
            dataset_type,
            return_metadata=True,
        )

        return dataframe, metadata, {
            "dataset_type": dataset_type,
            "filename": uploaded_file.filename,
            "status": "valid",
            "row_count": len(dataframe),
            "columns": dataframe.columns.tolist(),
            "engagement_id": metadata["engagement_id"],
            "client_name": metadata["client_name"],
        }

    except ValueError:
        raise
    except Exception as error:
        raise ValueError(f"Unable to read {dataset_type}: {str(error)}")


def _not_authorized(message):
    return HTTPException(
        status_code=403,
        detail={"status": "not_authorized", "message": message},
    )


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "application": "AI-Assisted IT Audit API",
    }



@app.get("/api/me")
def get_me(auditor: dict = Depends(get_current_auditor)):
    return auditor


@app.get("/api/engagements")
def get_engagements(auditor: dict = Depends(get_current_auditor)):
    """Active engagements this auditor belongs to (inactive ones are hidden)."""
    with get_connection() as conn:
        engagements = get_auditor_engagements(conn, auditor["AuditorID"])

    return [
        {
            "EngagementID": engagement["EngagementID"],
            "EngagementName": engagement["EngagementName"],
            "Status": "Active",
        }
        for engagement in engagements
    ]


@app.get("/api/history")
def get_history(auditor: dict = Depends(get_current_auditor)):
    """Audit runs made by this auditor (only for active engagements)."""
    with get_connection() as conn:
        rows = conn.execute(
            'SELECT r."AuditRunID", r."EngagementID", e."EngagementName", '
            'r."StartedAt", r."CompletedAt", r."Status", '
            '(SELECT h."Description" FROM "AuditHistory" h '
            ' WHERE h."AuditRunID" = r."AuditRunID" '
            ' ORDER BY h."CreatedAt" DESC, h."HistoryID" DESC LIMIT 1) '
            ' AS "LastEvent" '
            'FROM "AuditRuns" r '
            'JOIN "Engagements" e ON e."EngagementID" = r."EngagementID" '
            'WHERE r."AuditorID" = %s AND e."isActive" '
            'ORDER BY r."StartedAt" DESC, r."AuditRunID" DESC LIMIT 200',
            (auditor["AuditorID"],),
        ).fetchall()

    return jsonable_encoder(rows)



@app.get("/api/audit/result")
def get_saved_result(
    engagement_id: str = Query(...),
    auditor: dict = Depends(get_current_auditor),
):
    """Latest completed audit of the engagement, whoever ran it."""
    with get_connection() as conn:
        engagement = require_engagement(conn, auditor, engagement_id)

        row = conn.execute(
            'SELECT res."ResultJson", r."AuditRunID", r."CompletedAt", '
            'a."AuditorName" '
            'FROM "AuditResults" res '
            'JOIN "AuditRuns" r ON r."AuditRunID" = res."AuditRunID" '
            'JOIN "Auditors" a ON a."AuditorID" = r."AuditorID" '
            'WHERE res."EngagementID" = %s AND r."Status" = \'Completed\' '
            'ORDER BY r."CompletedAt" DESC, r."AuditRunID" DESC LIMIT 1',
            (engagement["EngagementID"],),
        ).fetchone()

        log_access(
            conn,
            auditor["AuditorID"],
            "ViewEngagement",
            f"Viewed engagement {engagement['EngagementID']}",
        )

    if row is None:
        return {"result": None, "run": None}

    return {
        "result": row["ResultJson"],
        "run": jsonable_encoder({
            "AuditRunID": row["AuditRunID"],
            "CompletedAt": row["CompletedAt"],
            "AuditorName": row["AuditorName"],
        }),
    }


POLICY_LABELS = {
    "HrRecordDeadline": "HR record deadline",
    "TicketOpenHours": "Ticket open deadline",
    "PrivilegedDeadline": "Privileged account deadline",
    "NormalDeadline": "Normal account deadline",
}


PHYSICAL_LABELS = {
    "StaffBadgeRequired": "Staff Badge",
    "FingerprintRequired": "Fingerprint",
    "FaceScanRequired": "Face Scan",
}

POLICY_REQUIRED_MESSAGE = (
    "Set the company policy for this engagement before running the audit."
)


class PolicyBody(BaseModel):
    HrRecordDeadline: str      # "18:00", time on the last working day
    TicketOpenHours: int       # hours after the HR record
    PrivilegedDeadline: str    # "20:00", time on the last working day
    NormalDeadline: str        # "23:59", time on the last working day
    StaffBadgeRequired: bool = False
    FingerprintRequired: bool = False
    FaceScanRequired: bool = False


def _minutes(text):
    """"18:30" -> 1110 minutes after 00:00. None when it is not HH:MM."""
    try:
        hours, minutes = str(text).strip().split(":")
        hours, minutes = int(hours), int(minutes)
    except ValueError:
        return None
    if 0 <= hours <= 23 and 0 <= minutes <= 59:
        return hours * 60 + minutes
    return None


def _clock(minutes):
    """1260 -> "21:00"; past midnight -> "01:00 next day"."""
    text = f"{(minutes // 60) % 24:02d}:{minutes % 60:02d}"
    return f"{text} next day" if minutes >= 24 * 60 else text


def validate_policy(policy):
    """Return {field: message} for every rule the policy breaks (empty = valid)."""
    errors = {}

    times = {}
    for field in ("HrRecordDeadline", "PrivilegedDeadline", "NormalDeadline"):
        value = _minutes(policy[field])
        if value is None:
            errors[field] = f"{POLICY_LABELS[field]} must be a time from 00:00 to 23:59."
        times[field] = value

    hours = policy["TicketOpenHours"]
    if not isinstance(hours, int) or not 1 <= hours <= 8:
        errors["TicketOpenHours"] = "Ticket open deadline must be 1 to 8 hours."
        hours = None

    hr, privileged, normal = (
        times["HrRecordDeadline"], times["PrivilegedDeadline"], times["NormalDeadline"]
    )

    if hr is not None and hours is not None and privileged is not None:
        ticket_by = hr + hours * 60
        if ticket_by > privileged:
            errors["PrivilegedDeadline"] = (
                f"HR record deadline ({_clock(hr)}) + ticket open deadline "
                f"({hours} h) = {_clock(ticket_by)}, which is later than the "
                f"privileged account deadline ({_clock(privileged)})."
            )

    if privileged is not None and normal is not None and privileged > normal:
        errors["NormalDeadline"] = (
            f"Privileged account deadline ({_clock(privileged)}) must not be "
            f"later than the normal account deadline ({_clock(normal)})."
        )

    return errors


def _policy_from_row(row):
    """Database row -> JSON-friendly policy ("HH:MM" times)."""
    if row is None:
        return None
    return {
        "HrRecordDeadline": row["HrRecordDeadline"].strftime("%H:%M"),
        "TicketOpenHours": row["TicketOpenHours"],
        "PrivilegedDeadline": row["PrivilegedDeadline"].strftime("%H:%M"),
        "NormalDeadline": row["NormalDeadline"].strftime("%H:%M"),
        "StaffBadgeRequired": row["StaffBadgeRequired"],
        "FingerprintRequired": row["FingerprintRequired"],
        "FaceScanRequired": row["FaceScanRequired"],
        "UpdatedBy": row["UpdatedBy"],
        "UpdatedByName": row["UpdatedByName"],
        "UpdatedAt": row["UpdatedAt"],
    }


def load_policy(conn, engagement_id):
    row = conn.execute(
        'SELECT p."HrRecordDeadline", p."TicketOpenHours", '
        'p."PrivilegedDeadline", p."NormalDeadline", '
        'p."StaffBadgeRequired", p."FingerprintRequired", p."FaceScanRequired", '
        'p."UpdatedBy", a."AuditorName" AS "UpdatedByName", p."UpdatedAt" '
        'FROM "EngagementPolicies" p '
        'JOIN "Auditors" a ON a."AuditorID" = p."UpdatedBy" '
        'WHERE p."EngagementID" = %s',
        (engagement_id,),
    ).fetchone()
    return _policy_from_row(row)


def load_manager(conn, engagement_id):
    return conn.execute(
        'SELECT a."AuditorID", a."AuditorName" '
        'FROM "Engagements" e '
        'JOIN "Auditors" a ON a."AuditorID" = e."ManagerID" '
        'WHERE e."EngagementID" = %s',
        (engagement_id,),
    ).fetchone()


def _policy_change_text(old, new):
    """What changed, for the access log."""
    labels = {**POLICY_LABELS, **PHYSICAL_LABELS}

    def show(field, value):
        if field in PHYSICAL_LABELS:
            return "required" if value else "not required"
        return f"{value} h" if field == "TicketOpenHours" else str(value)

    if old is None:
        return "policy set (" + ", ".join(
            f"{labels[field]} {show(field, new[field])}" for field in labels
        ) + ")"

    changes = [
        f"{labels[field]} {show(field, old.get(field))} -> {show(field, new[field])}"
        for field in labels
        if str(old.get(field)) != str(new[field])
    ]
    return "; ".join(changes) if changes else "saved without changes"


def physical_policy_mismatches(policy, inventory):
    """Messages when the ticked physical access and the inventory disagree.

    Special rooms (Server Room, ...) are not part of this check.
    """
    found = set()
    if {"system", "access_type"}.issubset(inventory.columns):
        found = set(
            inventory.loc[inventory["access_type"] == "Physical", "system"].dropna()
        )

    messages = []
    for field, method in PHYSICAL_LABELS.items():
        required = bool(policy.get(field))
        if method in found and not required:
            messages.append(
                f"Inventory has {method} records, but the company policy does not "
                f"require {method}. Update the policy before running the audit."
            )
        elif required and method not in found:
            messages.append(
                f"The company policy requires {method}, but the inventory has no "
                f"{method} records. Update the policy before running the audit."
            )
    return messages


@app.get("/api/policy")
def get_policy(
    engagement_id: str = Query(...),
    auditor: dict = Depends(get_current_auditor),
):
    """Policy of the engagement; any assigned auditor may view it."""
    with get_connection() as conn:
        engagement = require_engagement(conn, auditor, engagement_id)
        manager = load_manager(conn, engagement["EngagementID"])
        policy = load_policy(conn, engagement["EngagementID"])

    return jsonable_encoder({
        "engagement_id": engagement["EngagementID"],
        "manager": manager,
        "can_edit": manager is not None and manager["AuditorID"] == auditor["AuditorID"],
        "policy": policy,
    })


@app.put("/api/policy")
def save_policy(
    body: PolicyBody,
    engagement_id: str = Query(...),
    auditor: dict = Depends(get_current_auditor),
):
    """Only the engagement manager may save; nothing is saved if a rule fails."""
    new = {
        "HrRecordDeadline": body.HrRecordDeadline.strip(),
        "TicketOpenHours": body.TicketOpenHours,
        "PrivilegedDeadline": body.PrivilegedDeadline.strip(),
        "NormalDeadline": body.NormalDeadline.strip(),
        "StaffBadgeRequired": body.StaffBadgeRequired,
        "FingerprintRequired": body.FingerprintRequired,
        "FaceScanRequired": body.FaceScanRequired,
    }

    with get_connection() as conn:
        engagement = require_engagement(conn, auditor, engagement_id)
        engagement_id = engagement["EngagementID"]
        manager = load_manager(conn, engagement_id)

        if manager is None or manager["AuditorID"] != auditor["AuditorID"]:
            log_access(
                conn,
                auditor["AuditorID"],
                "AccessDenied",
                f"Tried to change the policy of {engagement_id} (not the manager)",
            )
            conn.commit()
            raise _not_authorized(
                "Only the engagement manager can change the company policy."
            )

        errors = validate_policy(new)
        if errors:
            raise HTTPException(
                status_code=400,
                detail={
                    "status": "invalid_policy",
                    "message": "Not saved. Fix the deadline above.",
                    "errors": errors,
                },
            )

        old = load_policy(conn, engagement_id)

        conn.execute(
            'INSERT INTO "EngagementPolicies" '
            '("EngagementID", "HrRecordDeadline", "TicketOpenHours", '
            '"PrivilegedDeadline", "NormalDeadline", "StaffBadgeRequired", '
            '"FingerprintRequired", "FaceScanRequired", "UpdatedBy", "UpdatedAt") '
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP) "
            'ON CONFLICT ("EngagementID") DO UPDATE SET '
            '"HrRecordDeadline" = EXCLUDED."HrRecordDeadline", '
            '"TicketOpenHours" = EXCLUDED."TicketOpenHours", '
            '"PrivilegedDeadline" = EXCLUDED."PrivilegedDeadline", '
            '"NormalDeadline" = EXCLUDED."NormalDeadline", '
            '"StaffBadgeRequired" = EXCLUDED."StaffBadgeRequired", '
            '"FingerprintRequired" = EXCLUDED."FingerprintRequired", '
            '"FaceScanRequired" = EXCLUDED."FaceScanRequired", '
            '"UpdatedBy" = EXCLUDED."UpdatedBy", '
            '"UpdatedAt" = EXCLUDED."UpdatedAt"',
            (
                engagement_id,
                new["HrRecordDeadline"],
                new["TicketOpenHours"],
                new["PrivilegedDeadline"],
                new["NormalDeadline"],
                new["StaffBadgeRequired"],
                new["FingerprintRequired"],
                new["FaceScanRequired"],
                auditor["AuditorID"],
            ),
        )

        log_access(
            conn,
            auditor["AuditorID"],
            "PolicyChanged",
            f"{engagement_id}: {_policy_change_text(old, new)}",
        )

        saved = load_policy(conn, engagement_id)

    return jsonable_encoder({
        "engagement_id": engagement_id,
        "manager": manager,
        "can_edit": True,
        "policy": saved,
    })


@app.post("/api/upload")
async def upload_audit_files(
    staff_termination_register: UploadFile = File(...),
    it_action_tickets: UploadFile = File(...),
    iam_events: UploadFile = File(...),
    account_inventory: UploadFile = File(...),
    auditor: dict = Depends(get_current_auditor),
):
    auditor_id = auditor["AuditorID"]

   
    app.state.uploaded_data.pop(auditor_id, None)
    app.state.upload_metadata.pop(auditor_id, None)
    app.state.audit_reports.pop(auditor_id, None)

    uploads = [
        (staff_termination_register, "staff_termination_register"),
        (it_action_tickets, "it_action_tickets"),
        (iam_events, "iam_events"),
        (account_inventory, "account_inventory"),
    ]

    
    with get_connection() as conn:
        engagements = get_auditor_engagements(conn, auditor_id)

   
        file_engagement_ids = set()
        for uploaded_file, dataset_type in uploads:
            try:
                header = read_file_metadata(
                    uploaded_file.file, uploaded_file.filename or ""
                )
            except Exception:
              
                continue
            file_engagement_ids.add(
                _metadata_comparison_value(header["engagement_id"])
            )

        if len(file_engagement_ids) > 1:
            raise HTTPException(
                status_code=400,
                detail={
                    "status": "engagement_mismatch",
                    "message": (
                        "The files are not from the same engagement. "
                        "Please upload again."
                    ),
                },
            )

        for uploaded_file, dataset_type in uploads:
            try:
                file_metadata = read_file_metadata(
                    uploaded_file.file, uploaded_file.filename or ""
                )
            except Exception:
             
                continue

            if find_engagement(engagements, file_metadata["engagement_id"]) is None:
                log_access(
                    conn, auditor_id, "AccessDenied",
                    f"Tried to audit a file of engagement "
                    f"{file_metadata['engagement_id']} ({uploaded_file.filename})",
                )
                conn.commit()
                if is_inactive_engagement_of(
                    conn, auditor_id, file_metadata["engagement_id"]
                ):
                    raise _not_authorized(INACTIVE_ENGAGEMENT_MESSAGE)
                raise _not_authorized(
                    "You are not authorized to audit those files because engagement not belong to you."
                )

    uploaded_data = {}
    results = []
    batch_metadata = None

    for uploaded_file, dataset_type in uploads:
        try:
            dataframe, metadata, result = validate_upload(
                uploaded_file,
                dataset_type,
            )

            if batch_metadata is None:
                batch_metadata = metadata
            else:
                same_engagement = (
                    _metadata_comparison_value(metadata["engagement_id"])
                    == _metadata_comparison_value(batch_metadata["engagement_id"])
                )
                same_client = (
                    _metadata_comparison_value(metadata["client_name"])
                    == _metadata_comparison_value(batch_metadata["client_name"])
                )

                if not same_engagement or not same_client:
                    raise ValueError(
                        "The files are not from the same engagement. "
                        "Please upload again. "
                        "Engagement metadata does not match across all four files. "
                        f"Expected EngagementId '{batch_metadata['engagement_id']}' "
                        f"and Client Name '{batch_metadata['client_name']}', but "
                        f"{uploaded_file.filename} contains EngagementId "
                        f"'{metadata['engagement_id']}' and Client Name "
                        f"'{metadata['client_name']}'."
                    )

            uploaded_data[dataset_type] = dataframe
            results.append(result)

        except ValueError as error:
            raise HTTPException(
                status_code=400,
                detail={
                    "status": "validation_failed",
                    "dataset_type": dataset_type,
                    "filename": uploaded_file.filename,
                    "message": str(error),
                },
            )

    file_engagement = find_engagement(engagements, batch_metadata["engagement_id"])

    batch_metadata = {
        **batch_metadata,
        "engagement_id": file_engagement["EngagementID"],
    }
    app.state.uploaded_data[auditor_id] = uploaded_data
    app.state.upload_metadata[auditor_id] = batch_metadata

    with get_connection() as conn:
        log_access(
            conn, auditor_id, "UploadValidated",
            f"Uploaded 4 files for engagement {file_engagement['EngagementID']}",
        )

    return {
        "status": "success",
        "message": "All files were uploaded and validated successfully.",
        "engagement": batch_metadata,
        "files": results,
    }




@app.post("/api/audit/run")
def run_audit(
    engagement_id: str = Query(...),
    auditor: dict = Depends(get_current_auditor),
):
    auditor_id = auditor["AuditorID"]
    uploaded_data = app.state.uploaded_data.get(auditor_id)
    upload_metadata = app.state.upload_metadata.get(auditor_id)

    if uploaded_data is None:
        raise HTTPException(
            status_code=400,
            detail={
                "status": "upload_required",
                "message": (
                    "Files not uploaded. Please upload all four required files "
                    "before running the audit."
                ),
            },
        )

    if _metadata_comparison_value(upload_metadata["engagement_id"]) != (
        _metadata_comparison_value(engagement_id)
    ):
        raise HTTPException(
            status_code=400,
            detail={
                "status": "engagement_mismatch",
                "message": (
                    f"The uploaded files belong to engagement "
                    f"{upload_metadata['engagement_id']}, but {engagement_id} "
                    "is selected. Upload the files again for the selected "
                    "engagement."
                ),
            },
        )

  
    with get_connection() as conn:
        engagement = require_engagement(conn, auditor, engagement_id)

      
        policy = load_policy(conn, engagement["EngagementID"])
        if policy is None:
            raise HTTPException(
                status_code=400,
                detail={
                    "status": "policy_required",
                    "message": POLICY_REQUIRED_MESSAGE,
                },
            )

     
        mismatches = physical_policy_mismatches(
            policy, uploaded_data["account_inventory"]
        )
        if mismatches:
            raise HTTPException(
                status_code=400,
                detail={
                    "status": "physical_policy_mismatch",
                    "message": " ".join(mismatches),
                },
            )

        run = conn.execute(
            'INSERT INTO "AuditRuns" ("AuditorID", "EngagementID") '
            'VALUES (%s, %s) RETURNING "AuditRunID"',
            (auditor_id, engagement["EngagementID"]),
        ).fetchone()
        run_id = run["AuditRunID"]

        conn.execute(
            'INSERT INTO "AuditHistory" ("AuditRunID", "EventType", "Description") '
            "VALUES (%s, %s, %s)",
            (
                run_id,
                "RunStarted",
                f"Audit started for {engagement['EngagementID']} "
                f"({engagement['EngagementName']})",
            ),
        )

    try:
        ticket_interpretation = interpret_tickets(
            uploaded_data["it_action_tickets"],
            uploaded_data["account_inventory"],
        )

        reports = generate_audit_report(
            hr=uploaded_data["staff_termination_register"],
            tickets=uploaded_data["it_action_tickets"],
            inventory=uploaded_data["account_inventory"],
            events=uploaded_data["iam_events"],
            ticket_interpretation=ticket_interpretation,
            output_dir=PROJECT_ROOT / "reports" / engagement["EngagementID"],
            policy=policy,
        )

        app.state.audit_reports[auditor_id] = reports

        response = {
            "status": "success",
            "message": "Audit completed successfully.",
            "engagement": upload_metadata,
            "run_id": run_id,
        
            "policy": policy,
            "consolidated_report": dataframe_to_records(
                reports["consolidated_report"]
            ),
            "evidence_consistency": dataframe_to_records(
                reports["evidence_consistency"]
            ),
            "disabled_access_summary": dataframe_to_records(
                reports["disabled_access_summary"]
            ),
            "final_summary": dataframe_to_records(
                reports["final_summary"]
            ),
        
            "finding_explanations": dataframe_to_records(
                reports["finding_explanation_report"]
            ),
      
            "related_iam_events": reports["related_iam_events"],
      
            "ticket_notes": ticket_notes_for_display(ticket_interpretation),
        }

   
        payload = jsonable_encoder(response)

        overall = reports["final_summary"]["overall_status"].astype(str).str.lower()
        description = (
            f"Audit completed: {len(overall)} employees "
            f"(Pass {int((overall == 'pass').sum())}, "
            f"Fail {int((overall == 'fail').sum())}, "
            f"Review Required {int(overall.isin(['reviewed_required', 'review_required']).sum())})"
        )

        with get_connection() as conn:
            conn.execute(
                'UPDATE "AuditRuns" SET "Status" = \'Completed\', '
                '"CompletedAt" = CURRENT_TIMESTAMP WHERE "AuditRunID" = %s',
                (run_id,),
            )
            conn.execute(
                'INSERT INTO "AuditResults" '
                '("AuditRunID", "EngagementID", "ResultJson") '
                "VALUES (%s, %s, %s::jsonb)",
                (
                    run_id,
                    engagement["EngagementID"],
                    json.dumps(payload),
                ),
            )
            conn.execute(
                'INSERT INTO "AuditHistory" '
                '("AuditRunID", "EventType", "Description") VALUES (%s, %s, %s)',
                (run_id, "RunCompleted", description),
            )

        app.state.uploaded_data.pop(auditor_id, None)
        return payload

    except HTTPException:
        raise
    except Exception as error:
        with get_connection() as conn:
            conn.execute(
                'UPDATE "AuditRuns" SET "Status" = \'Failed\', '
                '"CompletedAt" = CURRENT_TIMESTAMP WHERE "AuditRunID" = %s',
                (run_id,),
            )
            conn.execute(
                'INSERT INTO "AuditHistory" '
                '("AuditRunID", "EventType", "Description") VALUES (%s, %s, %s)',
                (run_id, "RunFailed", f"Audit failed: {str(error)[:500]}"),
            )

        raise HTTPException(
            status_code=500,
            detail={
                "status": "audit_failed",
                "message": "Audit execution failed.",
                "error": str(error),
            },
        )


@app.get("/api/audit/explanations")
def get_finding_explanations(auditor: dict = Depends(get_current_auditor)):
    reports = app.state.audit_reports.get(auditor["AuditorID"])

    if reports is None:
        raise HTTPException(
            status_code=404,
            detail="No audit report is available. Run an audit first.",
        )

    return dataframe_to_records(reports["finding_explanation_report"])