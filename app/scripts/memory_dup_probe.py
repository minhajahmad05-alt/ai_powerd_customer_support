from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import Customer
from app.services.memory_service import recall

PROBES = [
    ("dup.charge@example.com", "Customer prefers email over phone.", "SAME FACT, reworded"),
    ("dup.charge@example.com", "Customer prefers to be called on weekday mornings.", "NEW preference"),
    ("repeat.issue@example.com", "Remy has reported recurring data sync failures multiple times.", "SAME FACT, reworded"),
    ("repeat.issue@example.com", "Customer asked for a monthly status update by email.", "NEW fact"),
]

with SessionLocal() as db:
    for email, note, label in PROBES:
        cid = db.scalar(select(Customer.id).where(Customer.email == email))
        hits = recall(cid, note, k=1)
        score = round(hits[0]["score"], 3) if hits else None
        print(f"{label:<22} score={score}  note={note!r}")
