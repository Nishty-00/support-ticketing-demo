"""Domain models for the support ticketing system.

All models are plain dataclasses so they are cheap to construct in tests and
easy to inspect. Enumerations use ``str`` mixins so values serialise cleanly.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class Priority(str, Enum):
    """Ticket priority, ordered from least to most important."""

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"

    @property
    def rank(self) -> int:
        """Numeric rank used for sorting (higher is more important)."""
        return _PRIORITY_RANK[self]


_PRIORITY_RANK: dict[Priority, int] = {
    Priority.LOW: 0,
    Priority.NORMAL: 1,
    Priority.HIGH: 2,
    Priority.URGENT: 3,
}


class Status(str, Enum):
    """Lifecycle status of a ticket."""

    OPEN = "open"
    IN_PROGRESS = "in_progress"
    WAITING = "waiting"
    RESOLVED = "resolved"
    CLOSED = "closed"

    @property
    def is_active(self) -> bool:
        """True while the ticket still needs work from the support team."""
        return self in (Status.OPEN, Status.IN_PROGRESS, Status.WAITING)


class Role(str, Enum):
    """Role of a support agent within their team."""

    AGENT = "agent"
    LEAD = "lead"


@dataclass
class Ticket:
    """A customer support request."""

    id: int
    title: str
    description: str
    priority: Priority
    status: Status
    team_id: int
    created_at: datetime
    assignee_id: int | None = None
    first_response_at: datetime | None = None
    escalated_at: datetime | None = None
    tags: list[str] = field(default_factory=list)

    @property
    def is_active(self) -> bool:
        """True while the ticket is open, in progress or waiting."""
        return self.status.is_active

    @property
    def has_first_response(self) -> bool:
        """True once an agent has responded to the customer."""
        return self.first_response_at is not None


@dataclass
class Agent:
    """A support agent who belongs to exactly one team."""

    id: int
    name: str
    email: str
    team_id: int
    role: Role = Role.AGENT

    @property
    def is_lead(self) -> bool:
        """True if the agent holds the lead role."""
        return self.role is Role.LEAD


@dataclass
class Team:
    """A group of agents that owns a queue of tickets."""

    id: int
    name: str
    lead_id: int | None = None


@dataclass(frozen=True)
class AuditEntry:
    """An immutable record of something that happened to a ticket."""

    id: int
    ticket_id: int
    actor_id: int | None
    action: str
    reason: str | None
    at: datetime
