import pytest

from ticketing.audit import audit_trail
from ticketing.errors import InvalidTicketError, NotFoundError
from ticketing.tags import (
    MAX_TAG_LENGTH,
    MAX_TAGS_PER_TICKET,
    add_tag,
    normalize_tag,
    remove_tag,
    tickets_by_tag,
    validate_tag,
    validate_tags,
)
from ticketing.tickets import close_ticket, create_ticket


@pytest.fixture
def ticket(store, clock, org):
    return create_ticket(
        store, clock, title="Refund", description="Refund request", team_id=org.billing.id
    )


# -- validation --------------------------------------------------------


@pytest.mark.parametrize(
    "raw, expected",
    [("billing", "billing"), ("  VIP-Customer ", "vip-customer"), ("p1", "p1"), ("a" * 32, "a" * 32)],
)
def test_valid_tags_are_normalised(raw, expected):
    assert validate_tag(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "a",
        "a" * (MAX_TAG_LENGTH + 1),
        "1st-line",
        "has space",
        "under_score",
        "double--hyphen",
        "trailing-",
        "-leading",
        "émoji",
    ],
)
def test_invalid_tags_are_rejected(raw):
    with pytest.raises(InvalidTicketError):
        validate_tag(raw)


@pytest.mark.parametrize("reserved", ["escalated", "SYSTEM", " sla "])
def test_reserved_tags_are_rejected(reserved):
    with pytest.raises(InvalidTicketError, match="reserved"):
        validate_tag(reserved)


def test_normalize_tag_does_not_validate():
    assert normalize_tag("  Bad Tag ") == "bad tag"


def test_validate_tags_dedupes_sorts_and_drops_blanks():
    assert validate_tags(["vip", "Billing", "VIP", "  ", ""]) == ["billing", "vip"]


def test_validate_tags_enforces_limit():
    tags = [f"tag{i}" for i in range(MAX_TAGS_PER_TICKET + 1)]
    with pytest.raises(InvalidTicketError):
        validate_tags(tags)
    assert len(validate_tags(tags[:-1])) == MAX_TAGS_PER_TICKET


def test_create_ticket_validates_tags(store, clock, org):
    with pytest.raises(InvalidTicketError):
        create_ticket(
            store, clock, title="x", description="y", team_id=org.support.id, tags=["bad tag"]
        )
    assert store.list_tickets() == []


# -- add / remove ------------------------------------------------------


def test_add_tag(store, clock, org, ticket):
    add_tag(store, clock, ticket.id, "Refund", actor_id=org.billing_agent.id)
    add_tag(store, clock, ticket.id, "card")
    assert ticket.tags == ["card", "refund"]
    entry = audit_trail(store, ticket.id)[-2]
    assert (entry.action, entry.reason, entry.actor_id) == (
        "tag_added", "refund", org.billing_agent.id,
    )


def test_add_existing_tag_is_noop(store, clock, ticket):
    add_tag(store, clock, ticket.id, "refund")
    before = len(audit_trail(store, ticket.id))
    add_tag(store, clock, ticket.id, "REFUND")
    assert ticket.tags == ["refund"]
    assert len(audit_trail(store, ticket.id)) == before


def test_add_tag_rejects_invalid_and_over_limit(store, clock, ticket):
    with pytest.raises(InvalidTicketError):
        add_tag(store, clock, ticket.id, "no spaces")
    for i in range(MAX_TAGS_PER_TICKET):
        add_tag(store, clock, ticket.id, f"tag{i}")
    with pytest.raises(InvalidTicketError):
        add_tag(store, clock, ticket.id, "one-more")
    assert len(ticket.tags) == MAX_TAGS_PER_TICKET


def test_add_tag_unknown_ticket(store, clock):
    with pytest.raises(NotFoundError):
        add_tag(store, clock, 404, "billing")


def test_remove_tag(store, clock, ticket):
    add_tag(store, clock, ticket.id, "refund")
    add_tag(store, clock, ticket.id, "card")
    remove_tag(store, clock, ticket.id, " Refund ")
    assert ticket.tags == ["card"]
    assert audit_trail(store, ticket.id)[-1].action == "tag_removed"


def test_remove_missing_tag_raises(store, clock, ticket):
    with pytest.raises(InvalidTicketError):
        remove_tag(store, clock, ticket.id, "refund")


# -- queries -----------------------------------------------------------


def test_tickets_by_tag(store, clock, org, ticket):
    other = create_ticket(
        store, clock, title="Refund 2", description="d", team_id=org.billing.id,
        tags=["refund"],
    )
    untagged = create_ticket(
        store, clock, title="Other", description="d", team_id=org.billing.id
    )
    add_tag(store, clock, ticket.id, "refund")
    assert tickets_by_tag(store, "REFUND") == [ticket, other]
    assert untagged not in tickets_by_tag(store, "refund")


def test_tickets_by_tag_excludes_inactive_by_default(store, clock, ticket):
    add_tag(store, clock, ticket.id, "refund")
    close_ticket(store, clock, ticket.id)
    assert tickets_by_tag(store, "refund") == []
    assert tickets_by_tag(store, "refund", include_inactive=True) == [ticket]
