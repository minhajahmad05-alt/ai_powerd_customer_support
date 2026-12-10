from fastapi import APIRouter, Depends, HTTPException,Query
from sqlalchemy.orm import Session


from app.api.deps import get_db
from app.schemas.ticket import (
    CategoryType,
    PriorityType,
    StatusType,
    TicketCreate,
    TicketRead,
    TicketUpdate,
)
from app.services import ticket_service

skip: int = Query(0, ge=0),
limit: int = Query(100, ge=1, le=500),

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.post("", response_model=TicketRead, status_code=201)
def create_ticket(data: TicketCreate, db: Session = Depends(get_db)):
    ticket = ticket_service.create_ticket(db, data)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return ticket


@router.get("", response_model=list[TicketRead])
def list_tickets(
    customer_id: int | None = None,
    status: StatusType | None = None,
    priority: PriorityType | None = None,
    category: CategoryType | None = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    return ticket_service.list_tickets(
        db,
        customer_id=customer_id,
        status=status,
        priority=priority,
        category=category,
        skip=skip,
        limit=limit,
    )


@router.get("/{ticket_id}", response_model=TicketRead)
def get_ticket(ticket_id: int, db: Session = Depends(get_db)):
    ticket = ticket_service.get_ticket(db, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


@router.patch("/{ticket_id}", response_model=TicketRead)
def update_ticket(
    ticket_id: int,
    data: TicketUpdate,
    db: Session = Depends(get_db),
):
    ticket = ticket_service.update_ticket(db, ticket_id, data)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket