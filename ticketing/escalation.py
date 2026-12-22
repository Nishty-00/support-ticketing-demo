"""Automatic escalation of overdue high-priority tickets.

A ticket is escalated when it is high or urgent priority, still active, has
missed its first-response SLA, and has not been escalated before. Escalation
hands the ticket to the lead of the ticket's team and records an audit entry.
"""

from __future__ import annotations

from datetime import datetime

from ticketing.audit import log_action
from ticketing.clock import Clock
from ticketing.models import Priority, Ticket
from ticketing.sla import is_sla_breached
from ticketing.store import TicketStore
from ticketing.teams import team_lead

ESCALATION_PRIORITIES: frozenset[Priority] = frozenset({Priority.HIGH, Priority.URGENT})
ESCALATION_ACTION = "escalated"
ESCALATION_REASON = "SLA breached"


def should_escalate(ticket: Ticket, now: datetime) -> bool:
    """True if ``ticket`` qualifies for automatic escalation at ``now``."""
    return (
        ticket.priority in ESCALATION_PRIORITIES
        and ticket.is_active
        and ticket.escalated_at is None
        and is_sla_breached(ticket, now)
    )


def escalate_overdue_tickets(store: TicketStore, clock: Clock) -> list[Ticket]:
    """Escalate every qualifying ticket and return the ones escalated.

    Each escalated ticket gets ``escalated_at`` set, is assigned to its team
    lead (if the team has one) and receives an ``escalated`` audit entry with
    the reason ``"SLA breached"``. Tickets already escalated are skipped, so
    running this repeatedly is safe.
    """
    now = clock.now()
    escalated: list[Ticket] = []
    for ticket in store.list_tickets(lambda t: should_escalate(t, now)):
        lead = team_lead(store, ticket.team_id)
        ticket.escalated_at = now
        if lead is not None:
            ticket.assignee_id = lead.id
        log_action(store, ticket.id, ESCALATION_ACTION, reason=ESCALATION_REASON, clock=clock)
        escalated.append(ticket)
    return escalated
