import logging
import re

from sqlalchemy.orm import Session

from app.models import TicketReply
from app.schemas.copilot import ApproveRequest, ApproveResponse
from app.services import memory_service, ticket_service

logger = logging.getLogger(__name__)

# Keep card-like and long numeric strings out of long-term memory
SENSITIVE = re.compile(r"\d[\d \-]{11,}\d")


def approve_reply(db: Session, ticket_id: int, data: ApproveRequest) -> ApproveResponse | None:
    """Record the approved reply and update the ticket (the source of truth first),
    then save the optional memory note as a best-effort step."""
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

    memory_saved = False
    note = (data.memory_note or "").strip()
    if note and not SENSITIVE.search(note):
        try:
            # infer=False: store exactly what the agent approved, no LLM rewriting
            memory_service.remember(ticket.customer_id, note, infer=False)
            memory_saved = True
        except Exception:
            logger.exception("memory write failed for ticket %s", ticket_id)

    return ApproveResponse(
        reply_id=reply.id,
        ticket_id=ticket_id,
        status=ticket.status,
        edited=edited,
        memory_saved=memory_saved,
    )
