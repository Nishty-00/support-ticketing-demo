import pytest

from ticketing.audit import audit_trail
from ticketing.escalation import escalate_overdue_tickets
from ticketing.models import Priority
from ticketing.tickets import assign_ticket, create_ticket, record_first_response


@pytest.fixture
def open_ticket(store, clock, org):
    def _open(priority: Priority, team=None):
        return create_ticket(
            store, clock, title="Checkout failing", description="Card form errors",
            team_id=(team or org.support).id, priority=priority,
        )
    return _open


@pytest.mark.parametrize("priority", [Priority.HIGH, Priority.URGENT])
def test_breached_ticket_is_escalated(clock, store, open_ticket, priority):
    ticket = open_ticket(priority)
    clock.advance(hours=4, seconds=1)
    assert escalate_overdue_tickets(store, clock) == [ticket]
    assert ticket.escalated_at == clock.now()


def test_ticket_before_deadline_is_left_alone(clock, store, open_ticket):
    ticket = open_ticket(Priority.HIGH)
    clock.advance(hours=3, minutes=59)
    assert escalate_overdue_tickets(store, clock) == []
    assert ticket.escalated_at is None


def test_responded_ticket_is_left_alone(clock, store, org, open_ticket):
    ticket = open_ticket(Priority.URGENT)
    clock.advance(minutes=20)
    record_first_response(store, clock, ticket.id, org.agent.id)
    clock.advance(hours=3)
    assert escalate_overdue_tickets(store, clock) == []


def test_escalated_ticket_goes_to_team_lead(clock, store, org, open_ticket):
    ticket = open_ticket(Priority.URGENT)
    assign_ticket(store, clock, ticket.id, org.agent.id)
    other = open_ticket(Priority.HIGH, team=org.billing)
    clock.advance(hours=5)
    escalate_overdue_tickets(store, clock)
    assert ticket.assignee_id == org.lead.id
    assert other.assignee_id == org.billing_lead.id


def test_escalation_is_audited(clock, store, open_ticket):
    ticket = open_ticket(Priority.URGENT)
    clock.advance(hours=2)
    escalate_overdue_tickets(store, clock)
    entry = audit_trail(store, ticket.id)[-1]
    assert (entry.action, entry.reason, entry.actor_id) == ("escalated", "SLA breached", None)


@pytest.mark.parametrize("priority", [Priority.LOW, Priority.NORMAL])
def test_low_and_normal_never_escalate(clock, store, open_ticket, priority):
    ticket = open_ticket(priority)
    clock.advance(days=10)
    assert escalate_overdue_tickets(store, clock) == []
    assert ticket.escalated_at is None
    assert ticket.assignee_id is None
