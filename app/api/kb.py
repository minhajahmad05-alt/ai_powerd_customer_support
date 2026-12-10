from fastapi import APIRouter, HTTPException, Query

from app.schemas.kb import KBCategory, KBHit
from app.services import kb_service

router = APIRouter(prefix="/kb", tags=["knowledge base"])


@router.get("/search", response_model=list[KBHit])
def search_kb(
    q: str = Query(..., min_length=2),
    k: int = Query(4, ge=1, le=10),
    category: KBCategory | None = None,
):
    try:
        return kb_service.search_kb(q, k=k, category=category)
    except Exception as exc:  # embedding or vector-store outage
        raise HTTPException(status_code=502, detail="Knowledge base unavailable") from exc