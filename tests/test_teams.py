import pytest

from ticketing.errors import InvalidTicketError, NotFoundError
from ticketing.models import Role
from ticketing.teams import (
    register_agent,
    register_team,
    set_team_lead,
    team_lead,
    team_members,
)


def test_register_team_trims_name(store):
    team = register_team(store, "  Support  ")
    assert team.name == "Support"
    assert team.lead_id is None


def test_register_team_rejects_blank_and_duplicate(store):
    register_team(store, "Support")
    with pytest.raises(InvalidTicketError):
        register_team(store, "   ")
    with pytest.raises(InvalidTicketError):
        register_team(store, "support")


def test_registering_lead_sets_team_lead(org, store):
    assert team_lead(store, org.support.id) == org.lead
    assert org.support.lead_id == org.lead.id


def test_team_without_lead(store):
    team = register_team(store, "Night shift")
    assert team_lead(store, team.id) is None


def test_register_agent_validates_input(store, org):
    with pytest.raises(InvalidTicketError):
        register_agent(store, "", "x@example.com", org.support.id)
    with pytest.raises(InvalidTicketError):
        register_agent(store, "X", "not-an-email", org.support.id)
    with pytest.raises(InvalidTicketError):
        register_agent(store, "X", "SAM@example.com", org.support.id)
    with pytest.raises(NotFoundError):
        register_agent(store, "X", "x@example.com", 999)


def test_second_lead_rejected(store, org):
    with pytest.raises(InvalidTicketError):
        register_agent(store, "Other", "other@example.com", org.support.id, Role.LEAD)


def test_set_team_lead_demotes_previous_lead(store, org):
    set_team_lead(store, org.support.id, org.agent.id)
    assert team_lead(store, org.support.id) == org.agent
    assert org.agent.role is Role.LEAD
    assert org.lead.role is Role.AGENT


def test_set_team_lead_requires_membership(store, org):
    with pytest.raises(InvalidTicketError):
        set_team_lead(store, org.support.id, org.billing_agent.id)


def test_team_members(store, org):
    assert team_members(store, org.billing.id) == [org.billing_lead, org.billing_agent]
