"""CRUD de clientes."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.contracts import CustomerCreate, CustomerUpdate
from app.core import NotFoundError
from app.models import Customer


def new_referral_code() -> str:
    return "MFM" + uuid4().hex[:8].upper()


def create_customer(session: Session, payload: CustomerCreate) -> Customer:
    customer = Customer(**payload.model_dump(), referral_code=new_referral_code())
    session.add(customer)
    session.flush()
    return customer


def list_customers(session: Session) -> list[Customer]:
    statement = select(Customer).where(Customer.active.is_(True)).order_by(Customer.name)
    return list(session.scalars(statement))


def get_customer(session: Session, customer_id: str) -> Customer:
    customer = session.get(Customer, customer_id)
    if customer is None:
        raise NotFoundError(f"Cliente nao encontrado: {customer_id}")
    return customer


def update_customer(session: Session, customer_id: str, payload: CustomerUpdate) -> Customer:
    customer = get_customer(session, customer_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(customer, field, value)
    session.flush()
    return customer


def deactivate_customer(session: Session, customer_id: str) -> None:
    customer = get_customer(session, customer_id)
    customer.active = False
    session.flush()
