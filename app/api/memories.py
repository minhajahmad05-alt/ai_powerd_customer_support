from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.memory import MemoryCreate, MemoryEvent, MemoryHit
from app.services import customer_service, memory_service

router = APIRouter(prefix="/customers/{customer_id}/memories", tags=["memory"])


def _require_customer(db: Session, customer_id: int) -> None:
    if customer_service.get_customer(db, customer_id) is None:
        raise HTTPException(status_code=404, detail="Customer not found")


@router.post("", response_model=list[MemoryEvent], status_code=201)
def add_memory(customer_id: int, data: MemoryCreate, db: Session = Depends(get_db)):
    _require_customer(db, customer_id)
    try:
        return memory_service.remember(customer_id, data.text, infer=data.infer)
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Memory service unavailable") from exc


@router.get("/search", response_model=list[MemoryHit])
def search_memories(
    customer_id: int,
    q: str = Query(..., min_length=2),
    k: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
):
    _require_customer(db, customer_id)
    try:
        return memory_service.recall(customer_id, q, k=k)
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Memory service unavailable") from exc