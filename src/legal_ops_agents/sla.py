"""Business-hours SLA clock (no third-party dependencies)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

MAX_ITERATIONS = 10_000


class SlaError(ValueError):
    """Invalid SLA input."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class BusinessCalendar:
    """Simple weekly business calendar in the timezone of the received timestamp."""

    open_hour: int = 9
    close_hour: int = 17
    workdays: frozenset[int] = frozenset({0, 1, 2, 3, 4})  # Monday=0 .. Friday=4

    def __post_init__(self) -> None:
        if not 0 <= self.open_hour < self.close_hour <= 24:
            raise SlaError("invalid_calendar", "open_hour must be before close_hour, both 0-24")
        if not self.workdays:
            raise SlaError("invalid_calendar", "workdays must not be empty")

    def describe(self, received_at: datetime) -> dict[str, Any]:
        names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        tz_name = received_at.tzname() or "UTC"
        return {
            "open": f"{self.open_hour:02d}:00",
            "close": f"{self.close_hour:02d}:00",
            "workdays": [names[day] for day in sorted(self.workdays)],
            "timezone": tz_name,
            "public_holidays": "not modelled",
        }


def parse_datetime(value: str | datetime) -> datetime:
    """Parse ISO-8601 (trailing ``Z`` supported). Naive values are treated as UTC."""
    if isinstance(value, datetime):
        parsed = value
    else:
        if not isinstance(value, str) or not value.strip():
            raise SlaError("invalid_datetime", "received_at must be an ISO-8601 date-time string")
        text = value.strip()
        if text.endswith(("Z", "z")):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError as exc:
            raise SlaError(
                "invalid_datetime",
                f"could not parse {value!r}; use ISO-8601 such as 2026-01-05T10:00:00Z",
            ) from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _advance_to_open(current: datetime, calendar: BusinessCalendar) -> datetime:
    return (current + timedelta(days=1)).replace(
        hour=calendar.open_hour, minute=0, second=0, microsecond=0
    )


def compute_due_at(
    received_at: str | datetime, hours: float, calendar: BusinessCalendar | None = None
) -> datetime:
    """Add ``hours`` of business time to ``received_at``.

    Business hours are counted on ``calendar.workdays`` between open and close,
    evaluated in the timezone carried by ``received_at``. Public holidays are
    not modelled. ``hours`` must be greater than zero; a fractional number of
    hours is allowed.
    """
    cal = calendar or BusinessCalendar()
    start = parse_datetime(received_at)
    try:
        remaining = timedelta(hours=float(hours))
    except (TypeError, ValueError) as exc:
        raise SlaError("invalid_hours", "hours must be a number") from exc
    if remaining <= timedelta(0):
        raise SlaError("invalid_hours", "hours must be greater than zero")
    if remaining > timedelta(days=365):
        raise SlaError("invalid_hours", "hours must be 8760 or fewer")

    current = start
    iterations = 0
    while remaining > timedelta(0):
        iterations += 1
        if iterations > MAX_ITERATIONS:
            raise SlaError("calendar_exhausted", "could not place the SLA deadline")
        if current.weekday() not in cal.workdays:
            current = _advance_to_open(current, cal)
            continue
        day_open = current.replace(hour=cal.open_hour, minute=0, second=0, microsecond=0)
        day_close = current.replace(hour=cal.close_hour, minute=0, second=0, microsecond=0)
        if current < day_open:
            current = day_open
        elif current >= day_close:
            current = _advance_to_open(current, cal)
            continue
        available = day_close - current
        if remaining <= available:
            return current + remaining
        remaining -= available
        current = _advance_to_open(current, cal)
    return current
