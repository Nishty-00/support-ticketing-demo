"""Automatic escalation of urgent tickets that miss their first-response SLA."""

from __future__ import annotations

from ticketing.audit import log_action
from ticketing.clock import Clock
from ticketing.models import Priority, Ticket
from ticketing.sla import is_sla_breached
from ticketing.store import TicketStore
from ticketing.teams import team_lead

ESCALATION_REASON = "SLA breached"


def escalate_overdue_tickets(store: TicketStore, clock: Clock) -> list[Ticket]:
    """Escalate overdue urgent tickets to their team lead.

    A ticket qualifies when it is urgent, active, has no first response,
    is past its SLA deadline and has not been escalated yet. Returns the
    tickets escalated by this call.
    """
    now = clock.now()
    candidates = store.list_tickets(
        lambda t: t.priority is Priority.URGENT
        and t.is_active
        and t.escalated_at is None
        and is_sla_breached(t, now)
    )
    for ticket in candidates:
        ticket.escalated_at = now
        lead = team_lead(store, ticket.team_id)
        if lead is not None:
            ticket.assignee_id = lead.id
        log_action(store, ticket.id, "escalated", reason=ESCALATION_REASON, clock=clock)
    return candidates
