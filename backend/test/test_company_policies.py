import os

os.environ.setdefault("SESSION_SECRET", "test")

from src.api import validate_policy


DEFAULT = {
    "HrRecordDeadline": "18:00",
    "TicketOpenHours": 2,
    "PrivilegedDeadline": "20:00",
    "NormalDeadline": "23:59",
}


def policy(**changes):
    return {**DEFAULT, **changes}


def test_default_policy_is_valid():
    assert validate_policy(DEFAULT) == {}


def test_hr_plus_ticket_equal_to_privileged_is_valid():
    # 18:00 + 2 h = 20:00, same as the privileged deadline.
    assert validate_policy(policy(PrivilegedDeadline="20:00")) == {}


def test_hr_plus_ticket_later_than_privileged_is_rejected():
    errors = validate_policy(policy(TicketOpenHours=3))
    assert list(errors) == ["PrivilegedDeadline"]
    assert "= 21:00" in errors["PrivilegedDeadline"]


def test_hr_plus_ticket_past_midnight_is_rejected():
    errors = validate_policy(policy(HrRecordDeadline="23:00", TicketOpenHours=2))
    assert "01:00 next day" in errors["PrivilegedDeadline"]


def test_privileged_later_than_normal_is_rejected():
    errors = validate_policy(policy(PrivilegedDeadline="23:00", NormalDeadline="22:00"))
    assert list(errors) == ["NormalDeadline"]


def test_ticket_hours_must_be_1_to_8():
    assert "TicketOpenHours" in validate_policy(policy(TicketOpenHours=0))
    assert "TicketOpenHours" in validate_policy(policy(TicketOpenHours=9))
    assert validate_policy(policy(TicketOpenHours=1, HrRecordDeadline="08:00")) == {}


def test_early_morning_deadlines_are_allowed():
    # Sudden layoff: access may be required to be cut early in the day.
    assert validate_policy(policy(
        HrRecordDeadline="07:00", TicketOpenHours=1,
        PrivilegedDeadline="08:00", NormalDeadline="09:00",
    )) == {}


def test_bad_time_text_is_rejected():
    errors = validate_policy(policy(HrRecordDeadline="25:00", NormalDeadline="abc"))
    assert set(errors) == {"HrRecordDeadline", "NormalDeadline"}