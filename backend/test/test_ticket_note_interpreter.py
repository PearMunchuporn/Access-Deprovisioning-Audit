"""Rule-based reading of closure notes, and the AI guardrails."""

import json

import pandas as pd
import pytest

import src.audit_engine.ticket_note_interpreter as interpreter


def read(note):
    result = interpreter.interpret_closure_note(note)
    return (
        result["mentioned_systems"],
        result["completed_systems"],
        result["verification_systems"],
    )


@pytest.mark.parametrize("note, mentioned, completed", [
    ("AD account disabled.", ["Active Directory"], ["Active Directory"]),
    ("Mailbox removed. Okta deactivated. GlobalProtect revoked.",
     ["Email", "SSO", "VPN"], ["Email", "SSO", "VPN"]),
    ("Single sign-on disabled; Outlook access removed.", ["Email", "SSO"], ["Email", "SSO"]),
    # "Azure AD" is a cloud service, not on-premises Active Directory.
    ("Azure AD sign-in blocked. Email disabled.", ["Email"], ["Email"]),
    # The word "ad" is not Active Directory.
    ("Ad hoc request handled. Email disabled.", ["Email"], ["Email"]),
])
def test_system_aliases(note, mentioned, completed):
    found_mentioned, found_completed, _ = read(note)
    assert sorted(found_mentioned) == sorted(mentioned)
    assert sorted(found_completed) == sorted(completed)


def test_all_four_except_ad_does_not_count_ad():
    _, completed, _ = read("Disabled all four accounts except AD.")
    assert "Active Directory" not in completed
    assert sorted(completed) == ["Email", "SSO", "VPN"]


def test_negative_sentence_is_not_completed():
    _, completed, _ = read("Email disabled. VPN not disabled yet.")
    assert completed == ["Email"]


def test_verification_is_detected():
    _, completed, verification = read(
        "Email and SSO disabled. AD in progress. VPN requires verification."
    )
    assert sorted(completed) == ["Email", "SSO"]
    assert verification == ["VPN"]


def test_generic_note_has_insufficient_detail():
    result = interpreter.interpret_closure_note("Account deprovisioning completed.")
    assert result["insufficient_detail"] is True
    assert result["completed_systems"] == []


def run_with_fake_ai(monkeypatch, reply):
    monkeypatch.setenv("LLM_SUMMARY_ENABLED", "true")
    monkeypatch.setattr(interpreter, "generate_response", reply)
    monkeypatch.setattr(interpreter, "unload_model", lambda: None)
    tickets = pd.DataFrame([{
        "ticket_id": "T-1", "employee_id": "E1",
        "closure_note": "Email and SSO disabled. VPN requires verification.",
    }])
    return interpreter.ticket_notes_for_display(interpreter.interpret_tickets(tickets))["T-1"]


def test_ai_disagreement_keeps_rule_result(monkeypatch):
    """The AI wrongly says VPN is done: the page shows Disagree, the rules win."""
    fake_reply = json.dumps({
        "completed_systems": ["Email", "SSO", "VPN"],
        "summary": "Email and SSO are done. VPN still needs verification.",
    })
    note = run_with_fake_ai(monkeypatch, lambda prompt: fake_reply)

    checks = {row["system"]: row for row in note["rule_check"]}
    assert note["ai_used"] is True
    assert checks["Email"]["agree"] is True
    assert checks["VPN"]["rule"] == "Needs verification"
    assert checks["VPN"]["ai"] == "Completed"
    assert checks["VPN"]["agree"] is False


def test_ai_short_names_are_understood(monkeypatch):
    fake_reply = json.dumps({"completed_systems": ["email", "sso"], "summary": "x"})
    note = run_with_fake_ai(monkeypatch, lambda prompt: fake_reply)
    checks = {row["system"]: row for row in note["rule_check"]}
    assert checks["Email"]["ai"] == "Completed"
    assert checks["SSO"]["ai"] == "Completed"


def test_ai_summary_without_all_systems_is_rejected(monkeypatch):
    """A summary that drops systems fails validation: it is not shown,
    and the page is told it was rejected (not the original note)."""
    fake_reply = json.dumps({"completed_systems": ["Email", "SSO"], "summary": "Email done."})
    note = run_with_fake_ai(monkeypatch, lambda prompt: fake_reply)
    assert note["ai_summary"] is None
    assert note["ai_summary_rejected"] is True
    # The page shows what the AI wrote, crossed out, with the reason.
    assert note["ai_summary_rejected_text"] == "Email done."
    assert note["ai_summary_rejected_reason"] == "it did not mention SSO, VPN"


def test_valid_ai_summary_is_shown(monkeypatch):
    summary = "Email and SSO are done. VPN still needs verification."
    fake_reply = json.dumps({"completed_systems": ["Email", "SSO"], "summary": summary})
    note = run_with_fake_ai(monkeypatch, lambda prompt: fake_reply)
    assert note["ai_summary"] == summary
    assert note["ai_summary_rejected"] is False
    assert note["ai_summary_rejected_text"] is None


def test_audit_still_runs_when_ollama_is_down(monkeypatch, caplog):
    def fail(prompt):
        raise RuntimeError("Cannot connect to Ollama\nraw reply with client data")

    note = run_with_fake_ai(monkeypatch, fail)

    assert note["ai_used"] is False
    assert note["ai_summary_rejected"] is False  # AI did not run: nothing to reject
    assert {row["agree"] for row in note["rule_check"]} == {None}
    assert "Cannot connect to Ollama" in caplog.text
    assert "client data" not in caplog.text  # only the first line is logged