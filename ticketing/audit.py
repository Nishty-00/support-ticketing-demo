"""Audit trail recording for ticket changes."""

from __future__ import annotations

from ticketing.clock import Clock
from ticketing.models import AuditEntry
from ticketing.store import TicketStore


def log_action(
    store: TicketStore,
    ticket_id: int,
    action: str,
    actor_id: int | None = None,
    reason: str | None = None,
    *,
    clock: Clock | None = None,
) -> AuditEntry:
    """Append an audit entry for ``ticket_id`` and return it.

    ``actor_id`` is ``None`` for actions performed by the system. The entry
    is timestamped with ``clock`` if given, otherwise with the store's clock.
    """
    store.get_ticket(ticket_id)
    if not action or not action.strip():
        raise ValueError("audit action must be a non-empty string")
    entry = AuditEntry(
        id=store.next_id("audit"),
        ticket_id=ticket_id,
        actor_id=actor_id,
        action=action.strip(),
        reason=reason,
        at=(clock or store.clock).now(),
    )
    return store.add_audit_entry(entry)


def audit_trail(store: TicketStore, ticket_id: int) -> list[AuditEntry]:
    """Return every audit entry for ``ticket_id`` in the order recorded."""
    store.get_ticket(ticket_id)
    return store.list_audit_entries(lambda entry: entry.ticket_id == ticket_id)
