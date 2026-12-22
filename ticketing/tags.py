"""Ticket tagging: validation rules and tag operations.

Tags are short lowercase labels such as ``billing`` or ``vip-customer``.

Rules:

* 2 to 32 characters after trimming and lowercasing.
* Letters, digits and single hyphens only; must start with a letter and
  must not end with a hyphen.
* Reserved words used internally by the system cannot be used as tags.
* A ticket can carry at most :data:`MAX_TAGS_PER_TICKET` tags.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from ticketing.audit import log_action
from ticketing.clock import Clock
from ticketing.errors import InvalidTicketError
from ticketing.models import Ticket
from ticketing.store import TicketStore

MIN_TAG_LENGTH = 2
MAX_TAG_LENGTH = 32
MAX_TAGS_PER_TICKET = 10
RESERVED_TAGS: frozenset[str] = frozenset({"escalated", "system", "sla"})

_TAG_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")


def normalize_tag(tag: str) -> str:
    """Trim and lowercase ``tag`` without validating it."""
    return tag.strip().lower()


def validate_tag(tag: str) -> str:
    """Return the normalised form of ``tag`` or raise :class:`InvalidTicketError`."""
    clean = normalize_tag(tag)
    if not MIN_TAG_LENGTH <= len(clean) <= MAX_TAG_LENGTH:
        raise InvalidTicketError(
            f"tag {tag!r} must be {MIN_TAG_LENGTH}-{MAX_TAG_LENGTH} characters long"
        )
    if not _TAG_RE.match(clean):
        raise InvalidTicketError(
            f"tag {tag!r} may only contain letters, digits and single hyphens "
            "and must start with a letter"
        )
    if clean in RESERVED_TAGS:
        raise InvalidTicketError(f"tag {clean!r} is reserved")
    return clean


def validate_tags(tags: Iterable[str]) -> list[str]:
    """Validate a collection of tags, dropping blanks and duplicates.

    Returns the tags sorted alphabetically.
    """
    clean = {validate_tag(tag) for tag in tags if normalize_tag(tag)}
    if len(clean) > MAX_TAGS_PER_TICKET:
        raise InvalidTicketError(f"a ticket can have at most {MAX_TAGS_PER_TICKET} tags")
    return sorted(clean)


def add_tag(
    store: TicketStore,
    clock: Clock,
    ticket_id: int,
    tag: str,
    actor_id: int | None = None,
) -> Ticket:
    """Add ``tag`` to a ticket. Adding a tag the ticket already has is a no-op."""
    ticket = store.get_ticket(ticket_id)
    clean = validate_tag(tag)
    if clean in ticket.tags:
        return ticket
    if len(ticket.tags) >= MAX_TAGS_PER_TICKET:
        raise InvalidTicketError(f"a ticket can have at most {MAX_TAGS_PER_TICKET} tags")
    ticket.tags = sorted([*ticket.tags, clean])
    log_action(store, ticket.id, "tag_added", actor_id=actor_id, reason=clean, clock=clock)
    return ticket


def remove_tag(
    store: TicketStore,
    clock: Clock,
    ticket_id: int,
    tag: str,
    actor_id: int | None = None,
) -> Ticket:
    """Remove ``tag`` from a ticket; raises if the ticket does not have it."""
    ticket = store.get_ticket(ticket_id)
    clean = normalize_tag(tag)
    if clean not in ticket.tags:
        raise InvalidTicketError(f"ticket {ticket.id} is not tagged {clean!r}")
    ticket.tags = [existing for existing in ticket.tags if existing != clean]
    log_action(store, ticket.id, "tag_removed", actor_id=actor_id, reason=clean, clock=clock)
    return ticket


def tickets_by_tag(
    store: TicketStore, tag: str, *, include_inactive: bool = False
) -> list[Ticket]:
    """Return tickets carrying ``tag``, ordered by id.

    Resolved and closed tickets are excluded unless ``include_inactive`` is set.
    """
    clean = normalize_tag(tag)
    return store.list_tickets(
        lambda t: clean in t.tags and (include_inactive or t.is_active)
    )
