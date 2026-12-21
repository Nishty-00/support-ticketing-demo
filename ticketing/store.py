"""In-memory persistence for tickets, agents, teams and audit entries."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import TypeVar

from ticketing.clock import Clock, SystemClock
from ticketing.errors import InvalidTicketError, NotFoundError
from ticketing.models import Agent, AuditEntry, Team, Ticket

T = TypeVar("T")


class TicketStore:
    """A simple dictionary-backed store with sequential integer ids.

    Ids start at 1 and are allocated independently per entity kind. The store
    performs no business validation; that lives in the service modules.
    """

    def __init__(self, clock: Clock | None = None) -> None:
        self.clock: Clock = clock or SystemClock()
        self._tickets: dict[int, Ticket] = {}
        self._agents: dict[int, Agent] = {}
        self._teams: dict[int, Team] = {}
        self._audit: dict[int, AuditEntry] = {}
        self._counters: dict[str, int] = {"ticket": 0, "agent": 0, "team": 0, "audit": 0}

    # -- id allocation -------------------------------------------------

    def next_id(self, kind: str) -> int:
        """Allocate the next sequential id for ``kind``."""
        if kind not in self._counters:
            raise ValueError(f"unknown entity kind: {kind!r}")
        self._counters[kind] += 1
        return self._counters[kind]

    # -- tickets -------------------------------------------------------

    def add_ticket(self, ticket: Ticket) -> Ticket:
        """Store a ticket; its id must not already be in use."""
        self._insert(self._tickets, ticket.id, ticket, "ticket")
        return ticket

    def get_ticket(self, ticket_id: int) -> Ticket:
        """Return a ticket or raise :class:`NotFoundError`."""
        return self._fetch(self._tickets, ticket_id, "ticket")

    def list_tickets(self, predicate: Callable[[Ticket], bool] | None = None) -> list[Ticket]:
        """Return tickets ordered by id, optionally filtered."""
        return self._filter(self._tickets.values(), predicate)

    # -- agents --------------------------------------------------------

    def add_agent(self, agent: Agent) -> Agent:
        """Store an agent; its id must not already be in use."""
        self._insert(self._agents, agent.id, agent, "agent")
        return agent

    def get_agent(self, agent_id: int) -> Agent:
        """Return an agent or raise :class:`NotFoundError`."""
        return self._fetch(self._agents, agent_id, "agent")

    def list_agents(self, predicate: Callable[[Agent], bool] | None = None) -> list[Agent]:
        """Return agents ordered by id, optionally filtered."""
        return self._filter(self._agents.values(), predicate)

    # -- teams ---------------------------------------------------------

    def add_team(self, team: Team) -> Team:
        """Store a team; its id must not already be in use."""
        self._insert(self._teams, team.id, team, "team")
        return team

    def get_team(self, team_id: int) -> Team:
        """Return a team or raise :class:`NotFoundError`."""
        return self._fetch(self._teams, team_id, "team")

    def list_teams(self, predicate: Callable[[Team], bool] | None = None) -> list[Team]:
        """Return teams ordered by id, optionally filtered."""
        return self._filter(self._teams.values(), predicate)

    # -- audit ---------------------------------------------------------

    def add_audit_entry(self, entry: AuditEntry) -> AuditEntry:
        """Store an audit entry; its id must not already be in use."""
        self._insert(self._audit, entry.id, entry, "audit entry")
        return entry

    def list_audit_entries(
        self, predicate: Callable[[AuditEntry], bool] | None = None
    ) -> list[AuditEntry]:
        """Return audit entries ordered by id, optionally filtered."""
        return self._filter(self._audit.values(), predicate)

    # -- helpers -------------------------------------------------------

    @staticmethod
    def _insert(table: dict[int, T], entity_id: int, entity: T, kind: str) -> None:
        if entity_id in table:
            raise InvalidTicketError(f"{kind} id {entity_id} already exists")
        table[entity_id] = entity

    @staticmethod
    def _fetch(table: dict[int, T], entity_id: int, kind: str) -> T:
        try:
            return table[entity_id]
        except KeyError:
            raise NotFoundError(kind, entity_id) from None

    @staticmethod
    def _filter(items: Iterable[T], predicate: Callable[[T], bool] | None) -> list[T]:
        result = list(items)
        if predicate is not None:
            result = [item for item in result if predicate(item)]
        return sorted(result, key=lambda item: item.id)  # type: ignore[attr-defined]
