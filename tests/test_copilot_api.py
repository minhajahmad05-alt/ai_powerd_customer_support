import pytest

from app.schemas.copilot import DraftContext, DraftResponse


@pytest.fixture()
def ticket(make_customer, make_ticket):
    return make_ticket(make_customer())


def _fake_response(ticket_id, llm_draft):
    return DraftResponse(
        **llm_draft.model_dump(),
        ticket_id=ticket_id,
        tools_called=["get_billing_history"],
        warnings=[],
        context=DraftContext(),
    )


# ---------------------------------------------------------------- POST /tickets/{id}/draft
def test_draft_endpoint_returns_the_structured_draft(client, ticket, make_llm_draft, monkeypatch):
    monkeypatch.setattr(
        "app.services.copilot_draft.generate_draft",
        lambda db, ticket_id: _fake_response(ticket_id, make_llm_draft(draft_reply="Hi Dana")),
    )

    r = client.post(f"/tickets/{ticket.id}/draft")

    assert r.status_code == 200
    body = r.json()
    assert body["draft_reply"] == "Hi Dana"
    assert body["ticket_id"] == ticket.id
    for key in ("approvals_needed", "escalate", "possible_manipulation", "customer_at_risk", "confidence", "context"):
        assert key in body


def test_draft_endpoint_404_for_unknown_ticket(client, monkeypatch):
    monkeypatch.setattr("app.services.copilot_draft.generate_draft", lambda db, ticket_id: None)

    assert client.post("/tickets/9999/draft").status_code == 404


def test_draft_endpoint_502_when_generation_fails(client, ticket, monkeypatch):
    def boom(db, ticket_id):
        raise RuntimeError("openai is down")

    monkeypatch.setattr("app.services.copilot_draft.generate_draft", boom)

    r = client.post(f"/tickets/{ticket.id}/draft")

    assert r.status_code == 502
    assert r.json()["detail"] == "Draft generation failed"


# ---------------------------------------------------------------- POST /tickets/{id}/approve
def test_approve_records_the_reply_and_saves_the_note(client, ticket, memory):
    r = client.post(
        f"/tickets/{ticket.id}/approve",
        json={
            "final_reply": "Hello",
            "ai_draft": "Hello",
            "memory_note": "Prefers email.",
            "new_status": "resolved",
            "approved_by": "dana",
        },
    )

    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "resolved"
    assert body["edited"] is False
    assert body["memory_status"] == "saved" and body["memory_saved"] is True
    assert client.get(f"/tickets/{ticket.id}").json()["status"] == "resolved"
    assert memory.writes == [(ticket.customer_id, "Prefers email.", False)]


def test_approve_without_a_note_never_touches_memory(client, ticket, memory):
    r = client.post(f"/tickets/{ticket.id}/approve", json={"final_reply": "Hello"})

    assert r.status_code == 201
    assert r.json()["memory_status"] == "none"
    assert memory.recall_calls == 0 and memory.writes == []


def test_a_memory_outage_does_not_fail_the_approval(client, ticket, memory):
    memory.write_error = RuntimeError("qdrant is down")

    r = client.post(f"/tickets/{ticket.id}/approve", json={"final_reply": "Hello", "memory_note": "A fact."})

    assert r.status_code == 201
    assert r.json()["memory_status"] == "failed"


def test_approve_404_for_unknown_ticket(client, memory):
    assert client.post("/tickets/9999/approve", json={"final_reply": "x"}).status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"final_reply": ""},
        {"final_reply": "x", "new_status": "done"},
        {"final_reply": "x", "memory_note": "y" * 301},
    ],
)
def test_approve_rejects_invalid_requests(client, ticket, memory, payload):
    assert client.post(f"/tickets/{ticket.id}/approve", json=payload).status_code == 422
