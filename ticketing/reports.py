"""Read-only reports over the ticket store.

Reports never modify tickets. In particular :func:`sla_breaches` only lists
breached tickets; acting on them is left to people.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from ticketing.models import Priority, Ticket
from ticketing.sla import is_sla_breached, sla_deadline
from ticketing.store import TicketStore


def open_tickets_by_priority(store: TicketStore) -> dict[Priority, int]:
    """Count active tickets per priority; every priority is present."""
    counts = {priority: 0 for priority in Priority}
    for ticket in store.list_tickets(lambda t: t.is_active):
        counts[ticket.priority] += 1
    return counts


def sla_breaches(store: TicketStore, now: datetime) -> list[Ticket]:
    """List active tickets whose first-response SLA is breached at ``now``.

    Results are ordered by deadline (most overdue first), then by id.
    """
    breached = store.list_tickets(lambda t: t.is_active and is_sla_breached(t, now))
    return sorted(breached, key=lambda t: (sla_deadline(t), t.id))


def sla_dashboard(store: TicketStore, now: datetime) -> dict[int, list[dict[str, object]]]:
    """Breached tickets grouped by team, with deadline and time overdue.

    Uses the existing ``sla_deadline`` and ``is_sla_breached`` calculations.
    Tickets with a first response are not listed. Within a team, tickets are
    ordered by deadline, most overdue first.
    """
    grouped: dict[int, list[dict[str, object]]] = {}
    for ticket in store.list_tickets(lambda t: t.is_active and is_sla_breached(t, now)):
        deadline = sla_deadline(ticket)
        overdue: timedelta = now - deadline
        grouped.setdefault(ticket.team_id, []).append(
            {"ticket": ticket, "deadline": deadline, "overdue": overdue}
        )
    for rows in grouped.values():
        rows.sort(key=lambda row: (row["deadline"], getattr(row["ticket"], "id", 0)))
    return grouped


def agent_workload(store: TicketStore) -> dict[int, int]:
    """Number of active tickets assigned to each agent (agents with none get 0)."""
    workload = {agent.id: 0 for agent in store.list_agents()}
    for ticket in store.list_tickets(lambda t: t.is_active and t.assignee_id is not None):
        assert ticket.assignee_id is not None
        workload[ticket.assignee_id] = workload.get(ticket.assignee_id, 0) + 1
    return workload


def agent_workload_by_priority(store: TicketStore, team_id: int) -> dict[int, dict[Priority, int]]:
    """Open-ticket counts per priority for each agent of ``team_id``.

    Open means the ticket is not resolved or closed. Tickets whose first-response
    SLA is already breached are left out, because the breach dashboard tracks
    them. Agents with no matching tickets appear with zero counts. Agents are
    ordered by total open tickets, highest first.
    """
    now = store.clock.now()
    counts = {
        agent.id: {priority: 0 for priority in Priority}
        for agent in store.list_agents(lambda agent: agent.team_id == team_id)
    }
    for ticket in store.list_tickets(
        lambda t: (
            t.is_active
            and t.team_id == team_id
            and t.assignee_id is not None
            and not is_sla_breached(t, now)
        )
    ):
        assert ticket.assignee_id is not None
        if ticket.assignee_id in counts:
            counts[ticket.assignee_id][ticket.priority] += 1
    return dict(
        sorted(
            counts.items(),
            key=lambda item: (-sum(item[1].values()), item[0]),
        )
    )


def unassigned_tickets(store: TicketStore) -> list[Ticket]:
    """Active tickets nobody is working on, highest priority first."""
    tickets = store.list_tickets(lambda t: t.is_active and t.assignee_id is None)
    return sorted(tickets, key=lambda t: (-t.priority.rank, t.created_at, t.id))
