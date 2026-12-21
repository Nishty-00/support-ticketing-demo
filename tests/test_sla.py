from datetime import datetime, timedelta, timezone

import pytest

from ticketing.models import Priority, Status, Ticket
from ticketing.sla import SLA_HOURS, is_sla_breached, sla_deadline, sla_hours, time_remaining

CREATED = datetime(2026, 2, 1, 8, 0, tzinfo=timezone.utc)


def ticket(priority: Priority, first_response_at: datetime | None = None) -> Ticket:
    return Ticket(
        1, "Title", "Body", priority, Status.OPEN, 1, CREATED,
        first_response_at=first_response_at,
    )


@pytest.mark.parametrize(
    "priority, hours",
    [(Priority.URGENT, 1), (Priority.HIGH, 4), (Priority.NORMAL, 24), (Priority.LOW, 72)],
)
def test_sla_hours_per_priority(priority, hours):
    assert sla_hours(priority) == hours
    assert sla_deadline(ticket(priority)) == CREATED + timedelta(hours=hours)


def test_every_priority_has_an_sla():
    assert set(SLA_HOURS) == set(Priority)


def test_not_breached_at_exact_deadline():
    t = ticket(Priority.HIGH)
    assert not is_sla_breached(t, sla_deadline(t))


def test_breached_just_after_deadline():
    t = ticket(Priority.HIGH)
    assert is_sla_breached(t, sla_deadline(t) + timedelta(seconds=1))


def test_first_response_prevents_breach():
    t = ticket(Priority.URGENT, first_response_at=CREATED + timedelta(hours=5))
    assert not is_sla_breached(t, CREATED + timedelta(days=2))


def test_time_remaining_goes_negative_after_deadline():
    t = ticket(Priority.URGENT)
    assert time_remaining(t, CREATED) == timedelta(hours=1)
    assert time_remaining(t, CREATED + timedelta(hours=3)) == timedelta(hours=-2)
