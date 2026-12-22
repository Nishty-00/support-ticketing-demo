import pytest

from ticketing.audit import audit_trail
from ticketing.escalation import (
    Escalation,
    escalate_overdue_tickets,
    escalate_ticket,
    is_eligible_for_escalation,
    pending_escalations,
)
from ticketing.models import Priority
from ticketing.teams import register_team, set_team_lead
from ticketing.tickets import (
    assign_ticket,
    change_status,
    close_ticket,
    create_ticket,
    record_first_response,
)


def make(store, clock, org, priority, team=None):
    return create_ticket(
        store, clock, title=f"{priority} incident", description="details",
        team_id=(team or org.support).id, priority=priority,
    )


def escalated_ids(store, clock):
    return [e.ticket_id for e in escalate_overdue_tickets(store, clock)]


# -- eligibility -------------------------------------------------------


@pytest.mark.parametrize("priority, hours", [("high", 4), ("urgent", 1)])
def test_overdue_unanswered_high_and_urgent_tickets_escalate(store, clock, org, priority, hours):
    ticket = make(store, clock, org, priority)
    clock.advance(hours=hours, seconds=1)
    assert escalated_ids(store, clock) == [ticket.id]
    assert ticket.escalated_at == clock.now()


@pytest.mark.parametrize("priority, hours", [("high", 4), ("urgent", 1)])
def test_no_escalation_at_or_before_deadline(store, clock, org, priority, hours):
    ticket = make(store, clock, org, priority)
    clock.advance(hours=hours)
    assert escalated_ids(store, clock) == []
    assert ticket.escalated_at is None


def test_responded_tickets_do_not_escalate(store, clock, org):
    ticket = make(store, clock, org, "high")
    clock.advance(hours=1)
    record_first_response(store, clock, ticket.id, org.agent.id)
    clock.advance(hours=10)
    assert escalated_ids(store, clock) == []


def test_resolved_and_closed_tickets_do_not_escalate(store, clock, org):
    resolved = make(store, clock, org, "urgent")
    closed = make(store, clock, org, "urgent")
    change_status(store, clock, resolved.id, "resolved")
    close_ticket(store, clock, closed.id)
    clock.advance(hours=3)
    assert escalated_ids(store, clock) == []


def test_waiting_tickets_still_escalate(store, clock, org):
    ticket = make(store, clock, org, "urgent")
    change_status(store, clock, ticket.id, "waiting")
    clock.advance(hours=2)
    assert escalated_ids(store, clock) == [ticket.id]


@pytest.mark.parametrize("priority", ["low", "normal"])
def test_low_and_normal_tickets_never_escalate(store, clock, org, priority):
    ticket = make(store, clock, org, priority)
    for _ in range(3):
        clock.advance(days=30)
        assert escalated_ids(store, clock) == []
    assert ticket.escalated_at is None
    assert ticket.assignee_id is None
    assert all(e.action != "escalated" for e in audit_trail(store, ticket.id))
    assert not is_eligible_for_escalation(ticket, clock.now())


# -- assignment --------------------------------------------------------


def test_escalated_ticket_is_assigned_to_team_lead(store, clock, org):
    ticket = make(store, clock, org, "urgent")
    assign_ticket(store, clock, ticket.id, org.agent.id)
    clock.advance(hours=2)
    [result] = escalate_overdue_tickets(store, clock)
    assert ticket.assignee_id == org.lead.id
    assert result == Escalation(ticket.id, org.agent.id, org.lead.id, clock.now())


def test_lead_is_taken_from_the_tickets_team(store, clock, org):
    support = make(store, clock, org, "high")
    billing = make(store, clock, org, "high", team=org.billing)
    clock.advance(hours=5)
    escalate_overdue_tickets(store, clock)
    assert support.assignee_id == org.lead.id
    assert billing.assignee_id == org.billing_lead.id


def test_current_lead_is_used_after_lead_change(store, clock, org):
    ticket = make(store, clock, org, "urgent")
    set_team_lead(store, org.support.id, org.agent.id)
    clock.advance(hours=2)
    escalate_overdue_tickets(store, clock)
    assert ticket.assignee_id == org.agent.id


def test_team_without_lead_is_escalated_without_reassignment(store, clock, org):
    team = register_team(store, "Overflow")
    ticket = make(store, clock, org, "urgent", team=team)
    clock.advance(hours=2)
    [result] = escalate_overdue_tickets(store, clock)
    assert ticket.escalated_at == clock.now()
    assert result.new_assignee_id is None


# -- at most once ------------------------------------------------------


def test_ticket_is_escalated_at_most_once(store, clock, org):
    ticket = make(store, clock, org, "urgent")
    clock.advance(hours=2)
    escalate_overdue_tickets(store, clock)
    first_at = ticket.escalated_at
    assign_ticket(store, clock, ticket.id, org.agent.id, actor_id=org.lead.id)

    for _ in range(3):
        clock.advance(hours=1)
        assert escalate_overdue_tickets(store, clock) == []

    assert ticket.escalated_at == first_at
    assert ticket.assignee_id == org.agent.id
    assert [e.action for e in audit_trail(store, ticket.id)].count("escalated") == 1


def test_only_new_breaches_escalate_on_later_runs(store, clock, org):
    first = make(store, clock, org, "urgent")
    clock.advance(hours=2)
    assert escalated_ids(store, clock) == [first.id]
    second = make(store, clock, org, "urgent")
    clock.advance(hours=2)
    assert escalated_ids(store, clock) == [second.id]


# -- audit -------------------------------------------------------------


def test_escalation_records_audit_entry(store, clock, org):
    ticket = make(store, clock, org, "high")
    clock.advance(hours=5)
    escalate_overdue_tickets(store, clock)
    entry = audit_trail(store, ticket.id)[-1]
    assert entry.action == "escalated"
    assert entry.reason == "SLA breached"
    assert entry.actor_id is None
    assert entry.at == clock.now()


# -- helpers -----------------------------------------------------------


def test_pending_escalations_orders_urgent_first(store, clock, org):
    high = make(store, clock, org, "high")
    urgent = make(store, clock, org, "urgent")
    make(store, clock, org, "normal")
    clock.advance(hours=5)
    assert pending_escalations(store, clock.now()) == [urgent, high]
    assert high.escalated_at is None


def test_escalate_ticket_directly(store, clock, org):
    ticket = make(store, clock, org, Priority.HIGH)
    result = escalate_ticket(store, clock, ticket)
    assert result.ticket_id == ticket.id
    assert ticket.escalated_at == clock.now()
    assert not is_eligible_for_escalation(ticket, clock.now())
