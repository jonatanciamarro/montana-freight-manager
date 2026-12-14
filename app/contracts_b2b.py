"""Contratos recorrentes B2B: CRUD, radar de oportunidades e OS assistida."""

from __future__ import annotations

from datetime import timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.contracts import (
    ContractCandidate,
    ContractCreate,
    ContractRadar,
    ContractRead,
    ContractUpdate,
    QuotationCreate,
)
from app.core import ConflictError, NotFoundError, money, utcnow
from app.models import Contract, Customer, Quotation, ServiceOrder, Vehicle
from app.orders import accept_quotation, create_quotation, send_quotation

RADAR_WINDOW_DAYS = 90
RADAR_MIN_ORDERS = 2
EXPIRING_SOON_DAYS = 30


def get_contract(session: Session, contract_id: str) -> Contract:
    contract = session.get(Contract, contract_id)
    if contract is None:
        raise NotFoundError(f"Contrato nao encontrado: {contract_id}")
    return contract


def _require_customer(session: Session, customer_id: object) -> Customer:
    customer = session.get(Customer, str(customer_id))
    if customer is None:
        raise NotFoundError(f"Cliente nao encontrado: {customer_id}")
    return customer


def _require_vehicle(session: Session, vehicle_id: object) -> Vehicle:
    vehicle = session.get(Vehicle, str(vehicle_id))
    if vehicle is None:
        raise NotFoundError(f"Veiculo nao encontrado: {vehicle_id}")
    return vehicle


def create_contract(session: Session, payload: ContractCreate) -> Contract:
    customer = _require_customer(session, payload.customer_id)
    vehicle = _require_vehicle(session, payload.vehicle_id)
    data = payload.model_dump()
    data["customer_id"] = customer.id
    data["vehicle_id"] = vehicle.id
    data["frequency"] = payload.frequency.value
    contract = Contract(**data)
    session.add(contract)
    session.flush()
    return contract


def list_contracts(session: Session) -> list[Contract]:
    statement = select(Contract).where(Contract.active.is_(True)).order_by(Contract.title)
    return list(session.scalars(statement))


def update_contract(session: Session, contract_id: str, payload: ContractUpdate) -> Contract:
    contract = get_contract(session, contract_id)
    data = payload.model_dump(exclude_unset=True)
    if data.get("frequency") is not None:
        data["frequency"] = payload.frequency.value  # type: ignore[union-attr]
    for field, value in data.items():
        setattr(contract, field, value)
    if contract.end_date is not None and contract.end_date < contract.start_date:
        raise ConflictError("end_date nao pode ser anterior a start_date")
    session.flush()
    return contract


def generate_order(session: Session, contract_id: str) -> ServiceOrder:
    """Cria cotacao + OS a partir do contrato, no maximo uma por mes."""
    contract = get_contract(session, contract_id)
    if not contract.active:
        raise ConflictError(f"Contrato {contract_id} esta inativo")
    period = utcnow().strftime("%Y-%m")
    duplicate = session.scalar(
        select(ServiceOrder).where(
            ServiceOrder.source_contract_id == contract.id,
            ServiceOrder.source_period == period,
        )
    )
    if duplicate is not None:
        raise ConflictError(
            f"Ja existe OS do contrato {contract_id} no periodo {period}: {duplicate.id}"
        )
    quotation = create_quotation(
        session,
        QuotationCreate(
            customer_id=UUID(contract.customer_id),
            vehicle_id=UUID(contract.vehicle_id),
            origin=contract.origin,
            destination=contract.destination,
            distance_km=contract.distance_km,
            return_distance_km=contract.return_distance_km,
        ),
    )
    send_quotation(session, quotation.id)
    order = accept_quotation(session, quotation.id)
    order.source_contract_id = contract.id
    order.source_period = period
    session.flush()
    return order


def contract_radar(session: Session) -> ContractRadar:
    cutoff = utcnow() - timedelta(days=RADAR_WINDOW_DAYS)
    rows = session.execute(
        select(
            Quotation.customer_id,
            func.count(ServiceOrder.id),
            func.coalesce(func.sum(ServiceOrder.price), 0),
        )
        .join(ServiceOrder, ServiceOrder.quotation_id == Quotation.id)
        .where(ServiceOrder.created_at >= cutoff)
        .group_by(Quotation.customer_id)
    ).all()

    active_contracts = list(session.scalars(select(Contract).where(Contract.active.is_(True))))
    contracted_customers = {contract.customer_id for contract in active_contracts}
    candidates: list[ContractCandidate] = []
    for customer_id, count, total in rows:
        if int(count) < RADAR_MIN_ORDERS or customer_id in contracted_customers:
            continue
        customer = session.get(Customer, customer_id)
        candidates.append(
            ContractCandidate(
                customer_id=UUID(customer_id),
                name=customer.name if customer else "?",
                orders_count=int(count),
                total_revenue=money(total),
            )
        )
    candidates.sort(key=lambda item: (item.orders_count, item.total_revenue), reverse=True)

    today = utcnow().date()
    expiring = [
        ContractRead.model_validate(contract)
        for contract in active_contracts
        if contract.end_date is not None
        and contract.end_date <= today + timedelta(days=EXPIRING_SOON_DAYS)
    ]
    return ContractRadar(candidates=candidates, expiring=expiring)
