import pytest

from ticketing.audit import audit_trail
from ticketing.escalation import escalate_overdue_tickets, should_escalate
from ticketing.teams import register_team
from ticketing.tickets import (
    assign_ticket,
    close_ticket,
    create_ticket,
    record_first_response,
)


def make(store, clock, org, priority, team=None):
    return create_ticket(
        store, clock, title=f"{priority} problem", description="details",
        team_id=(team or org.support).id, priority=priority,
    )


@pytest.mark.parametrize("priority, hours", [("urgent", 1), ("high", 4)])
def test_breached_high_and_urgent_tickets_are_escalated(store, clock, org, priority, hours):
    ticket = make(store, clock, org, priority)
    clock.advance(hours=hours, minutes=1)
    assert escalate_overdue_tickets(store, clock) == [ticket]
    assert ticket.escalated_at == clock.now()


@pytest.mark.parametrize("priority, hours", [("urgent", 1), ("high", 4)])
def test_tickets_within_sla_are_not_escalated(store, clock, org, priority, hours):
    ticket = make(store, clock, org, priority)
    clock.advance(hours=hours)
    assert escalate_overdue_tickets(store, clock) == []
    assert ticket.escalated_at is None


def test_answered_tickets_are_not_escalated(store, clock, org):
    ticket = make(store, clock, org, "urgent")
    record_first_response(store, clock, ticket.id, org.agent.id)
    clock.advance(hours=6)
    assert escalate_overdue_tickets(store, clock) == []
    assert ticket.escalated_at is None


def test_closed_tickets_are_not_escalated(store, clock, org):
    ticket = make(store, clock, org, "urgent")
    close_ticket(store, clock, ticket.id)
    clock.advance(hours=6)
    assert escalate_overdue_tickets(store, clock) == []


def test_escalation_assigns_team_lead(store, clock, org):
    ticket = make(store, clock, org, "high")
    assign_ticket(store, clock, ticket.id, org.agent.id)
    clock.advance(hours=5)
    escalate_overdue_tickets(store, clock)
    assert ticket.assignee_id == org.lead.id


def test_escalation_uses_lead_of_the_tickets_own_team(store, clock, org):
    support = make(store, clock, org, "urgent")
    billing = make(store, clock, org, "urgent", team=org.billing)
    clock.advance(hours=2)
    escalate_overdue_tickets(store, clock)
    assert support.assignee_id == org.lead.id
    assert billing.assignee_id == org.billing_lead.id


def test_team_without_lead_keeps_current_assignee(store, clock, org):
    team = register_team(store, "Leaderless")
    ticket = make(store, clock, org, "urgent", team=team)
    clock.advance(hours=2)
    assert escalate_overdue_tickets(store, clock) == [ticket]
    assert ticket.assignee_id is None
    assert ticket.escalated_at is not None


def test_ticket_is_escalated_at_most_once(store, clock, org):
    ticket = make(store, clock, org, "urgent")
    clock.advance(hours=2)
    escalate_overdue_tickets(store, clock)
    first_escalation = ticket.escalated_at
    assign_ticket(store, clock, ticket.id, org.agent.id)

    clock.advance(hours=3)
    assert escalate_overdue_tickets(store, clock) == []
    assert ticket.escalated_at == first_escalation
    assert ticket.assignee_id == org.agent.id
    actions = [e.action for e in audit_trail(store, ticket.id)]
    assert actions.count("escalated") == 1


def test_escalation_writes_audit_entry(store, clock, org):
    ticket = make(store, clock, org, "urgent")
    clock.advance(hours=2)
    escalate_overdue_tickets(store, clock)
    entry = audit_trail(store, ticket.id)[-1]
    assert entry.action == "escalated"
    assert entry.reason == "SLA breached"
    assert entry.actor_id is None
    assert entry.at == clock.now()


@pytest.mark.parametrize("priority", ["low", "normal"])
def test_low_and_normal_tickets_are_never_escalated(store, clock, org, priority):
    ticket = make(store, clock, org, priority)
    clock.advance(days=30)
    assert escalate_overdue_tickets(store, clock) == []
    assert ticket.escalated_at is None
    assert ticket.assignee_id is None
    assert "escalated" not in [e.action for e in audit_trail(store, ticket.id)]


def test_should_escalate(store, clock, org):
    ticket = make(store, clock, org, "high")
    assert not should_escalate(ticket, clock.now())
    clock.advance(hours=5)
    assert should_escalate(ticket, clock.now())
