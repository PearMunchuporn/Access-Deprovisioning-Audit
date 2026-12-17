"""Shared setup for the tests.

Run from the backend folder:   pytest
The tests do not need PostgreSQL or Ollama.
"""

import os
import sys
from pathlib import Path

import pandas as pd
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Never call the local AI model during tests.
os.environ["LLM_SUMMARY_ENABLED"] = "false"
os.environ["AI_NOTE_CACHE_FILE"] = ""

SYSTEMS = ["Email", "SSO", "Active Directory", "VPN"]


@pytest.fixture
def make_case():
    """Build HR, inventory and IAM event tables for one employee.

    Times are Thai time. Example:
        hr, inventory, events = make_case(
            last_working_day="2026-01-05",
            termination="2026-01-10",
            disabled={"Email": "2026-01-05 18:00"},
        )
    A system that is not in `disabled` has no disable event.
    """

    def build(
        last_working_day="2026-01-10",
        termination="2026-01-10",
        disabled=None,
        status="Disabled",
        snapshot="2026-01-31 18:00",
        systems=SYSTEMS,
    ):
        disabled = disabled or {}
        hr = pd.DataFrame([{
            "hr_record_id": "HR-1",
            "employee_id": "E1",
            "employee_name": "Test Person",
            "termination_effective_at": termination,
            "last_working_day": last_working_day,
        }])
        inventory = pd.DataFrame([{
            "inventory_id": f"INV-{system}",
            "employee_id": "E1",
            "employee_name": "Test Person",
            "system": system,
            "account_id": f"acc-{system}",
            "account_status": status,
            "last_updated_at": "",
            "snapshot_at": f"{snapshot}+07:00",
        } for system in systems])
        events = pd.DataFrame([{
            "event_id": f"EV-{system}",
            "employee_id": "E1",
            "account_id": f"acc-{system}",
            "system": system,
            "action": "Disable",
            "event_timestamp": f"{time}+07:00",
            "event_status": "Success",
            "ticket_id": "T-1",
        } for system, time in disabled.items()], columns=[
            "event_id", "employee_id", "account_id", "system", "action",
            "event_timestamp", "event_status", "ticket_id",
        ])
        return hr, inventory, events

    return build