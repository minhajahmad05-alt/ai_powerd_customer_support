import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from faker import Faker
from sqlalchemy import func, select

from app.core.database import SessionLocal
from app.models import Customer, Invoice, Order, Ticket

fake = Faker()
Faker.seed(42)
random.seed(42)

PLANS = ["free", "pro", "enterprise"]
PLAN_WEIGHTS = [0.4, 0.4, 0.2]

# (product, amount) options per plan
PRODUCTS = {
    "free": [("Starter Add-on", "9.99")],
    "pro": [("Pro Plan", "29.00"), ("Extra Seats", "15.00")],
    "enterprise": [("Enterprise Plan", "199.00"), ("Premium Support", "99.00")],
}

# (category, subject, body, priority)
TICKET_TEMPLATES = [
    ("billing", "Charged twice this month",
     "I was charged twice for my subscription this month. Please check and refund the extra charge.", "high"),
    ("billing", "Question about my invoice",
     "Can you explain the line items on my latest invoice? The total is higher than I expected.", "low"),
    ("billing", "Need a refund",
     "I would like a refund for my last payment. I stopped using the service shortly after buying.", "medium"),
    ("billing", "How do I update my card?",
     "My credit card expired. Where can I update my payment method?", "low"),
    ("technical", "App crashes on login",
     "The app crashes every time I try to log in on my phone. I have already reinstalled it.", "high"),
    ("technical", "Data sync not working",
     "My data has not synced between my devices for two days. Is there an outage?", "medium"),
    ("technical", "Cannot export reports",
     "The export to CSV button does nothing when I click it. Using Chrome on Windows.", "medium"),
    ("technical", "API returns 500 errors",
     "Our integration started getting 500 errors from your API this morning. This is blocking our team.", "high"),
    ("account", "Reset my password",
     "I did not receive the password reset email. I checked spam as well.", "medium"),
    ("account", "Change account email",
     "I changed jobs and need to change the email address on my account.", "low"),
    ("account", "Upgrade my plan",
     "I would like to upgrade to the Pro plan. What is the process and will I be charged immediately?", "low"),
    ("account", "Delete my account",
     "Please delete my account and all associated data.", "medium"),
    ("shipping", "Order has not arrived",
     "My hardware order was placed two weeks ago and the tracking has not updated in days.", "medium"),
    ("shipping", "Wrong item delivered",
     "I received the wrong item in my package. Please arrange a replacement.", "medium"),
]


# ---------- helpers ----------

def days_ago(n: float) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=n)


def make_customer(db, name: str, email: str, plan: str, phone: str | None = None) -> Customer:
    c = Customer(
        name=name,
        email=email,
        phone=phone or fake.phone_number(),
        plan=plan,
        created_at=days_ago(random.randint(90, 400)),
    )
    db.add(c)
    db.flush()  # populate c.id
    return c


def make_order(db, customer: Customer, product: str, amount: str, when: datetime,
               status: str = "active") -> Order:
    o = Order(
        customer_id=customer.id,
        product=product,
        amount=Decimal(amount),
        status=status,
        ordered_at=when,
    )
    db.add(o)
    db.flush()
    return o


def make_invoice(db, customer: Customer, order: Order, when: datetime,
                 status: str = "paid") -> Invoice:
    inv = Invoice(
        customer_id=customer.id,
        order_id=order.id,
        amount=order.amount,
        status=status,
        issued_at=when,
        paid_at=when + timedelta(minutes=1) if status == "paid" else None,
    )
    db.add(inv)
    db.flush()
    return inv


def make_ticket(db, customer: Customer, category: str, subject: str, body: str,
                priority: str, status: str, when: datetime) -> Ticket:
    t = Ticket(
        customer_id=customer.id,
        subject=subject,
        body=body,
        category=category,
        priority=priority,
        status=status,
        created_at=when,
        updated_at=when,
    )
    db.add(t)
    db.flush()
    return t


# ---------- steps ----------

def reset(db) -> None:
    """Delete child tables first so foreign keys are never violated."""
    db.query(Invoice).delete()
    db.query(Ticket).delete()
    db.query(Order).delete()
    db.query(Customer).delete()
    db.flush()


def create_customers(db, n: int = 20) -> list[Customer]:
    customers = []
    for _ in range(n):
        plan = random.choices(PLANS, weights=PLAN_WEIGHTS)[0]
        customers.append(make_customer(db, fake.name(), fake.unique.email(), plan))
    return customers


