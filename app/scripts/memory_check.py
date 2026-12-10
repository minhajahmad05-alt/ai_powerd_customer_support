from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.memory import get_memory
from app.models import Customer
from app.services.memory_service import recall, remember


def customer_id(email: str) -> int:
    db = SessionLocal()
    try:
        return db.scalar(select(Customer.id).where(Customer.email == email))
    finally:
        db.close()


def wipe(cid: int) -> None:
    """Remove this customer's memories so the check can be re-run cleanly."""
    uid = f"customer-{cid}"
    mem = get_memory()
    try:
        mem.delete_all(user_id=uid)
    except TypeError:
        mem.delete_all(filters={"user_id": uid})


def main() -> None:
    dup = customer_id("dup.charge@example.com")
    clean = customer_id("clean.user@example.com")
    for cid in (dup, clean):
        wipe(cid)

    fact = "Customer was charged twice for the Pro plan in November and was refunded."
    print("1) store (infer=False):", remember(dup, fact, infer=False))

    hits = recall(dup, "billing problems")
    print("2) recall for dup:", [(h["memory"][:50], h["score"]) for h in hits])
    print("   PASS" if hits else "   FAIL: nothing recalled")

    other = recall(clean, "billing problems")
    print("3) recall for clean customer:", other)
    print("   PASS (isolated)" if not other else "   FAIL: memory leaked!")

    text = "Customer prefers email over phone. We promised a callback on Friday."
    first = remember(dup, text, infer=True)
    print("4a) extracted:", [(e["event"], e["memory"]) for e in first])
    second = remember(dup, text, infer=True)
    added = [e for e in second if e["event"] == "ADD"]
    print("4b) repeat adds:", len(added))
    print("   PASS (deduplicated)" if not added else "   CHECK: repeat created new memories")


if __name__ == "__main__":
    main()