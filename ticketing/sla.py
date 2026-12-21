"""First-response service level agreement (SLA) calculations.

The SLA is measured from ticket creation until the first agent response.
Target hours per priority are defined in :mod:`ticketing.config.sla_policy`.
This module only computes deadlines and breach state; it never mutates
tickets.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from ticketing.config.sla_policy import SLA_HOURS
from ticketing.models import Priority, Ticket


def sla_hours(priority: Priority) -> int:
    """Return the first-response target in hours for ``priority``."""
    return SLA_HOURS[priority]


def compute_sla_deadline(ticket: Ticket) -> datetime:
    """Return the time by which ``ticket`` must receive a first response."""
    return ticket.created_at + timedelta(hours=sla_hours(ticket.priority))


def has_breached_sla(ticket: Ticket, now: datetime) -> bool:
    """True if ``now`` is past the deadline and nobody has responded yet."""
    return ticket.first_response_at is None and now > compute_sla_deadline(ticket)


def time_remaining(ticket: Ticket, now: datetime) -> timedelta:
    """Time left until the deadline; negative once the deadline has passed."""
    return compute_sla_deadline(ticket) - now
