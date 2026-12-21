from datetime import datetime, timezone

import pytest

from ticketing.clock import SystemClock
from ticketing.errors import InvalidTicketError, NotFoundError
from ticketing.models import Agent, Priority, Status, Team, Ticket
from ticketing.store import TicketStore

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def ticket(ticket_id: int, priority: Priority = Priority.NORMAL) -> Ticket:
    return Ticket(ticket_id, f"T{ticket_id}", "desc", priority, Status.OPEN, 1, NOW)


def test_default_clock_is_system_clock():
    assert isinstance(TicketStore().clock, SystemClock)


def test_ids_are_sequential_per_kind():
    store = TicketStore()
    assert [store.next_id("ticket") for _ in range(3)] == [1, 2, 3]
    assert store.next_id("agent") == 1
    assert store.next_id("team") == 1
    assert store.next_id("audit") == 1


def test_unknown_kind_rejected():
    with pytest.raises(ValueError):
        TicketStore().next_id("widget")


def test_add_and_get_round_trip():
    store = TicketStore()
    store.add_team(Team(1, "Support"))
    store.add_agent(Agent(1, "A", "a@example.com", 1))
    store.add_ticket(ticket(1))
    assert store.get_team(1).name == "Support"
    assert store.get_agent(1).email == "a@example.com"
    assert store.get_ticket(1).title == "T1"


@pytest.mark.parametrize("getter", ["get_ticket", "get_agent", "get_team"])
def test_get_missing_raises_not_found(getter):
    with pytest.raises(NotFoundError) as excinfo:
        getattr(TicketStore(), getter)(99)
    assert excinfo.value.entity_id == 99


def test_duplicate_id_rejected():
    store = TicketStore()
    store.add_ticket(ticket(1))
    with pytest.raises(InvalidTicketError):
        store.add_ticket(ticket(1))


def test_list_is_sorted_and_filterable():
    store = TicketStore()
    for ticket_id in (3, 1, 2):
        store.add_ticket(ticket(ticket_id, Priority.HIGH if ticket_id != 2 else Priority.LOW))
    assert [t.id for t in store.list_tickets()] == [1, 2, 3]
    high = store.list_tickets(lambda t: t.priority is Priority.HIGH)
    assert [t.id for t in high] == [1, 3]
