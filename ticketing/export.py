"""CSV export of tickets."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable
from datetime import datetime

from ticketing.models import Ticket

CSV_COLUMNS: tuple[str, ...] = (
    "id",
    "title",
    "priority",
    "status",
    "team_id",
    "assignee_id",
    "created_at",
    "first_response_at",
    "escalated_at",
    "tags",
)

TAG_SEPARATOR = ";"


def _format_time(value: datetime | None) -> str:
    return "" if value is None else value.isoformat()


def ticket_to_row(ticket: Ticket) -> dict[str, str]:
    """Flatten ``ticket`` into a dict of strings keyed by :data:`CSV_COLUMNS`."""
    return {
        "id": str(ticket.id),
        "title": ticket.title,
        "priority": ticket.priority.value,
        "status": ticket.status.value,
        "team_id": str(ticket.team_id),
        "assignee_id": "" if ticket.assignee_id is None else str(ticket.assignee_id),
        "created_at": _format_time(ticket.created_at),
        "first_response_at": _format_time(ticket.first_response_at),
        "escalated_at": _format_time(ticket.escalated_at),
        "tags": TAG_SEPARATOR.join(ticket.tags),
    }


def export_tickets_csv(tickets: Iterable[Ticket]) -> str:
    """Render ``tickets`` as CSV text with a header row.

    Rows keep the order of ``tickets``. Empty optional fields are written as
    empty strings and tags are joined with ``;``.
    """
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_COLUMNS, lineterminator="\n")
    writer.writeheader()
    for ticket in tickets:
        writer.writerow(ticket_to_row(ticket))
    return buffer.getvalue()
