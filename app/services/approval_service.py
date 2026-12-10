import logging
import re

from sqlalchemy.orm import Session

from app.models import TicketReply
from app.schemas.copilot import ApproveRequest, ApproveResponse
from app.services import memory_service, ticket_service

logger = logging.getLogger(__name__)

# Keep card-like and long numeric strings out of long-term memory
SENSITIVE = re.compile(r"\d[\d \-]{11,}\d")
# A new note this similar to an existing memory is treated as a duplicate (tune with the probe below)
DUPLICATE_SCORE = 0.80


def _save_memory(customer_id: int, note: str) -> str:
    """Best-effort memory write. Returns none | saved | skipped_duplicate | blocked_sensitive | failed."""
    if not note:
        return "none"
    if SENSITIVE.search(note):
        return "blocked_sensitive"
    try:
        hits = memory_service.recall(customer_id, note, k=1)
        if hits and (hits[0]["score"] or 0) >= DUPLICATE_SCORE:
            return "skipped_duplicate"
        # infer=False: store exactly what the agent approved, no LLM rewriting
        memory_service.remember(customer_id, note, infer=False)
        return "saved"
    except Exception:
        logger.exception("memory write failed for customer %s", customer_id)
        return "failed"


def approve_reply(db: Session, ticket_id: int, data: ApproveRequest) -> ApproveResponse | None:
    """Record the approved reply and update the ticket (the source of truth) first,
    then handle the optional memory note as a best-effort step."""
    ticket = ticket_service.get_ticket(db, ticket_id)
    if ticket is None:
        return None

    edited = bool(data.ai_draft) and data.ai_draft.strip() != data.final_reply.strip()
    reply = TicketReply(
        ticket_id=ticket_id,
        body=data.final_reply.strip(),
        approved_by=data.approved_by,
        ai_drafted=bool(data.ai_draft),
        edited=edited,
    )
    db.add(reply)
    ticket.status = data.new_status
    db.commit()
    db.refresh(reply)
    db.refresh(ticket)

    memory_status = _save_memory(ticket.customer_id, (data.memory_note or "").strip())
    return ApproveResponse(
        reply_id=reply.id,
        ticket_id=ticket_id,
        status=ticket.status,
        edited=edited,
        memory_saved=memory_status == "saved",
        memory_status=memory_status,
    )
