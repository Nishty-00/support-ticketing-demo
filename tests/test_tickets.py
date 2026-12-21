import pytest

from ticketing.audit import audit_trail
from ticketing.errors import (
    AccessDeniedError,
    InvalidTicketError,
    InvalidTransitionError,
    NotFoundError,
)
from ticketing.models import Priority, Status
from ticketing.tickets import (
    MAX_TITLE_LENGTH,
    assign_ticket,
    can_transition,
    change_status,
    close_ticket,
    create_ticket,
    record_first_response,
)


def new_ticket(store, clock, org, **overrides):
    fields = dict(title="Login broken", description="Cannot sign in", team_id=org.support.id)
    fields.update(overrides)
    return create_ticket(store, clock, **fields)


def test_create_ticket_sets_defaults(store, clock, org):
    ticket = new_ticket(store, clock, org, tags=["VIP", " login ", "vip", ""])
    assert ticket.id == 1
    assert ticket.status is Status.OPEN
    assert ticket.priority is Priority.NORMAL
    assert ticket.created_at == clock.now()
    assert ticket.tags == ["login", "vip"]
    assert ticket.escalated_at is None
    assert [e.action for e in audit_trail(store, ticket.id)] == ["created"]


def test_create_ticket_accepts_priority_string(store, clock, org):
    assert new_ticket(store, clock, org, priority="urgent").priority is Priority.URGENT


@pytest.mark.parametrize(
    "overrides",
    [
        {"title": "   "},
        {"title": "x" * (MAX_TITLE_LENGTH + 1)},
        {"description": ""},
        {"priority": "critical"},
    ],
)
def test_create_ticket_validation(store, clock, org, overrides):
    with pytest.raises(InvalidTicketError):
        new_ticket(store, clock, org, **overrides)


def test_create_ticket_unknown_team(store, clock, org):
    with pytest.raises(NotFoundError):
        new_ticket(store, clock, org, team_id=42)


def test_assign_ticket_to_team_member(store, clock, org):
    ticket = new_ticket(store, clock, org)
    assign_ticket(store, clock, ticket.id, org.agent.id, actor_id=org.lead.id)
    assert ticket.assignee_id == org.agent.id
    entry = audit_trail(store, ticket.id)[-1]
    assert (entry.action, entry.actor_id, entry.reason) == ("assigned", org.lead.id, None)


def test_reassignment_records_previous_assignee(store, clock, org):
    ticket = new_ticket(store, clock, org)
    assign_ticket(store, clock, ticket.id, org.agent.id)
    assign_ticket(store, clock, ticket.id, org.lead.id)
    assert ticket.assignee_id == org.lead.id
    assert audit_trail(store, ticket.id)[-1].reason == f"reassigned from agent {org.agent.id}"


def test_assign_rejects_agent_from_other_team(store, clock, org):
    ticket = new_ticket(store, clock, org)
    with pytest.raises(AccessDeniedError):
        assign_ticket(store, clock, ticket.id, org.billing_agent.id)
    assert ticket.assignee_id is None


def test_assign_rejects_closed_ticket(store, clock, org):
    ticket = new_ticket(store, clock, org)
    close_ticket(store, clock, ticket.id)
    with pytest.raises(InvalidTicketError):
        assign_ticket(store, clock, ticket.id, org.agent.id)


def test_record_first_response(store, clock, org):
    ticket = new_ticket(store, clock, org)
    clock.advance(minutes=30)
    record_first_response(store, clock, ticket.id, org.agent.id)
    assert ticket.first_response_at == clock.now()
    assert ticket.status is Status.IN_PROGRESS


def test_first_response_is_only_recorded_once(store, clock, org):
    ticket = new_ticket(store, clock, org)
    record_first_response(store, clock, ticket.id, org.agent.id)
    first = ticket.first_response_at
    clock.advance(hours=1)
    record_first_response(store, clock, ticket.id, org.lead.id)
    assert ticket.first_response_at == first
    assert [e.action for e in audit_trail(store, ticket.id)].count("first_response") == 1


def test_first_response_requires_team_member(store, clock, org):
    ticket = new_ticket(store, clock, org)
    with pytest.raises(AccessDeniedError):
        record_first_response(store, clock, ticket.id, org.billing_agent.id)


def test_change_status_valid_path(store, clock, org):
    ticket = new_ticket(store, clock, org)
    for status in ("in_progress", "waiting", "in_progress", "resolved", "closed"):
        clock.advance(minutes=5)
        change_status(store, clock, ticket.id, status, actor_id=org.agent.id)
    assert ticket.status is Status.CLOSED
    assert audit_trail(store, ticket.id)[-1].action == "status:resolved->closed"


def test_change_status_rejects_invalid_transition(store, clock, org):
    ticket = new_ticket(store, clock, org)
    change_status(store, clock, ticket.id, Status.WAITING)
    with pytest.raises(InvalidTransitionError):
        change_status(store, clock, ticket.id, Status.CLOSED)
    assert ticket.status is Status.WAITING


def test_change_status_rejects_unknown_status(store, clock, org):
    ticket = new_ticket(store, clock, org)
    with pytest.raises(InvalidTicketError):
        change_status(store, clock, ticket.id, "archived")


def test_closed_is_terminal():
    assert not any(can_transition(Status.CLOSED, s) for s in Status)


def test_close_ticket_with_reason(store, clock, org):
    ticket = new_ticket(store, clock, org)
    close_ticket(store, clock, ticket.id, actor_id=org.lead.id, reason="duplicate")
    assert ticket.status is Status.CLOSED
    entry = audit_trail(store, ticket.id)[-1]
    assert entry.reason == "duplicate"
    with pytest.raises(InvalidTransitionError):
        close_ticket(store, clock, ticket.id)


def test_reopen_resolved_ticket(store, clock, org):
    ticket = new_ticket(store, clock, org)
    change_status(store, clock, ticket.id, Status.RESOLVED)
    clock.advance(days=1)
    change_status(store, clock, ticket.id, Status.OPEN, reason="customer replied")
    assert ticket.status is Status.OPEN
