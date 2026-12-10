from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.schemas.customer import CustomerCreate


def create_customer(db: Session, data: CustomerCreate) -> Customer:
    customer = Customer(**data.model_dump())
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def get_customer(db: Session, customer_id: int) -> Customer | None:
    stmt = select(Customer).where(Customer.id == customer_id)
    return db.scalars(stmt).first()


def get_customer_by_email(db: Session, email: str) -> Customer | None:
    stmt = select(Customer).where(Customer.email == email)
    return db.scalars(stmt).first()


def list_customers(db: Session, skip: int = 0, limit: int = 100) -> list[Customer]:
    stmt = select(Customer).order_by(Customer.id).offset(skip).limit(limit)
    return list(db.scalars(stmt).all())