"""First-response SLA policy: target hours per ticket priority."""

from __future__ import annotations

from ticketing.models import Priority

SLA_HOURS: dict[Priority, int] = {
    Priority.URGENT: 1,
    Priority.HIGH: 4,
    Priority.NORMAL: 24,
    Priority.LOW: 72,
}
