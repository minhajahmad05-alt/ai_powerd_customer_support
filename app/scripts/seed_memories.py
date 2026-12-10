from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import Customer
from app.services.memory_service import remember

FACTS = {
    "dup.charge@example.com": [
        "Prefers email over phone. Has contacted support once about billing.",
    ],
    "repeat.issue@example.com": [
        "Reported recurring data sync failures several times in the last 60 days; earlier fixes did not last.",
        "Frustrated about the repeated issue and wants a lasting fix, not another workaround.",
    ],
    "angry.ent@example.com": [
        "Enterprise customer reporting repeated API outages this month and considering switching providers.",
    ],
}

with SessionLocal() as db:
    for email, facts in FACTS.items():
        cid = db.scalar(select(Customer.id).where(Customer.email == email))
        for fact in facts:
            remember(cid, fact, infer=False)
        print(email, "->", len(facts), "memories")