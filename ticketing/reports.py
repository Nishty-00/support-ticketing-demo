"""Read-only reports over the ticket store.

Reports never modify tickets. In particular :func:`sla_breaches` only lists
breached tickets; acting on them is left to people.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime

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


def agent_workload(store: TicketStore) -> dict[int, int]:
    """Number of active tickets assigned to each agent (agents with none get 0)."""
    workload = {agent.id: 0 for agent in store.list_agents()}
    for ticket in store.list_tickets(lambda t: t.is_active and t.assignee_id is not None):
        assert ticket.assignee_id is not None
        workload[ticket.assignee_id] = workload.get(ticket.assignee_id, 0) + 1
    return workload


def agent_workload_by_priority(store: TicketStore, team_id: int) -> dict[int, dict[Priority, int]]:
    """Open-ticket counts per priority for each agent of ``team_id``.

    Open means the ticket is not resolved or closed. Agents with no matching
    tickets appear with zero counts. Agents are ordered by total open tickets,
    highest first.
    """
    counts = {
        agent.id: {priority: 0 for priority in Priority}
        for agent in store.list_agents(lambda agent: agent.team_id == team_id)
    }
    for ticket in store.list_tickets(
        lambda t: t.is_active and t.team_id == team_id and t.assignee_id is not None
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


@dataclass(frozen=True)
class TagUsage:
    """How often a tag is used across tickets."""

    tag: str
    active: int
    total: int


def tag_usage(store: TicketStore, *, limit: int | None = None) -> list[TagUsage]:
    """Count tag usage across all tickets, most used first.

    ``active`` counts open, in-progress and waiting tickets; ``total`` counts
    every ticket. Ties are broken alphabetically. ``limit`` keeps only the
    top N rows.
    """
    total: Counter[str] = Counter()
    active: Counter[str] = Counter()
    for ticket in store.list_tickets():
        total.update(ticket.tags)
        if ticket.is_active:
            active.update(ticket.tags)
    rows = [TagUsage(tag, active[tag], count) for tag, count in total.items()]
    rows.sort(key=lambda row: (-row.total, -row.active, row.tag))
    return rows if limit is None else rows[:limit]
