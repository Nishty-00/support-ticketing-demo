"""Builders for notification messages.

This module only formats messages. Delivery (email, chat, etc.) is the
responsibility of the caller.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from ticketing.models import Agent, Status, Ticket
from ticketing.sla import compute_sla_deadline, time_remaining


@dataclass(frozen=True)
class Notification:
    """A rendered message ready to be delivered."""

    recipient: str
    subject: str
    body: str


def _ticket_ref(ticket: Ticket) -> str:
    return f"#{ticket.id} [{ticket.priority.value.upper()}] {ticket.title}"


def assignment_notice(ticket: Ticket, agent: Agent) -> Notification:
    """Tell ``agent`` that ``ticket`` has been assigned to them."""
    return Notification(
        recipient=agent.email,
        subject=f"Assigned: {_ticket_ref(ticket)}",
        body=(
            f"Hi {agent.name},\n\n"
            f"Ticket {_ticket_ref(ticket)} has been assigned to you.\n"
            f"First response due by {compute_sla_deadline(ticket):%Y-%m-%d %H:%M %Z}."
        ),
    )


def status_change_notice(
    ticket: Ticket, agent: Agent, previous: Status
) -> Notification:
    """Tell ``agent`` that the status of ``ticket`` changed."""
    return Notification(
        recipient=agent.email,
        subject=f"Status changed: {_ticket_ref(ticket)}",
        body=(
            f"Hi {agent.name},\n\n"
            f"Ticket {_ticket_ref(ticket)} moved from "
            f"{previous.value} to {ticket.status.value}."
        ),
    )


def sla_warning(ticket: Ticket, agent: Agent, now: datetime) -> Notification:
    """Warn ``agent`` about how long is left before the SLA deadline."""
    remaining = time_remaining(ticket, now)
    minutes = int(remaining.total_seconds() // 60)
    if minutes >= 0:
        detail = f"{minutes} minute(s) remain before the first-response deadline."
    else:
        detail = f"The first-response deadline passed {-minutes} minute(s) ago."
    return Notification(
        recipient=agent.email,
        subject=f"SLA warning: {_ticket_ref(ticket)}",
        body=f"Hi {agent.name},\n\n{detail}",
    )


def daily_digest(agent: Agent, tickets: Sequence[Ticket]) -> Notification:
    """Summarise the tickets currently assigned to ``agent``."""
    if tickets:
        lines = "\n".join(f"- {_ticket_ref(t)} ({t.status.value})" for t in tickets)
        body = f"Hi {agent.name},\n\nYou have {len(tickets)} active ticket(s):\n{lines}"
    else:
        body = f"Hi {agent.name},\n\nYou have no active tickets."
    return Notification(
        recipient=agent.email,
        subject=f"Daily digest: {len(tickets)} ticket(s)",
        body=body,
    )
