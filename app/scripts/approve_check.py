from sqlalchemy import select

import app.models  # noqa: F401  (registers all tables)
from app.core.database import Base, SessionLocal, engine
from app.core.memory import get_memory
from app.models import Customer, TicketReply
from app.schemas.copilot import ApproveRequest
from app.schemas.ticket import TicketCreate
from app.services import approval_service, memory_service, ticket_service

NOTE = "Prefers phone calls for urgent issues (approval test)."

Base.metadata.create_all(bind=engine)  # scripts don't go through the API lifespan

with SessionLocal() as db:
    cid = db.scalar(select(Customer.id).where(Customer.email == "clean.user@example.com"))
    ticket = ticket_service.create_ticket(
        db, TicketCreate(customer_id=cid, subject="Approval test", body="Temporary ticket.")
    )
    hits: list[dict] = []
    try:
        result = approval_service.approve_reply(
            db,
            ticket.id,
            ApproveRequest(
                final_reply="Hi, thanks for reaching out. Approved reply (edited).",
                ai_draft="Hi, thanks for reaching out. Original AI draft.",
                memory_note=NOTE,
                new_status="resolved",
            ),
        )
        print("result:", result)
        assert result.status == "resolved" and result.edited and result.memory_saved

        hits = memory_service.recall(cid, "how does the customer prefer to be contacted")
        print("recalled:", [h["memory"] for h in hits])
        assert any("phone" in h["memory"] for h in hits)

        blocked = approval_service.approve_reply(
            db, ticket.id,
            ApproveRequest(final_reply="ok", memory_note="Card 4111 1111 1111 1111 on file"),
        )
        print("sensitive note saved?", blocked.memory_saved)
        assert not blocked.memory_saved

        assert approval_service.approve_reply(db, 999999, ApproveRequest(final_reply="x")) is None
        print("ALL CHECKS PASSED")
    finally:
        db.rollback()
        for h in hits:
            if "approval test" in h["memory"]:
                get_memory().delete(h["id"])
        for row in db.scalars(select(TicketReply).where(TicketReply.ticket_id == ticket.id)):
            db.delete(row)
        db.delete(ticket)
        db.commit()
