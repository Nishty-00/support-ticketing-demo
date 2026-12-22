# Support Ticketing Demo

A small, dependency-free support ticketing system written in Python 3.11+.
Everything lives in memory, which keeps the code easy to read and test.

## Features

- Tickets with priorities (`low`, `normal`, `high`, `urgent`) and a status
  workflow (`open`, `in_progress`, `waiting`, `resolved`, `closed`).
- Teams, agents and team leads.
- First-response SLA tracking: urgent 1h, high 4h, normal 24h, low 72h.
- An audit trail of every change made to a ticket.
- Read-only reports: open tickets by priority, SLA breaches, agent workload.
- Notification message builders (delivery is left to the caller).

## Layout

| Module | Purpose |
| --- | --- |
| `ticketing/models.py` | Dataclasses and enums |
| `ticketing/errors.py` | Exception hierarchy |
| `ticketing/store.py` | In-memory `TicketStore` |
| `ticketing/clock.py` | `Clock` protocol, `SystemClock`, `FixedClock` |
| `ticketing/sla.py` | SLA deadlines and breach checks |
| `ticketing/tickets.py` | Create, assign, respond, change status, close |
| `ticketing/audit.py` | `log_action` and `audit_trail` |
| `ticketing/teams.py` | Team and agent registration |
| `ticketing/reports.py` | Reporting queries |
| `ticketing/notifications.py` | Message builders |
| `ticketing/escalation.py` | Automatic escalation of overdue high/urgent tickets |
| `ticketing/tags.py` | Tag validation, `add_tag`, `remove_tag`, `tickets_by_tag` |

## Escalation

`escalate_overdue_tickets(store, clock)` finds high and urgent tickets that
are past their first-response deadline with no response, assigns each to the
lead of its team, sets `escalated_at`, and records an `escalated` audit entry
with the reason `SLA breached`. A ticket is only ever escalated once, so the
function can safely run on a schedule.

## Tags

Tags are lowercase labels of 2–32 characters made of letters, digits and
single hyphens, starting with a letter. `escalated`, `system` and `sla` are
reserved. A ticket can have up to 10 tags. `reports.tag_usage` summarises
how often each tag is used.

All time-dependent functions accept a `Clock`, so tests use `FixedClock`
to control time precisely.

## Usage

```bash
python -m ticketing
```

## Running tests

```bash
python -m venv .venv
source .venv/bin/activate
pip install pytest
pytest
```
