import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.copilot import ApproveRequest, ApproveResponse, DraftResponse
from app.services import approval_service, copilot_draft

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/tickets", tags=["copilot"])


@router.post("/{ticket_id}/draft", response_model=DraftResponse)
def draft_reply(ticket_id: int, db: Session = Depends(get_db)):
    try:
        draft = copilot_draft.generate_draft(db, ticket_id)
    except Exception as exc:
        logger.exception("draft generation failed for ticket %s", ticket_id)
        raise HTTPException(status_code=502, detail="Draft generation failed") from exc
    if draft is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return draft


@router.post("/{ticket_id}/approve", response_model=ApproveResponse, status_code=201)
def approve_reply(ticket_id: int, data: ApproveRequest, db: Session = Depends(get_db)):
    result = approval_service.approve_reply(db, ticket_id, data)
    if result is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return result
