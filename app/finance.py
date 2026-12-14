"""Financeiro: despesas, pagamentos, contribuicao real e dashboard."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.contracts import (
    DashboardRead,
    ExpenseCreate,
    PaymentCreate,
    ServiceContribution,
    ServiceStatus,
    TopCustomer,
)
from app.core import ConflictError, money, utcnow
from app.models import Customer, Payment, ServiceExpense, ServiceOrder
from app.orders import get_order, transition

ZERO = Decimal("0")
MARGIN_QUANT = Decimal("0.0001")
PAYABLE_STATUSES = {ServiceStatus.AWAITING_PAYMENT.value, ServiceStatus.PAID.value}
OPEN_RECEIVABLE_STATUSES = {
    ServiceStatus.DELIVERED.value,
    ServiceStatus.AWAITING_PAYMENT.value,
    ServiceStatus.PAID.value,
}


def _sum_paid(session: Session, order_id: str) -> Decimal:
    total = session.scalar(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.service_order_id == order_id
        )
    )
    return money(total or 0)


def _sum_expenses(session: Session, order_id: str) -> Decimal:
    total = session.scalar(
        select(func.coalesce(func.sum(ServiceExpense.amount), 0)).where(
            ServiceExpense.service_order_id == order_id
        )
    )
    return money(total or 0)


def register_expense(session: Session, order_id: str, payload: ExpenseCreate) -> ServiceExpense:
    order = get_order(session, order_id)
    expense = ServiceExpense(
        service_order_id=order.id,
        category=payload.category.value,
        amount=money(payload.amount),
        paid_at=payload.paid_at,
        note=payload.note,
    )
    session.add(expense)
    session.flush()
    return expense


def list_expenses(session: Session, order_id: str) -> list[ServiceExpense]:
    get_order(session, order_id)
    statement = (
        select(ServiceExpense)
        .where(ServiceExpense.service_order_id == order_id)
        .order_by(ServiceExpense.paid_at)
    )
    return list(session.scalars(statement))


def register_payment(session: Session, order_id: str, payload: PaymentCreate) -> Payment:
    order = get_order(session, order_id)
    if order.status not in PAYABLE_STATUSES:
        raise ConflictError(
            "Pagamento so pode ser registrado com OS em AWAITING_PAYMENT ou PAID "
            f"(status={order.status})"
        )
    payment = Payment(
        service_order_id=order.id,
        amount=money(payload.amount),
        method=payload.method.value,
        received_at=payload.received_at,
        note=payload.note,
    )
    session.add(payment)
    session.flush()

    paid_total = _sum_paid(session, order.id)
    if order.status == ServiceStatus.AWAITING_PAYMENT.value and paid_total >= order.price:
        transition(session, order, ServiceStatus.PAID, "Pagamento integral registrado")
    return payment


def list_payments(session: Session, order_id: str) -> list[Payment]:
    get_order(session, order_id)
    statement = (
        select(Payment).where(Payment.service_order_id == order_id).order_by(Payment.received_at)
    )
    return list(session.scalars(statement))


def service_contribution(session: Session, order_id: str) -> ServiceContribution:
    order = get_order(session, order_id)
    revenue = _sum_paid(session, order.id)
    expenses = _sum_expenses(session, order.id)
    contribution = money(revenue - expenses)
    margin = (
        (contribution / revenue).quantize(MARGIN_QUANT, rounding=ROUND_HALF_UP)
        if revenue > 0
        else ZERO
    )
    return ServiceContribution(
        service_order_id=UUID(order.id),
        revenue=revenue,
        expenses=expenses,
        contribution=contribution,
        margin=margin,
    )


def _month_matches(moment: datetime, reference: datetime) -> bool:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.year == reference.year and moment.month == reference.month


def build_dashboard(session: Session) -> DashboardRead:
    now = utcnow()
    payments = list(session.scalars(select(Payment)))
    expenses = list(session.scalars(select(ServiceExpense)))
    orders = list(session.scalars(select(ServiceOrder)))

    revenue_total = money(sum((p.amount for p in payments), ZERO))
    expenses_total = money(sum((e.amount for e in expenses), ZERO))
    revenue_month = money(
        sum((p.amount for p in payments if _month_matches(p.received_at, now)), ZERO)
    )
    expenses_month = money(
        sum((e.amount for e in expenses if _month_matches(e.paid_at, now)), ZERO)
    )

    paid_by_order: dict[str, Decimal] = defaultdict(lambda: ZERO)
    revenue_by_customer: dict[str, Decimal] = defaultdict(lambda: ZERO)
    customer_names: dict[str, str] = {}
    orders_by_id = {order.id: order for order in orders}
    for payment in payments:
        paid_by_order[payment.service_order_id] += payment.amount
        order = orders_by_id.get(payment.service_order_id)
        if order is not None:
            customer_id = order.quotation.customer_id
            revenue_by_customer[customer_id] += payment.amount
            if customer_id not in customer_names:
                customer = session.get(Customer, customer_id)
                customer_names[customer_id] = customer.name if customer else "?"

    outstanding = money(
        sum(
            (
                max(order.price - paid_by_order[order.id], ZERO)
                for order in orders
                if order.status in OPEN_RECEIVABLE_STATUSES
            ),
            ZERO,
        )
    )

    by_status: dict[str, int] = defaultdict(int)
    for order in orders:
        by_status[order.status] += 1

    top_customers = [
        TopCustomer(
            customer_id=UUID(customer_id),
            name=customer_names.get(customer_id, "?"),
            revenue=money(revenue),
        )
        for customer_id, revenue in sorted(
            revenue_by_customer.items(), key=lambda item: item[1], reverse=True
        )[:5]
    ]

    return DashboardRead(
        revenue_total=revenue_total,
        expenses_total=expenses_total,
        contribution_total=money(revenue_total - expenses_total),
        revenue_month=revenue_month,
        expenses_month=expenses_month,
        contribution_month=money(revenue_month - expenses_month),
        outstanding_receivables=outstanding,
        services_by_status=dict(by_status),
        top_customers=top_customers,
    )
