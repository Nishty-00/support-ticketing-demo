"""Exception hierarchy for the ticketing package.

Every error raised deliberately by this package derives from
:class:`TicketError`, so callers can catch a single base class.
"""

from __future__ import annotations


class TicketError(Exception):
    """Base class for all ticketing errors."""


class NotFoundError(TicketError):
    """Raised when a ticket, agent or team does not exist."""

    def __init__(self, kind: str, entity_id: int) -> None:
        super().__init__(f"{kind} {entity_id} not found")
        self.kind = kind
        self.entity_id = entity_id


class InvalidTicketError(TicketError):
    """Raised when input data or a requested change is invalid."""


class InvalidTransitionError(InvalidTicketError):
    """Raised when a status change is not allowed by the workflow."""

    def __init__(self, current: str, requested: str) -> None:
        super().__init__(f"cannot move ticket from {current!r} to {requested!r}")
        self.current = current
        self.requested = requested


class AccessDeniedError(TicketError):
    """Raised when an actor is not permitted to perform an operation."""
