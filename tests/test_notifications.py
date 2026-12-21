from ticketing.models import Status
from ticketing.notifications import (
    assignment_notice,
    daily_digest,
    escalation_notice,
    sla_warning,
    status_change_notice,
)
from ticketing.tickets import create_ticket


def urgent_ticket(store, clock, org):
    return create_ticket(
        store, clock, title="Site down", description="500 errors",
        team_id=org.support.id, priority="urgent",
    )


def test_assignment_notice(store, clock, org):
    ticket = urgent_ticket(store, clock, org)
    note = assignment_notice(ticket, org.agent)
    assert note.recipient == "sam@example.com"
    assert note.subject == f"Assigned: #{ticket.id} [URGENT] Site down"
    assert "Hi Sam Agent" in note.body
    assert "2026-03-02 10:00" in note.body


def test_status_change_notice(store, clock, org):
    ticket = urgent_ticket(store, clock, org)
    ticket.status = Status.WAITING
    note = status_change_notice(ticket, org.agent, Status.OPEN)
    assert "moved from open to waiting" in note.body


def test_sla_warning_before_and_after_deadline(store, clock, org):
    ticket = urgent_ticket(store, clock, org)
    clock.advance(minutes=45)
    assert "15 minute(s) remain" in sla_warning(ticket, org.agent, clock.now()).body
    clock.advance(minutes=30)
    assert "passed 15 minute(s) ago" in sla_warning(ticket, org.agent, clock.now()).body


def test_daily_digest(store, clock, org):
    ticket = urgent_ticket(store, clock, org)
    note = daily_digest(org.agent, [ticket])
    assert note.subject == "Daily digest: 1 ticket(s)"
    assert f"- #{ticket.id} [URGENT] Site down (open)" in note.body
    assert "no active tickets" in daily_digest(org.agent, []).body


def test_escalation_notice(store, clock, org):
    ticket = urgent_ticket(store, clock, org)
    clock.advance(hours=1, minutes=20)
    note = escalation_notice(ticket, org.lead, clock.now())
    assert note.recipient == "lena@example.com"
    assert note.subject == f"Escalated: #{ticket.id} [URGENT] Site down"
    assert "20 minute(s) past its deadline" in note.body
