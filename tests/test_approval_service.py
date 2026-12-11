import pytest
from sqlalchemy import select

from app.models import TicketReply
from app.schemas.copilot import ApproveRequest
from app.services import approval_service


@pytest.fixture()
def ticket(make_customer, make_ticket):
    return make_ticket(make_customer())


def _replies(db, ticket_id):
    return list(db.scalars(select(TicketReply).where(TicketReply.ticket_id == ticket_id)))


def _approve(db, ticket, **fields):
    return approval_service.approve_reply(db, ticket.id, ApproveRequest(**{"final_reply": "ok", **fields}))


def test_approval_records_the_reply_and_updates_the_ticket(db, ticket, memory):
    result = _approve(
        db, ticket,
        final_reply="  Hello there.  ", ai_draft="Hello there.", new_status="resolved", approved_by="dana",
    )

    assert result.status == "resolved"
    assert result.ticket_id == ticket.id
    db.refresh(ticket)
    assert ticket.status == "resolved"
    [reply] = _replies(db, ticket.id)
    assert reply.body == "Hello there."
    assert reply.approved_by == "dana"
    assert reply.ai_drafted is True


def test_status_defaults_to_pending(db, ticket, memory):
    assert _approve(db, ticket).status == "pending"


@pytest.mark.parametrize(
    "ai_draft, final, edited, ai_drafted",
    [
        ("Original draft", "Original draft", False, True),
        ("Original draft", "  Original draft  ", False, True),
        ("Original draft", "Changed by the agent", True, True),
        (None, "Written from scratch", False, False),
    ],
)
def test_edited_flag(db, ticket, memory, ai_draft, final, edited, ai_drafted):
    result = _approve(db, ticket, final_reply=final, ai_draft=ai_draft)

    assert result.edited is edited
    [reply] = _replies(db, ticket.id)
    assert reply.edited is edited
    assert reply.ai_drafted is ai_drafted


def test_missing_ticket_returns_none_and_stores_nothing(db, memory):
    result = approval_service.approve_reply(db, 9999, ApproveRequest(final_reply="x"))

    assert result is None
    assert list(db.scalars(select(TicketReply))) == []


# ---------------------------------------------------------------- memory note handling
def test_new_note_is_saved_exactly_as_written(db, ticket, memory):
    result = _approve(db, ticket, memory_note="Prefers phone calls for urgent issues.")

    assert result.memory_status == "saved"
    assert result.memory_saved is True
    # infer=False: stored verbatim, no LLM rewriting
    assert memory.writes == [(ticket.customer_id, "Prefers phone calls for urgent issues.", False)]


def test_similar_memory_is_skipped_at_the_threshold(db, ticket, memory):
    memory.hits = [{"id": "m1", "memory": "Prefers email.", "score": approval_service.DUPLICATE_SCORE}]

    result = _approve(db, ticket, memory_note="Customer prefers email.")

    assert result.memory_status == "skipped_duplicate"
    assert result.memory_saved is False
    assert memory.writes == []


def test_note_just_below_the_threshold_is_saved(db, ticket, memory):
    memory.hits = [{"id": "m1", "memory": "Other fact.", "score": approval_service.DUPLICATE_SCORE - 0.01}]

    assert _approve(db, ticket, memory_note="A new fact.").memory_status == "saved"


def test_missing_score_is_not_treated_as_a_duplicate(db, ticket, memory):
    memory.hits = [{"id": "m1", "memory": "Other fact.", "score": None}]

    assert _approve(db, ticket, memory_note="A new fact.").memory_status == "saved"


def test_note_is_saved_when_nothing_similar_exists(db, ticket, memory):
    memory.hits = []

    assert _approve(db, ticket, memory_note="A new fact.").memory_status == "saved"


@pytest.mark.parametrize("note", [None, "", "   "])
def test_blank_note_does_nothing(db, ticket, memory, note):
    result = _approve(db, ticket, memory_note=note)

    assert result.memory_status == "none"
    assert result.memory_saved is False
    assert memory.recall_calls == 0
    assert memory.writes == []


@pytest.mark.parametrize(
    "note",
    [
        "Card 4111 1111 1111 1111 on file",
        "Pays with 4111-1111-1111-1111",
        "Account 1234567890123",
    ],
)
def test_card_like_notes_are_never_saved(db, ticket, memory, note):
    result = _approve(db, ticket, memory_note=note, new_status="resolved")

    assert result.memory_status == "blocked_sensitive"
    assert result.memory_saved is False
    assert memory.recall_calls == 0  # blocked before any lookup
    assert memory.writes == []
    assert result.status == "resolved"  # the approval itself still went through


def test_short_numbers_are_not_blocked(db, ticket, memory):
    assert _approve(db, ticket, memory_note="Prefers email. Reference ticket 4412.").memory_status == "saved"


@pytest.mark.parametrize("broken", ["recall_error", "write_error"])
def test_memory_outage_never_fails_the_approval(db, ticket, memory, broken):
    setattr(memory, broken, RuntimeError("qdrant is down"))

    result = _approve(db, ticket, memory_note="A new fact.", new_status="resolved")

    assert result.memory_status == "failed"
    assert result.memory_saved is False
    assert result.status == "resolved"
    assert len(_replies(db, ticket.id)) == 1
