"""First-response service level agreement (SLA) calculations.

The SLA is measured from ticket creation until the first agent response.
This module only computes deadlines and breach state; it never mutates
tickets.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from ticketing.models import Priority, Ticket

SLA_HOURS: dict[Priority, int] = {
    Priority.URGENT: 1,
    Priority.HIGH: 4,
    Priority.NORMAL: 24,
    Priority.LOW: 72,
}


def sla_hours(priority: Priority) -> int:
    """Return the first-response target in hours for ``priority``."""
    return SLA_HOURS[priority]


def sla_deadline(ticket: Ticket) -> datetime:
    """Return the time by which ``ticket`` must receive a first response."""
    return ticket.created_at + timedelta(hours=sla_hours(ticket.priority))


def is_sla_breached(ticket: Ticket, now: datetime) -> bool:
    """True if ``now`` is past the deadline and nobody has responded yet."""
    return ticket.first_response_at is None and now > sla_deadline(ticket)


def time_remaining(ticket: Ticket, now: datetime) -> timedelta:
    """Time left until the deadline; negative once the deadline has passed."""
    return sla_deadline(ticket) - now
