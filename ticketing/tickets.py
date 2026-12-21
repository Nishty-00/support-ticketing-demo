"""Ticket lifecycle operations: creation, assignment, responses and status."""

from __future__ import annotations

from collections.abc import Iterable

from ticketing.audit import log_action
from ticketing.clock import Clock
from ticketing.errors import AccessDeniedError, InvalidTicketError, InvalidTransitionError
from ticketing.models import Priority, Status, Ticket
from ticketing.store import TicketStore
from ticketing.tags import validate_tags

MAX_TITLE_LENGTH = 200
MAX_DESCRIPTION_LENGTH = 5000

ALLOWED_TRANSITIONS: dict[Status, frozenset[Status]] = {
    Status.OPEN: frozenset({Status.IN_PROGRESS, Status.WAITING, Status.RESOLVED, Status.CLOSED}),
    Status.IN_PROGRESS: frozenset({Status.OPEN, Status.WAITING, Status.RESOLVED}),
    Status.WAITING: frozenset({Status.IN_PROGRESS, Status.RESOLVED}),
    Status.RESOLVED: frozenset({Status.OPEN, Status.CLOSED}),
    Status.CLOSED: frozenset(),
}


def create_ticket(
    store: TicketStore,
    clock: Clock,
    *,
    title: str,
    description: str,
    team_id: int,
    priority: Priority | str = Priority.NORMAL,
    tags: Iterable[str] = (),
    actor_id: int | None = None,
) -> Ticket:
    """Validate input and open a new ticket for ``team_id``."""
    clean_title = title.strip()
    clean_description = description.strip()
    if not clean_title:
        raise InvalidTicketError("title must not be empty")
    if len(clean_title) > MAX_TITLE_LENGTH:
        raise InvalidTicketError(f"title must be at most {MAX_TITLE_LENGTH} characters")
    if not clean_description:
        raise InvalidTicketError("description must not be empty")
    if len(clean_description) > MAX_DESCRIPTION_LENGTH:
        raise InvalidTicketError(
            f"description must be at most {MAX_DESCRIPTION_LENGTH} characters"
        )
    try:
        parsed_priority = Priority(priority)
    except ValueError:
        raise InvalidTicketError(f"unknown priority: {priority!r}") from None
    clean_tags = validate_tags(tags)
    store.get_team(team_id)

    ticket = store.add_ticket(
        Ticket(
            id=store.next_id("ticket"),
            title=clean_title,
            description=clean_description,
            priority=parsed_priority,
            status=Status.OPEN,
            team_id=team_id,
            created_at=clock.now(),
            tags=clean_tags,
        )
    )
    log_action(store, ticket.id, "created", actor_id=actor_id, clock=clock)
    return ticket


def assign_ticket(
    store: TicketStore,
    clock: Clock,
    ticket_id: int,
    agent_id: int,
    actor_id: int | None = None,
) -> Ticket:
    """Assign ``ticket_id`` to ``agent_id``; the agent must be in the ticket's team."""
    ticket = store.get_ticket(ticket_id)
    agent = store.get_agent(agent_id)
    if not ticket.is_active:
        raise InvalidTicketError(f"cannot assign a {ticket.status.value} ticket")
    if agent.team_id != ticket.team_id:
        raise AccessDeniedError(
            f"agent {agent.id} is not a member of team {ticket.team_id}"
        )
    previous = ticket.assignee_id
    ticket.assignee_id = agent.id
    reason = None if previous is None else f"reassigned from agent {previous}"
    log_action(store, ticket.id, "assigned", actor_id=actor_id, reason=reason, clock=clock)
    return ticket


def record_first_response(
    store: TicketStore, clock: Clock, ticket_id: int, agent_id: int
) -> Ticket:
    """Record the first agent response; later responses leave the timestamp unchanged."""
    ticket = store.get_ticket(ticket_id)
    agent = store.get_agent(agent_id)
    if agent.team_id != ticket.team_id:
        raise AccessDeniedError(
            f"agent {agent.id} is not a member of team {ticket.team_id}"
        )
    if ticket.first_response_at is not None:
        return ticket
    ticket.first_response_at = clock.now()
    if ticket.status is Status.OPEN:
        ticket.status = Status.IN_PROGRESS
    log_action(store, ticket.id, "first_response", actor_id=agent.id, clock=clock)
    return ticket


def can_transition(current: Status, new: Status) -> bool:
    """True if the workflow allows moving from ``current`` to ``new``."""
    return new in ALLOWED_TRANSITIONS[current]


def change_status(
    store: TicketStore,
    clock: Clock,
    ticket_id: int,
    new_status: Status | str,
    actor_id: int | None = None,
    reason: str | None = None,
) -> Ticket:
    """Move a ticket to ``new_status`` if the transition is allowed."""
    ticket = store.get_ticket(ticket_id)
    try:
        target = Status(new_status)
    except ValueError:
        raise InvalidTicketError(f"unknown status: {new_status!r}") from None
    if not can_transition(ticket.status, target):
        raise InvalidTransitionError(ticket.status.value, target.value)
    previous = ticket.status
    ticket.status = target
    log_action(
        store,
        ticket.id,
        f"status:{previous.value}->{target.value}",
        actor_id=actor_id,
        reason=reason,
        clock=clock,
    )
    return ticket


def close_ticket(
    store: TicketStore,
    clock: Clock,
    ticket_id: int,
    actor_id: int | None = None,
    reason: str | None = None,
) -> Ticket:
    """Close a ticket. Only open or resolved tickets can be closed."""
    return change_status(store, clock, ticket_id, Status.CLOSED, actor_id=actor_id, reason=reason)
