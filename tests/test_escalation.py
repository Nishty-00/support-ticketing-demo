from ticketing.audit import audit_trail
from ticketing.escalation import escalate_overdue_tickets
from ticketing.tickets import assign_ticket, create_ticket, record_first_response


def make(store, clock, org, priority, team=None):
    return create_ticket(
        store, clock, title="Outage", description="Service unavailable",
        team_id=(team or org.support).id, priority=priority,
    )


def test_overdue_urgent_ticket_is_escalated(store, clock, org):
    ticket = make(store, clock, org, "urgent")
    clock.advance(hours=1, minutes=5)
    assert escalate_overdue_tickets(store, clock) == [ticket]
    assert ticket.escalated_at == clock.now()


def test_urgent_ticket_within_sla_is_not_escalated(store, clock, org):
    ticket = make(store, clock, org, "urgent")
    clock.advance(minutes=59)
    assert escalate_overdue_tickets(store, clock) == []
    assert ticket.escalated_at is None


def test_answered_urgent_ticket_is_not_escalated(store, clock, org):
    ticket = make(store, clock, org, "urgent")
    record_first_response(store, clock, ticket.id, org.agent.id)
    clock.advance(hours=4)
    assert escalate_overdue_tickets(store, clock) == []


def test_escalation_assigns_team_lead(store, clock, org):
    ticket = make(store, clock, org, "urgent", team=org.billing)
    assign_ticket(store, clock, ticket.id, org.billing_agent.id)
    clock.advance(hours=2)
    escalate_overdue_tickets(store, clock)
    assert ticket.assignee_id == org.billing_lead.id


def test_ticket_is_escalated_only_once(store, clock, org):
    ticket = make(store, clock, org, "urgent")
    clock.advance(hours=2)
    escalate_overdue_tickets(store, clock)
    first = ticket.escalated_at
    clock.advance(hours=2)
    assert escalate_overdue_tickets(store, clock) == []
    assert ticket.escalated_at == first
    assert [e.action for e in audit_trail(store, ticket.id)].count("escalated") == 1


def test_escalation_audit_entry(store, clock, org):
    ticket = make(store, clock, org, "urgent")
    clock.advance(hours=2)
    escalate_overdue_tickets(store, clock)
    entry = audit_trail(store, ticket.id)[-1]
    assert entry.action == "escalated"
    assert entry.reason == "SLA breached"
    assert entry.actor_id is None


def test_low_normal_and_high_tickets_are_not_escalated(store, clock, org):
    tickets = [make(store, clock, org, p) for p in ("low", "normal", "high")]
    clock.advance(days=5)
    assert escalate_overdue_tickets(store, clock) == []
    assert all(t.escalated_at is None for t in tickets)
