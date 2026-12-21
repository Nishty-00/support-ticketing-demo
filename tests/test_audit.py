from datetime import timedelta

import pytest

from ticketing.audit import audit_trail, log_action
from ticketing.clock import FixedClock
from ticketing.errors import NotFoundError
from ticketing.tickets import create_ticket


@pytest.fixture
def ticket(store, clock, org):
    return create_ticket(
        store, clock, title="VPN down", description="No VPN", team_id=org.support.id
    )


def test_log_action_records_fields(store, clock, org, ticket):
    clock.advance(minutes=10)
    entry = log_action(store, ticket.id, "note", actor_id=org.agent.id, reason="called customer")
    assert entry.ticket_id == ticket.id
    assert entry.actor_id == org.agent.id
    assert entry.action == "note"
    assert entry.reason == "called customer"
    assert entry.at == clock.now()


def test_log_action_defaults_to_system_actor(store, ticket):
    entry = log_action(store, ticket.id, "note")
    assert entry.actor_id is None
    assert entry.reason is None


def test_log_action_uses_explicit_clock(store, ticket, clock):
    other = FixedClock(clock.now() + timedelta(days=7))
    assert log_action(store, ticket.id, "note", clock=other).at == other.now()


def test_log_action_validation(store, ticket):
    with pytest.raises(NotFoundError):
        log_action(store, 999, "note")
    with pytest.raises(ValueError):
        log_action(store, ticket.id, "  ")


def test_audit_trail_is_per_ticket_and_ordered(store, clock, org, ticket):
    other = create_ticket(
        store, clock, title="Other", description="Other", team_id=org.support.id
    )
    log_action(store, ticket.id, "first")
    log_action(store, other.id, "elsewhere")
    log_action(store, ticket.id, "second")
    assert [e.action for e in audit_trail(store, ticket.id)] == ["created", "first", "second"]
    assert [e.action for e in audit_trail(store, other.id)] == ["created", "elsewhere"]


def test_audit_trail_unknown_ticket(store):
    with pytest.raises(NotFoundError):
        audit_trail(store, 123)