def create_orders_and_invoices(db, customers: list[Customer]) -> None:
    for c in customers:
        for _ in range(random.randint(1, 3)):
            product, amount = random.choice(PRODUCTS[c.plan])
            when = days_ago(random.randint(5, 85))
            order = make_order(db, c, product, amount, when)
            make_invoice(db, c, order, when)


def create_random_tickets(db, customers: list[Customer]) -> None:
    for c in customers:
        if random.random() < 0.6:  # ~60% of customers have tickets
            for _ in range(random.randint(1, 3)):
                category, subject, body, priority = random.choice(TICKET_TEMPLATES)
                status = random.choices(["open", "pending", "resolved"], weights=[0.4, 0.2, 0.4])[0]
                make_ticket(db, c, category, subject, body, priority, status,
                            days_ago(random.randint(0, 90)))


def plant_scenarios(db) -> None:
    # 1. Duplicate charge: one order, two paid invoices minutes apart
    c = make_customer(db, "Dana Duplicate", "dup.charge@example.com", "pro")
    when = days_ago(3)
    order = make_order(db, c, "Pro Plan", "29.00", when)
    make_invoice(db, c, order, when)
    make_invoice(db, c, order, when + timedelta(minutes=4))
    make_ticket(db, c, "billing", "Charged twice for Pro plan",
                "I see two identical charges of $29.00 on my card a few minutes apart. "
                "I only have one subscription. Can you fix this?",
                "high", "open", days_ago(2))

    # 2. Failed payment: latest invoice failed, never paid
    c = make_customer(db, "Felix Failed", "failed.pay@example.com", "pro")
    order = make_order(db, c, "Pro Plan", "29.00", days_ago(62))
    make_invoice(db, c, order, days_ago(62))
    make_invoice(db, c, order, days_ago(32))
    make_invoice(db, c, order, days_ago(2), status="failed")
    make_ticket(db, c, "billing", "My account says payment failed",
                "I got an email saying my payment failed, but my card is fine. "
                "I am worried my account will be suspended.",
                "medium", "open", days_ago(1))

    # 3. Refund request: paid order plus a ticket asking for a refund
    c = make_customer(db, "Riley Refund", "refund.req@example.com", "pro")
    when = days_ago(12)
    order = make_order(db, c, "Pro Plan", "29.00", when)
    make_invoice(db, c, order, when)
    make_ticket(db, c, "billing", "Refund request for Pro plan",
                "I bought the Pro plan 12 days ago but it does not fit my needs. "
                "Can I get a refund?",
                "medium", "open", days_ago(1))

    # 4. Repeat complainer: same issue across many weeks
    c = make_customer(db, "Remy Repeat", "repeat.issue@example.com", "pro")
    when = days_ago(80)
    order = make_order(db, c, "Pro Plan", "29.00", when)
    make_invoice(db, c, order, when)
    timeline = [(60, "resolved", "medium"), (48, "resolved", "medium"),
                (35, "resolved", "medium"), (21, "resolved", "high"),
                (9, "pending", "high"), (2, "open", "high")]
    for i, (age, status, priority) in enumerate(timeline, start=1):
        make_ticket(db, c, "technical", "Data sync keeps failing",
                    f"My data stopped syncing again (occurrence #{i}). "
                    "This keeps happening and the earlier fixes did not last.",
                    priority, status, days_ago(age))

    # 5. Angry enterprise customer
    c = make_customer(db, "Evelyn Enterprise", "angry.ent@example.com", "enterprise")
    when = days_ago(45)
    order = make_order(db, c, "Enterprise Plan", "199.00", when)
    make_invoice(db, c, order, when)
    make_ticket(db, c, "technical", "Third outage this month",
                "This is the third API outage this month. Our team is blocked and "
                "we are considering switching providers. We need a response today.",
                "high", "open", days_ago(0.2))

    # 6. Clean customer: control case, no tickets
    c = make_customer(db, "Casey Clean", "clean.user@example.com", "pro")
    when = days_ago(20)
    order = make_order(db, c, "Pro Plan", "29.00", when)
    make_invoice(db, c, order, when)


def print_summary(db) -> None:
    for model in (Customer, Order, Invoice, Ticket):
        count = db.scalar(select(func.count()).select_from(model))
        print(f"{model.__tablename__:<10} {count}")


def main() -> None:
    db = SessionLocal()
    try:
        reset(db)
        customers = create_customers(db)
        create_orders_and_invoices(db, customers)
        create_random_tickets(db, customers)
        plant_scenarios(db)
        db.commit()
        print("Seed complete:")
        print_summary(db)
    finally:
        db.close()


if __name__ == "__main__":
    main()