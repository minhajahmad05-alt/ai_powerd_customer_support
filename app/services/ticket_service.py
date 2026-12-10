from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.ticket import Ticket
from app.schemas.ticket import TicketCreate, TicketUpdate


def create_ticket(db: Session, data: TicketCreate) -> Ticket | None:
    """Return None if the customer does not exist (router answers 404)."""
    if db.get(Customer, data.customer_id) is None:
        return None
    ticket = Ticket(**data.model_dump())
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


def get_ticket(db: Session, ticket_id: int) -> Ticket | None:
    return db.get(Ticket, ticket_id)


def list_tickets(
    db: Session,
    customer_id: int | None = None,
    status: str | None = None,
    priority: str | None = None,
    category: str | None = None,
    skip: int = 0,
    limit: int = 100,
) -> list[Ticket]:
    stmt = select(Ticket)
    if customer_id is not None:
        stmt = stmt.where(Ticket.customer_id == customer_id)
    if status is not None:
        stmt = stmt.where(Ticket.status == status)
    if priority is not None:
        stmt = stmt.where(Ticket.priority == priority)
    if category is not None:
        stmt = stmt.where(Ticket.category == category)

    stmt = (
        stmt.order_by(Ticket.created_at.desc(), Ticket.id.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def update_ticket(
    db: Session, ticket_id: int, data: TicketUpdate
) -> Ticket | None:
    ticket = get_ticket(db, ticket_id)
    if ticket is None:
        return None

    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    for field, value in changes.items():
        setattr(ticket, field, value)

    db.commit()
    db.refresh(ticket)
    return ticket