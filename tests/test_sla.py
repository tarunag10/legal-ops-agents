"""Tests for the business-hours SLA clock."""

from __future__ import annotations

from datetime import datetime

from legal_ops_agents.sla import BusinessCalendar, SlaError, compute_due_at, parse_datetime


def dt(text):
    return parse_datetime(text)


def test_hours_within_one_day():
    due = compute_due_at("2026-01-05T10:00:00Z", 4)  # Monday
    assert due.isoformat() == "2026-01-05T14:00:00+00:00"


def test_overnight_rolls_to_next_morning():
    due = compute_due_at("2026-01-05T16:00:00Z", 2)  # Mon 16:00 + 1h + 1h
    assert due.isoformat() == "2026-01-06T10:00:00+00:00"


def test_weekend_is_skipped():
    due = compute_due_at("2026-01-09T16:00:00Z", 4)  # Friday 16:00
    assert due.isoformat() == "2026-01-12T12:00:00+00:00"  # Monday 1h + 3h


def test_weekend_start_rolls_to_monday_open():
    due = compute_due_at("2026-01-10T10:00:00Z", 4)  # Saturday
    assert due.isoformat() == "2026-01-12T13:00:00+00:00"


def test_before_open_starts_at_open():
    due = compute_due_at("2026-01-05T08:00:00Z", 8)
    assert due.isoformat() == "2026-01-05T17:00:00+00:00"


def test_after_close_starts_next_day():
    due = compute_due_at("2026-01-05T18:00:00Z", 1)
    assert due.isoformat() == "2026-01-06T10:00:00+00:00"


def test_multi_day_sla():
    due = compute_due_at("2026-01-05T10:00:00Z", 24)
    assert due.isoformat() == "2026-01-08T10:00:00+00:00"


def test_fractional_hours():
    due = compute_due_at("2026-01-05T10:00:00Z", 1.5)
    assert due.isoformat() == "2026-01-05T11:30:00+00:00"


def test_timezone_offset_is_preserved():
    due = compute_due_at("2026-01-05T10:00:00+01:00", 4)
    assert due.isoformat() == "2026-01-05T14:00:00+01:00"


def test_naive_is_utc():
    due = compute_due_at(datetime(2026, 1, 5, 10, 0), 4)
    assert due.isoformat() == "2026-01-05T14:00:00+00:00"


def test_custom_calendar():
    cal = BusinessCalendar(open_hour=8, close_hour=12)
    due = compute_due_at("2026-01-05T11:00:00Z", 2, cal)
    assert due.isoformat() == "2026-01-06T09:00:00+00:00"


def test_calendar_description():
    cal = BusinessCalendar()
    described = cal.describe(dt("2026-01-05T10:00:00Z"))
    assert described["open"] == "09:00" and described["close"] == "17:00"
    assert described["workdays"] == ["Mon", "Tue", "Wed", "Thu", "Fri"]
    assert described["public_holidays"] == "not modelled"


def test_invalid_inputs():
    for hours in (0, -1, "x", 100000):
        try:
            compute_due_at("2026-01-05T10:00:00Z", hours)
        except SlaError as exc:
            assert exc.code == "invalid_hours"
        else:
            raise AssertionError(f"hours={hours!r} should raise")
    for raw in ("", "not-a-date", "2026-13-40T10:00:00Z"):
        try:
            parse_datetime(raw)
        except SlaError as exc:
            assert exc.code == "invalid_datetime"
        else:
            raise AssertionError(f"{raw!r} should raise")
    try:
        BusinessCalendar(open_hour=18, close_hour=9)
    except SlaError as exc:
        assert exc.code == "invalid_calendar"
    else:
        raise AssertionError("bad calendar should raise")
