"""Escalation of tickets that have breached their first-response SLA.

Builds on :func:`ticketing.reports.sla_breaches`: every breached high or
urgent ticket is handed to its team lead and an audit entry is recorded.
"""

from __future__ import annotations

from ticketing.audit import log_action
from ticketing.clock import Clock
from ticketing.models import Priority, Ticket
from ticketing.reports import sla_breaches
from ticketing.store import TicketStore
from ticketing.teams import team_lead

ESCALATABLE: tuple[Priority, ...] = (Priority.HIGH, Priority.URGENT)
REASON = "SLA breached"


def _escalate(store: TicketStore, clock: Clock, ticket: Ticket) -> None:
    """Mark ``ticket`` escalated, hand it to the team lead and audit it."""
    ticket.escalated_at = clock.now()
    lead = team_lead(store, ticket.team_id)
    if lead is not None:
        ticket.assignee_id = lead.id
    log_action(store, ticket.id, "escalated", reason=REASON, clock=clock)


def escalate_overdue_tickets(store: TicketStore, clock: Clock) -> list[Ticket]:
    """Escalate breached high/urgent tickets and return them in breach order."""
    targets = [t for t in sla_breaches(store, clock.now()) if t.priority in ESCALATABLE]
    for ticket in targets:
        _escalate(store, clock, ticket)
    return targets
