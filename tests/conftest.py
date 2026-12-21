"""Shared pytest fixtures."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

import pytest

from ticketing.clock import FixedClock
from ticketing.models import Agent, Role, Team
from ticketing.store import TicketStore
from ticketing.teams import register_agent, register_team

START = datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc)


@dataclass
class Org:
    """A small organisation used by most tests."""

    support: Team
    billing: Team
    lead: Agent
    agent: Agent
    billing_lead: Agent
    billing_agent: Agent


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(START)


@pytest.fixture
def store(clock: FixedClock) -> TicketStore:
    return TicketStore(clock)


@pytest.fixture
def org(store: TicketStore) -> Org:
    support = register_team(store, "Support")
    billing = register_team(store, "Billing")
    lead = register_agent(store, "Lena Lead", "lena@example.com", support.id, Role.LEAD)
    agent = register_agent(store, "Sam Agent", "sam@example.com", support.id)
    billing_lead = register_agent(store, "Bill Lead", "bill@example.com", billing.id, Role.LEAD)
    billing_agent = register_agent(store, "Bea Agent", "bea@example.com", billing.id)
    return Org(support, billing, lead, agent, billing_lead, billing_agent)
