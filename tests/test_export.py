import csv
import io

from ticketing.export import CSV_COLUMNS, export_tickets_csv, ticket_to_row
from ticketing.tickets import assign_ticket, create_ticket, record_first_response


def parse(text: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(text)))


def test_empty_export_has_only_header():
    assert export_tickets_csv([]) == ",".join(CSV_COLUMNS) + "\n"


def test_export_rows_in_given_order(store, clock, org):
    first = create_ticket(
        store, clock, title="First", description="d", team_id=org.support.id, tags=["b", "a"]
    )
    second = create_ticket(
        store, clock, title="Second", description="d", team_id=org.billing.id, priority="high"
    )
    rows = parse(export_tickets_csv([second, first]))
    assert [r["title"] for r in rows] == ["Second", "First"]
    assert rows[0]["priority"] == "high"
    assert rows[1]["tags"] == "a;b"


def test_optional_fields_render_empty_until_set(store, clock, org):
    ticket = create_ticket(
        store, clock, title="Help", description="d", team_id=org.support.id
    )
    row = ticket_to_row(ticket)
    assert row["assignee_id"] == ""
    assert row["first_response_at"] == ""
    assert row["escalated_at"] == ""

    assign_ticket(store, clock, ticket.id, org.agent.id)
    clock.advance(minutes=15)
    record_first_response(store, clock, ticket.id, org.agent.id)
    row = ticket_to_row(ticket)
    assert row["assignee_id"] == str(org.agent.id)
    assert row["first_response_at"] == "2026-03-02T09:15:00+00:00"
    assert row["status"] == "in_progress"


def test_values_with_commas_and_quotes_are_escaped(store, clock, org):
    ticket = create_ticket(
        store, clock, title='Error "E42", retry fails', description="d",
        team_id=org.support.id,
    )
    text = export_tickets_csv([ticket])
    assert '"Error ""E42"", retry fails"' in text
    assert parse(text)[0]["title"] == 'Error "E42", retry fails'
