from datetime import datetime, timezone

from sqlalchemy import func, select

from app.core.database import SessionLocal
from app.models import Order, Ticket
from app.services import billing_service, customer_service, ticket_service


def _as_utc(value: datetime) -> datetime:
    """SQLite returns naive datetimes; treat them as UTC."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def get_customer_profile(customer_id: int) -> dict:
    """Customer profile with the total number of tickets."""
    with SessionLocal() as db:
        customer = customer_service.get_customer(db, customer_id)
        if customer is None:
            return {"error": "Customer not found"}

        ticket_count = db.scalar(
            select(func.count()).select_from(Ticket).where(Ticket.customer_id == customer_id)
        )
        return {
            "name": customer.name,
            "email": customer.email,
            "plan": customer.plan,
            "member_since": customer.created_at.isoformat(),
            "ticket_count": ticket_count or 0,
        }


def get_order_status(customer_id: int, order_id: int) -> dict:
    """Order details, only when the order belongs to the requested customer."""
    with SessionLocal() as db:
        order = db.get(Order, order_id)
        if order is None or order.customer_id != customer_id:
            return {"error": "Order not found for this customer"}
        return {
            "order_id": order.id,
            "product": order.product,
            "amount": str(order.amount),
            "status": order.status,
            "date": order.ordered_at.isoformat(),
        }


def get_open_tickets(customer_id: int) -> dict:
    """Open and pending tickets, ten newest at most."""
    with SessionLocal() as db:
        tickets = [
            *ticket_service.list_tickets(db, customer_id=customer_id, status="open", limit=10),
            *ticket_service.list_tickets(db, customer_id=customer_id, status="pending", limit=10),
        ]
        tickets.sort(key=lambda t: _as_utc(t.created_at), reverse=True)
        tickets = tickets[:10]

        now = datetime.now(timezone.utc)
        return {
            "count": len(tickets),
            "tickets": [
                {
                    "id": t.id,
                    "subject": t.subject,
                    "status": t.status,
                    "priority": t.priority,
                    "age_days": max(0, (now - _as_utc(t.created_at)).days),
                }
                for t in tickets
            ],
        }


def get_billing_history(customer_id: int, limit: int = 10) -> dict:
    """Recent invoices for one customer, with duplicate and failed flags."""
    with SessionLocal() as db:
        invoices = billing_service.list_invoices(db, customer_id, limit)
        return {
            "customer_id": customer_id,
            "invoice_count": len(invoices),
            "invoices": [
                {
                    "id": i.id,
                    "order_id": i.order_id,
                    "amount": str(i.amount),
                    "status": i.status,
                    "issued_at": i.issued_at.isoformat(),
                    "paid_at": i.paid_at.isoformat() if i.paid_at else None,
                }
                for i in invoices
            ],
            "duplicate_charges": billing_service.find_duplicate_charges(invoices),
            "failed_invoice_ids": [i.id for i in invoices if i.status == "failed"],
        }