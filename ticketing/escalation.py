"""Automatic escalation of overdue high-priority tickets.

High and urgent tickets that miss their first-response SLA are handed to the
lead of the ticket's team. Each ticket is escalated at most once; the
``escalated_at`` timestamp records that it has happened.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from ticketing.audit import log_action
from ticketing.clock import Clock
from ticketing.models import Priority, Ticket
from ticketing.sla import is_sla_breached
from ticketing.store import TicketStore
from ticketing.teams import team_lead

AUTO_ESCALATED_PRIORITIES: frozenset[Priority] = frozenset({Priority.HIGH, Priority.URGENT})
ESCALATION_ACTION = "escalated"
ESCALATION_REASON = "SLA breached"


@dataclass(frozen=True)
class Escalation:
    """Outcome of escalating a single ticket."""

    ticket_id: int
    previous_assignee_id: int | None
    new_assignee_id: int | None
    at: datetime


def is_eligible_for_escalation(ticket: Ticket, now: datetime) -> bool:
    """True if ``ticket`` should be auto-escalated at ``now``.

    The ticket must be high or urgent, still active, never escalated, and
    past its first-response deadline without a response.
    """
    if ticket.priority not in AUTO_ESCALATED_PRIORITIES:
        return False
    if not ticket.is_active or ticket.escalated_at is not None:
        return False
    return is_sla_breached(ticket, now)


def pending_escalations(store: TicketStore, now: datetime) -> list[Ticket]:
    """Tickets that would be escalated at ``now``, most urgent first."""
    tickets = store.list_tickets(lambda t: is_eligible_for_escalation(t, now))
    return sorted(tickets, key=lambda t: (-t.priority.rank, t.created_at, t.id))


def escalate_ticket(store: TicketStore, clock: Clock, ticket: Ticket) -> Escalation:
    """Escalate one ticket: stamp it, assign the team lead and audit it."""
    now = clock.now()
    previous = ticket.assignee_id
    lead = team_lead(store, ticket.team_id)
    ticket.escalated_at = now
    if lead is not None:
        ticket.assignee_id = lead.id
    log_action(store, ticket.id, ESCALATION_ACTION, reason=ESCALATION_REASON, clock=clock)
    return Escalation(
        ticket_id=ticket.id,
        previous_assignee_id=previous,
        new_assignee_id=ticket.assignee_id,
        at=now,
    )


def escalate_overdue_tickets(store: TicketStore, clock: Clock) -> list[Escalation]:
    """Escalate every eligible ticket and describe what changed.

    Safe to run on a schedule: tickets escalated by an earlier run are
    skipped because ``escalated_at`` is already set.
    """
    return [
        escalate_ticket(store, clock, ticket)
        for ticket in pending_escalations(store, clock.now())
    ]
