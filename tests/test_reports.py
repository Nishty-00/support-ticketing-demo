from ticketing.audit import audit_trail
from ticketing.models import Priority
from ticketing.reports import (
    agent_workload,
    agent_workload_by_priority,
    open_tickets_by_priority,
    sla_breaches,
    unassigned_tickets,
)
from ticketing.tickets import (
    assign_ticket,
    close_ticket,
    create_ticket,
    record_first_response,
)
from ticketing.reports import sla_dashboard
from ticketing.sla import sla_deadline


def make(store, clock, org, priority, team=None):
    return create_ticket(
        store, clock, title=f"{priority} issue", description="details",
        team_id=(team or org.support).id, priority=priority,
    )


def test_open_tickets_by_priority_counts_active_only(store, clock, org):
    make(store, clock, org, "high")
    make(store, clock, org, "high")
    closed = make(store, clock, org, "low")
    close_ticket(store, clock, closed.id)
    counts = open_tickets_by_priority(store)
    assert counts == {
        Priority.LOW: 0, Priority.NORMAL: 0, Priority.HIGH: 2, Priority.URGENT: 0,
    }


def test_sla_breaches_lists_overdue_unanswered_tickets(store, clock, org):
    urgent = make(store, clock, org, "urgent")
    high = make(store, clock, org, "high")
    answered = make(store, clock, org, "urgent")
    make(store, clock, org, "normal")
    record_first_response(store, clock, answered.id, org.agent.id)
    clock.advance(hours=5)
    assert sla_breaches(store, clock.now()) == [urgent, high]


def test_sla_breaches_ignores_inactive_tickets(store, clock, org):
    ticket = make(store, clock, org, "urgent")
    close_ticket(store, clock, ticket.id)
    clock.advance(hours=2)
    assert sla_breaches(store, clock.now()) == []


def test_sla_breaches_does_not_modify_tickets(store, clock, org):
    ticket = make(store, clock, org, "urgent")
    clock.advance(hours=3)
    before = len(audit_trail(store, ticket.id))
    assert sla_breaches(store, clock.now()) == [ticket]
    assert ticket.escalated_at is None
    assert ticket.assignee_id is None
    assert len(audit_trail(store, ticket.id)) == before


def test_agent_workload_includes_idle_agents(store, clock, org):
    first = make(store, clock, org, "normal")
    second = make(store, clock, org, "high")
    done = make(store, clock, org, "low")
    assign_ticket(store, clock, first.id, org.agent.id)
    assign_ticket(store, clock, second.id, org.agent.id)
    assign_ticket(store, clock, done.id, org.lead.id)
    close_ticket(store, clock, done.id)
    assert agent_workload(store) == {
        org.lead.id: 0, org.agent.id: 2, org.billing_lead.id: 0, org.billing_agent.id: 0,
    }


def _zeros():
    return {priority: 0 for priority in Priority}


def test_agent_workload_by_priority_counts_open_tickets(store, clock, org):
    high = make(store, clock, org, "high")
    urgent = make(store, clock, org, "urgent")
    other_team = make(store, clock, org, "low", team=org.billing)
    assign_ticket(store, clock, high.id, org.agent.id)
    assign_ticket(store, clock, urgent.id, org.agent.id)
    assign_ticket(store, clock, other_team.id, org.billing_agent.id)
    report = agent_workload_by_priority(store, org.support.id)
    assert list(report) == [org.agent.id, org.lead.id]
    assert report[org.agent.id][Priority.HIGH] == 1
    assert report[org.agent.id][Priority.URGENT] == 1
    assert report[org.lead.id] == _zeros()
    assert org.billing_agent.id not in report


def test_agent_workload_by_priority_ignores_resolved_and_closed(store, clock, org):
    opened = make(store, clock, org, "normal")
    closed = make(store, clock, org, "high")
    assign_ticket(store, clock, opened.id, org.lead.id)
    assign_ticket(store, clock, closed.id, org.lead.id)
    close_ticket(store, clock, closed.id)
    report = agent_workload_by_priority(store, org.support.id)
    assert report[org.lead.id][Priority.NORMAL] == 1
    assert report[org.lead.id][Priority.HIGH] == 0


def test_agent_workload_by_priority_excludes_sla_breached_open_tickets(store, clock, org):
    waiting = make(store, clock, org, "normal")
    breached = make(store, clock, org, "urgent")
    assign_ticket(store, clock, waiting.id, org.agent.id)
    assign_ticket(store, clock, breached.id, org.agent.id)
    clock.advance(hours=2)
    report = agent_workload_by_priority(store, org.support.id)
    assert report[org.agent.id][Priority.NORMAL] == 1
    assert report[org.agent.id][Priority.URGENT] == 0


def test_sla_dashboard_groups_breached_tickets_by_team(store, clock, org):
    support = make(store, clock, org, "urgent")
    billing = make(store, clock, org, "high", team=org.billing)
    answered = make(store, clock, org, "urgent")
    record_first_response(store, clock, answered.id, org.agent.id)
    clock.advance(hours=5)
    dashboard = sla_dashboard(store, clock.now())
    assert set(dashboard) == {org.support.id, org.billing.id}
    support_row = dashboard[org.support.id][0]
    assert support_row["ticket"] == support
    assert support_row["deadline"] == sla_deadline(support)
    assert support_row["overdue"] == clock.now() - sla_deadline(support)
    assert dashboard[org.billing.id][0]["ticket"] == billing
    assert answered not in [row["ticket"] for rows in dashboard.values() for row in rows]


def test_unassigned_tickets_highest_priority_first(store, clock, org):
    low = make(store, clock, org, "low")
    urgent = make(store, clock, org, "urgent")
    assigned = make(store, clock, org, "high")
    assign_ticket(store, clock, assigned.id, org.agent.id)
    assert unassigned_tickets(store) == [urgent, low]
