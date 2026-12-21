"""Team and agent registration."""

from __future__ import annotations

import re

from ticketing.errors import InvalidTicketError
from ticketing.models import Agent, Role, Team
from ticketing.store import TicketStore

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def register_team(store: TicketStore, name: str) -> Team:
    """Create a team with a unique, non-empty name."""
    clean = name.strip()
    if not clean:
        raise InvalidTicketError("team name must not be empty")
    if any(team.name.lower() == clean.lower() for team in store.list_teams()):
        raise InvalidTicketError(f"team {clean!r} already exists")
    return store.add_team(Team(id=store.next_id("team"), name=clean))


def register_agent(
    store: TicketStore,
    name: str,
    email: str,
    team_id: int,
    role: Role | str = Role.AGENT,
) -> Agent:
    """Create an agent in ``team_id``.

    Registering an agent with the ``lead`` role makes them the team lead. A
    team can only have one lead; use :func:`set_team_lead` to change it.
    """
    team = store.get_team(team_id)
    role = Role(role)
    clean_name = name.strip()
    clean_email = email.strip().lower()
    if not clean_name:
        raise InvalidTicketError("agent name must not be empty")
    if not _EMAIL_RE.match(clean_email):
        raise InvalidTicketError(f"invalid email address: {email!r}")
    if any(agent.email == clean_email for agent in store.list_agents()):
        raise InvalidTicketError(f"email {clean_email!r} is already registered")
    if role is Role.LEAD and team.lead_id is not None:
        raise InvalidTicketError(f"team {team.name!r} already has a lead")

    agent = store.add_agent(
        Agent(
            id=store.next_id("agent"),
            name=clean_name,
            email=clean_email,
            team_id=team.id,
            role=role,
        )
    )
    if role is Role.LEAD:
        team.lead_id = agent.id
    return agent


def set_team_lead(store: TicketStore, team_id: int, agent_id: int) -> Team:
    """Promote ``agent_id`` to lead of ``team_id``, demoting any previous lead."""
    team = store.get_team(team_id)
    agent = store.get_agent(agent_id)
    if agent.team_id != team.id:
        raise InvalidTicketError(f"agent {agent.id} is not a member of team {team.id}")
    if team.lead_id is not None and team.lead_id != agent.id:
        store.get_agent(team.lead_id).role = Role.AGENT
    agent.role = Role.LEAD
    team.lead_id = agent.id
    return team


def team_lead(store: TicketStore, team_id: int) -> Agent | None:
    """Return the lead of ``team_id``, or ``None`` if the team has no lead."""
    team = store.get_team(team_id)
    if team.lead_id is None:
        return None
    return store.get_agent(team.lead_id)


def team_members(store: TicketStore, team_id: int) -> list[Agent]:
    """Return all agents in ``team_id`` ordered by id."""
    store.get_team(team_id)
    return store.list_agents(lambda agent: agent.team_id == team_id)
