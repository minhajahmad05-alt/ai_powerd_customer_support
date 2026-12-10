from collections import defaultdict
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.invoice import Invoice


def list_invoices(db: Session, customer_id: int, limit: int = 20) -> list[Invoice]:
    stmt = (
        select(Invoice)
        .where(Invoice.customer_id == customer_id)
        .order_by(Invoice.issued_at.desc(), Invoice.id.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def find_duplicate_charges(
    invoices: list[Invoice], window: timedelta = timedelta(hours=24)
) -> list[dict]:
    """Paid invoices for the same order and amount, issued within `window`."""
    groups: dict[tuple, list[Invoice]] = defaultdict(list)
    for inv in invoices:
        if inv.status == "paid":
            groups[(inv.order_id, inv.amount)].append(inv)

    duplicates = []
    for (order_id, amount), items in groups.items():
        items.sort(key=lambda i: i.issued_at)
        for prev, cur in zip(items, items[1:]):
            gap = cur.issued_at - prev.issued_at
            if gap <= window:
                duplicates.append(
                    {
                        "order_id": order_id,
                        "amount": str(amount),
                        "invoice_ids": [prev.id, cur.id],
                        "minutes_apart": round(gap.total_seconds() / 60),
                    }
                )
    return duplicates