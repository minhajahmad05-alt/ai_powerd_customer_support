import json

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import Customer
from app.tools import crm_tools


def cid(email: str) -> int:
    with SessionLocal() as db:
        return db.scalar(select(Customer.id).where(Customer.email == email))


for email in ("dup.charge@example.com", "failed.pay@example.com", "clean.user@example.com"):
    result = crm_tools.get_billing_history(cid(email))
    print(email)
    print("  duplicates:", result["duplicate_charges"])
    print("  failed    :", result["failed_invoice_ids"])