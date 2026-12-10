import time

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import Customer, Ticket
from app.services.copilot_service import gather_context

EMAILS = ["dup.charge@example.com", "repeat.issue@example.com", "angry.ent@example.com"]

with SessionLocal() as db:
    for email in EMAILS:
        cid = db.scalar(select(Customer.id).where(Customer.email == email))
        ticket_id = db.scalar(
            select(Ticket.id).where(Ticket.customer_id == cid).order_by(Ticket.created_at.desc())
        )
        start = time.perf_counter()
        ctx = gather_context(db, ticket_id)
        seconds = time.perf_counter() - start

        print(f"\n{email}  ticket {ticket_id}: {ctx['ticket']['subject']!r}  ({seconds:.1f}s)")
        print("  memories :", [m["memory"][:50] for m in ctx["memories"]])
        print("  kb       :", [(h["source"], h["score"]) for h in ctx["kb_hits"]])
        print("  tools    :", [c["name"] for c in ctx["tools_called"]])
        print("  warnings :", ctx["warnings"])