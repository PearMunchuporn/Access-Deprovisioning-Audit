import json

import pandas as pd

from src.audit_engine.ticket_note_interpreter import ai_rule_check, ticket_notes_for_display
from test_eee_expected import load_sample
from src.audit_engine.ticket_note_interpreter import interpret_tickets


def test_rule_check_when_ai_did_not_run():
    rows = ai_rule_check({
        "mentioned_systems": ["Email", "SSO"],
        "completed_systems": ["Email"],
        "verification_systems": float("nan"),
        "ai_completed_systems": float("nan"),
    })
    assert rows == [
        {"system": "Email", "rule": "Completed", "ai": None, "agree": None},
        {"system": "SSO", "rule": "Not confirmed", "ai": None, "agree": None},
    ]


def test_blank_values_are_not_nan():
    interpretation = pd.DataFrame([{
        "ticket_id": "T-1", "closure_note": float("nan"), "ai_used": False,
        "ai_summary_valid": True, "ai_summary": float("nan"),
        "mentioned_systems": [], "completed_systems": [], "verification_systems": [],
        "ai_completed_systems": float("nan"),
    }])
    notes = ticket_notes_for_display(interpretation)
    assert notes["T-1"]["closure_note"] is None
    assert notes["T-1"]["ai_summary"] is None
    json.dumps(notes, allow_nan=False)


def test_sample_notes_can_be_saved_as_json():
    data = load_sample()
    interpretation = interpret_tickets(data["it_action_tickets"], data["account_inventory"])
    json.dumps(ticket_notes_for_display(interpretation), allow_nan=False)