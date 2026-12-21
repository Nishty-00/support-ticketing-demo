from datetime import datetime, timezone

import pytest

from ticketing.models import Agent, AuditEntry, Priority, Role, Status, Ticket

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def make_ticket(**overrides) -> Ticket:
    fields = dict(
        id=1,
        title="Printer on fire",
        description="Smoke everywhere",
        priority=Priority.HIGH,
        status=Status.OPEN,
        team_id=1,
        created_at=NOW,
    )
    fields.update(overrides)
    return Ticket(**fields)


def test_priority_rank_orders_low_to_urgent():
    ranks = [p.rank for p in (Priority.LOW, Priority.NORMAL, Priority.HIGH, Priority.URGENT)]
    assert ranks == sorted(ranks)
    assert len(set(ranks)) == 4


@pytest.mark.parametrize(
    "status, active",
    [
        (Status.OPEN, True),
        (Status.IN_PROGRESS, True),
        (Status.WAITING, True),
        (Status.RESOLVED, False),
        (Status.CLOSED, False),
    ],
)
def test_status_is_active(status, active):
    assert status.is_active is active
    assert make_ticket(status=status).is_active is active


def test_ticket_defaults():
    ticket = make_ticket()
    assert ticket.assignee_id is None
    assert ticket.first_response_at is None
    assert ticket.escalated_at is None
    assert ticket.tags == []
    assert not ticket.has_first_response


def test_ticket_tags_are_not_shared_between_instances():
    first, second = make_ticket(), make_ticket(id=2)
    first.tags.append("vip")
    assert second.tags == []


def test_enums_compare_with_plain_strings():
    assert Priority("urgent") is Priority.URGENT
    assert Status.IN_PROGRESS == "in_progress"
    assert Role("lead") is Role.LEAD


def test_agent_is_lead():
    assert Agent(1, "A", "a@example.com", 1, Role.LEAD).is_lead
    assert not Agent(2, "B", "b@example.com", 1).is_lead


def test_audit_entry_is_immutable():
    entry = AuditEntry(1, 1, None, "created", None, NOW)
    with pytest.raises(AttributeError):
        entry.action = "changed"  # type: ignore[misc]
