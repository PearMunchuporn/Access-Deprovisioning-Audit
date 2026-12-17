"""Who is using the site?  (simulated single sign-on for this portfolio demo)

There is no login page. Like a C# `Session["AuditorID"]`, every request is
identified by `request.session["AuditorID"]`. In a real company the portal /
SSO would put this value in the session; here the line below does it.

Every request is still checked against the database:
    - no AuditorID, or not found in "Auditors"  -> 401
    - "isActive" = false (the auditor has left) -> 403
    - an auditor only sees engagements listed in "AuditorEngagements",
      and only while the engagement is active.

NOT for real use: anyone who can open the site can pick an identity.
"""

from fastapi import HTTPException, Request

from src.db import get_connection

# The auditor used when the browser has no session yet.
# Change it to test another person, or set it to None to answer 401 instead.
DEFAULT_AUDITOR_ID = "AUD5555"

INACTIVE_ENGAGEMENT_MESSAGE = "This engagement is no longer active."


def _fail(status_code, message):
    raise HTTPException(
        status_code=status_code,
        detail={"status": "access_denied", "message": message},
    )


def log_access(conn, auditor_id, event_type, details=None):
    conn.execute(
        'INSERT INTO "AuditorAccessLogs" ("AuditorID", "EventType", "Details") '
        "VALUES (%s, %s, %s)",
        (auditor_id, event_type, details),
    )


def get_current_auditor(request: Request):
    """FastAPI dependency: return the auditor of this session or raise 401/403."""
    if not request.session.get("AuditorID") and DEFAULT_AUDITOR_ID:
        request.session["AuditorID"] = DEFAULT_AUDITOR_ID

    auditor_id = request.session.get("AuditorID")
    if not auditor_id:
        _fail(401, "No auditor session. Please sign in through the company portal.")

    denied_message = None
    with get_connection() as conn:
        auditor = conn.execute(
            'SELECT "AuditorID", "AuditorName", "isActive" FROM "Auditors" '
            'WHERE "AuditorID" = %s',
            (auditor_id,),
        ).fetchone()

        if auditor is None:
            _fail(401, "Auditor not found. Access is not allowed.")

        if not auditor["isActive"]:
            log_access(conn, auditor_id, "AccessDenied", "Inactive auditor")
            denied_message = "This auditor account is no longer active."
        elif not request.session.get("access_logged"):
            log_access(conn, auditor_id, "Access", "Opened the audit site")
            request.session["access_logged"] = True

    if denied_message:
        _fail(403, denied_message)

    return {
        "AuditorID": auditor["AuditorID"],
        "AuditorName": auditor["AuditorName"],
    }


def _same_id(left, right):
    return " ".join(str(left).split()).casefold() == " ".join(str(right).split()).casefold()


def get_auditor_engagements(conn, auditor_id):
    """Active engagements this auditor belongs to."""
    return conn.execute(
        'SELECT e."EngagementID", e."EngagementName" '
        'FROM "AuditorEngagements" ae '
        'JOIN "Engagements" e ON e."EngagementID" = ae."EngagementID" '
        'WHERE ae."AuditorID" = %s AND e."isActive" '
        'ORDER BY e."EngagementID"',
        (auditor_id,),
    ).fetchall()


def find_engagement(engagements, engagement_id):
    for engagement in engagements:
        if _same_id(engagement["EngagementID"], engagement_id):
            return engagement
    return None


def is_inactive_engagement_of(conn, auditor_id, engagement_id):
    """True when the auditor belongs to this engagement but it is inactive.

    An auditor who is not assigned gets no hint that the engagement exists.
    """
    rows = conn.execute(
        'SELECT e."EngagementID" '
        'FROM "AuditorEngagements" ae '
        'JOIN "Engagements" e ON e."EngagementID" = ae."EngagementID" '
        'WHERE ae."AuditorID" = %s AND NOT e."isActive"',
        (auditor_id,),
    ).fetchall()
    return any(_same_id(row["EngagementID"], engagement_id) for row in rows)


def require_engagement(conn, auditor, engagement_id):
    """Return the engagement or raise 403 (and log it) if it is not allowed."""
    engagement = find_engagement(
        get_auditor_engagements(conn, auditor["AuditorID"]),
        engagement_id,
    )

    if engagement is None:
        inactive = is_inactive_engagement_of(
            conn, auditor["AuditorID"], engagement_id
        )
        log_access(
            conn,
            auditor["AuditorID"],
            "AccessDenied",
            f"Engagement {engagement_id} is not available to this auditor",
        )
        conn.commit()
        _fail(
            403,
            INACTIVE_ENGAGEMENT_MESSAGE
            if inactive
            else "You are not authorized to access this engagement.",
        )

    return engagement