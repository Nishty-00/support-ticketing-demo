"""Run a short demo: ``python -m ticketing``."""

from __future__ import annotations

from datetime import datetime, timezone

from ticketing import reports
from ticketing.audit import audit_trail
from ticketing.clock import FixedClock
from ticketing.models import Priority, Role
from ticketing.store import TicketStore
from ticketing.teams import register_agent, register_team
from ticketing.tickets import assign_ticket, create_ticket, record_first_response


def main() -> None:
    """Build a small dataset and print a few reports."""
    clock = FixedClock(datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc))
    store = TicketStore(clock)

    billing = register_team(store, "Billing")
    lead = register_agent(store, "Ada Lead", "ada@example.com", billing.id, Role.LEAD)
    agent = register_agent(store, "Bo Agent", "bo@example.com", billing.id)

    urgent = create_ticket(
        store, clock, title="Card charged twice", description="Double charge on invoice 42",
        team_id=billing.id, priority=Priority.URGENT,
    )
    normal = create_ticket(
        store, clock, title="Update VAT number", description="New VAT id for the account",
        team_id=billing.id, priority=Priority.NORMAL,
    )
    assign_ticket(store, clock, normal.id, agent.id, actor_id=lead.id)

    clock.advance(hours=2)
    record_first_response(store, clock, normal.id, agent.id)

    now = clock.now()
    print(f"Now: {now:%Y-%m-%d %H:%M %Z}")
    print("Open tickets by priority:")
    for priority, count in reports.open_tickets_by_priority(store).items():
        print(f"  {priority.value:<7} {count}")
    print("SLA breaches:")
    for ticket in reports.sla_breaches(store, now):
        print(f"  #{ticket.id} {ticket.title} ({ticket.priority.value})")
    print("Agent workload:")
    for agent_id, count in reports.agent_workload(store).items():
        print(f"  {store.get_agent(agent_id).name:<10} {count}")
    print(f"Audit trail for #{urgent.id}:")
    for entry in audit_trail(store, urgent.id):
        print(f"  {entry.at:%H:%M} {entry.action}")


if __name__ == "__main__":
    main()
