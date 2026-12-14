"""Dominio de ordens de servico: FSM, cotacoes e ciclo de execucao."""

from __future__ import annotations

import json
from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.contracts import (
    DeliveryInput,
    ExecutionUpdate,
    QuotationCreate,
    QuotationStatus,
    ServiceStatus,
)
from app.core import ConflictError, NotFoundError, money, utcnow
from app.models import Customer, Quotation, ServiceOrder, ServiceStatusHistory, Vehicle
from app.pricing import PricingEngine

TERMINAL_SERVICE_STATUSES = frozenset(
    {ServiceStatus.CLOSED, ServiceStatus.CANCELLED, ServiceStatus.FAILED}
)


class ServiceOrderFSM:
    """Maquina de estados explicita da ordem de servico."""

    ALLOWED: dict[ServiceStatus, frozenset[ServiceStatus]] = {
        ServiceStatus.ACCEPTED: frozenset({ServiceStatus.SCHEDULED, ServiceStatus.CANCELLED}),
        ServiceStatus.SCHEDULED: frozenset({ServiceStatus.IN_PROGRESS, ServiceStatus.CANCELLED}),
        ServiceStatus.IN_PROGRESS: frozenset(
            {ServiceStatus.PICKED_UP, ServiceStatus.FAILED, ServiceStatus.CANCELLED}
        ),
        ServiceStatus.PICKED_UP: frozenset({ServiceStatus.DELIVERED, ServiceStatus.FAILED}),
        ServiceStatus.DELIVERED: frozenset({ServiceStatus.AWAITING_PAYMENT}),
        ServiceStatus.AWAITING_PAYMENT: frozenset({ServiceStatus.PAID}),
        ServiceStatus.PAID: frozenset({ServiceStatus.CLOSED}),
        ServiceStatus.CLOSED: frozenset(),
        ServiceStatus.CANCELLED: frozenset(),
        ServiceStatus.FAILED: frozenset(),
    }

    @classmethod
    def allowed_targets(cls, current: ServiceStatus) -> frozenset[ServiceStatus]:
        return cls.ALLOWED.get(current, frozenset())

    @classmethod
    def can_transition(cls, current: ServiceStatus, target: ServiceStatus) -> bool:
        return target in cls.allowed_targets(current)

    @classmethod
    def validate(cls, current: ServiceStatus, target: ServiceStatus) -> None:
        if not cls.can_transition(current, target):
            raise ConflictError(f"Transicao de status invalida: {current.value} -> {target.value}")


def get_quotation(session: Session, quotation_id: str) -> Quotation:
    quotation = session.get(Quotation, quotation_id)
    if quotation is None:
        raise NotFoundError(f"Cotacao nao encontrada: {quotation_id}")
    return quotation


def get_order(session: Session, order_id: str) -> ServiceOrder:
    order = session.get(ServiceOrder, order_id)
    if order is None:
        raise NotFoundError(f"Ordem de servico nao encontrada: {order_id}")
    return order


def _record_history(
    session: Session,
    order: ServiceOrder,
    from_status: str | None,
    to_status: str,
    note: str | None = None,
) -> None:
    session.add(
        ServiceStatusHistory(
            service_order_id=order.id,
            from_status=from_status,
            to_status=to_status,
            note=note,
        )
    )


def transition(
    session: Session, order: ServiceOrder, target: ServiceStatus, note: str | None = None
) -> ServiceOrder:
    current = ServiceStatus(order.status)
    ServiceOrderFSM.validate(current, target)
    _record_history(session, order, current.value, target.value, note)
    order.status = target.value
    session.flush()
    return order


# ---------------------------------------------------------------------------
# Cotacoes
# ---------------------------------------------------------------------------
def create_quotation(session: Session, payload: QuotationCreate) -> Quotation:
    customer = session.get(Customer, str(payload.customer_id))
    if customer is None:
        raise NotFoundError(f"Cliente nao encontrado: {payload.customer_id}")
    vehicle = session.get(Vehicle, str(payload.vehicle_id))
    if vehicle is None:
        raise NotFoundError(f"Veiculo nao encontrado: {payload.vehicle_id}")

    engine = PricingEngine()
    result = engine.calculate(
        consumption_kmpl=vehicle.consumption_km_per_l_min,
        fuel_price=vehicle.fuel_price_per_l,
        distance_km=payload.distance_km,
        return_distance_km=payload.return_distance_km,
        tolls=payload.tolls,
        extra_costs=payload.extra_costs,
        target_margin=payload.target_margin,
        customer_price=payload.price,
    )
    quotation = Quotation(
        customer_id=customer.id,
        vehicle_id=vehicle.id,
        origin=payload.origin,
        destination=payload.destination,
        distance_km=money(payload.distance_km),
        return_distance_km=money(payload.return_distance_km),
        price=result.recommended_price if payload.price is None else money(payload.price),
        cost_estimate=result.total_operational_cost,
        status=QuotationStatus.DRAFT.value,
        notes=payload.notes,
        valid_until=payload.valid_until,
        breakdown_json=json.dumps(asdict(result), default=str),
    )
    session.add(quotation)
    session.flush()
    return quotation


def list_quotations(session: Session) -> list[Quotation]:
    return list(session.scalars(select(Quotation).order_by(Quotation.created_at.desc())))


def send_quotation(session: Session, quotation_id: str) -> Quotation:
    quotation = get_quotation(session, quotation_id)
    if quotation.status != QuotationStatus.DRAFT.value:
        raise ConflictError(f"Cotacao {quotation_id} nao esta em DRAFT (status={quotation.status})")
    quotation.status = QuotationStatus.SENT.value
    session.flush()
    return quotation


def reject_quotation(session: Session, quotation_id: str) -> Quotation:
    quotation = get_quotation(session, quotation_id)
    if quotation.status not in {QuotationStatus.DRAFT.value, QuotationStatus.SENT.value}:
        raise ConflictError(
            f"Cotacao {quotation_id} nao pode ser rejeitada (status={quotation.status})"
        )
    quotation.status = QuotationStatus.REJECTED.value
    session.flush()
    return quotation


def accept_quotation(session: Session, quotation_id: str) -> ServiceOrder:
    quotation = get_quotation(session, quotation_id)
    if quotation.status != QuotationStatus.SENT.value:
        raise ConflictError(
            f"Cotacao {quotation_id} precisa estar SENT para aceite (status={quotation.status})"
        )
    quotation.status = QuotationStatus.ACCEPTED.value
    order = ServiceOrder(
        quotation_id=quotation.id,
        price=quotation.price,
        status=ServiceStatus.ACCEPTED.value,
    )
    session.add(order)
    session.flush()
    _record_history(session, order, None, ServiceStatus.ACCEPTED.value, "Cotacao aceita")
    session.flush()
    return order


# ---------------------------------------------------------------------------
# Ordem de servico
# ---------------------------------------------------------------------------
def list_orders(session: Session) -> list[ServiceOrder]:
    return list(session.scalars(select(ServiceOrder).order_by(ServiceOrder.created_at.desc())))


def schedule(session: Session, order_id: str) -> ServiceOrder:
    return transition(session, get_order(session, order_id), ServiceStatus.SCHEDULED)


def start(session: Session, order_id: str) -> ServiceOrder:
    return transition(session, get_order(session, order_id), ServiceStatus.IN_PROGRESS)


def pickup(session: Session, order_id: str) -> ServiceOrder:
    return transition(session, get_order(session, order_id), ServiceStatus.PICKED_UP)


def awaiting_payment(session: Session, order_id: str) -> ServiceOrder:
    return transition(session, get_order(session, order_id), ServiceStatus.AWAITING_PAYMENT)


def close(session: Session, order_id: str) -> ServiceOrder:
    return transition(session, get_order(session, order_id), ServiceStatus.CLOSED)


def cancel(session: Session, order_id: str) -> ServiceOrder:
    return transition(session, get_order(session, order_id), ServiceStatus.CANCELLED)


def fail(session: Session, order_id: str) -> ServiceOrder:
    return transition(session, get_order(session, order_id), ServiceStatus.FAILED)


def update_execution(session: Session, order_id: str, payload: ExecutionUpdate) -> ServiceOrder:
    order = get_order(session, order_id)
    if payload.odometer_start_km is not None:
        order.odometer_start_km = money(payload.odometer_start_km)
    if payload.odometer_end_km is not None:
        order.odometer_end_km = money(payload.odometer_end_km)
    if order.odometer_start_km is not None and order.odometer_end_km is not None:
        distance = order.odometer_end_km - order.odometer_start_km
        if distance < 0:
            raise ConflictError("Odometro final nao pode ser menor que o inicial")
        order.actual_distance_km = money(distance)
    session.flush()
    return order


def deliver(session: Session, order_id: str, payload: DeliveryInput) -> ServiceOrder:
    order = get_order(session, order_id)
    if payload.odometer_end_km is not None:
        order.odometer_end_km = money(payload.odometer_end_km)
        if order.odometer_start_km is not None:
            distance = order.odometer_end_km - order.odometer_start_km
            if distance < 0:
                raise ConflictError("Odometro final nao pode ser menor que o inicial")
            order.actual_distance_km = money(distance)
    order.proof_of_delivery = payload.proof_of_delivery
    order.delivered_at = order.delivered_at or utcnow()
    return transition(session, order, ServiceStatus.DELIVERED)


def history(session: Session, order_id: str) -> list[ServiceStatusHistory]:
    get_order(session, order_id)
    return list(
        session.scalars(
            select(ServiceStatusHistory)
            .where(ServiceStatusHistory.service_order_id == order_id)
            .order_by(ServiceStatusHistory.changed_at)
        )
    )
