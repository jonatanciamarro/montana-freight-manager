"""Inteligencia de negocio: rentabilidade, evolucao, retencao e insights."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.contracts import (
    InactiveCustomer,
    Insight,
    IntelligenceOverview,
    MonthlyRevenue,
    OverdueReceivable,
    PendingFeedback,
    ProfitabilityRow,
    RetentionReport,
    ServiceStatus,
)
from app.contracts_b2b import contract_radar
from app.core import Settings, money, utcnow
from app.fleet_ops import calibrate_consumption
from app.models import (
    Contract,
    Customer,
    CustomerFeedback,
    Lead,
    Payment,
    ServiceExpense,
    ServiceOrder,
    Vehicle,
)

ZERO = Decimal("0.00")
RATE_QUANT = Decimal("0.0001")
INACTIVE_DAYS = 45
FEEDBACK_STATUSES = {
    ServiceStatus.DELIVERED.value,
    ServiceStatus.AWAITING_PAYMENT.value,
    ServiceStatus.PAID.value,
    ServiceStatus.CLOSED.value,
}


def _as_utc(moment: datetime) -> datetime:
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)


def _month_key(moment: datetime) -> str:
    return _as_utc(moment).strftime("%Y-%m")


def _last_months(count: int = 6) -> list[str]:
    now = utcnow()
    year, month = now.year, now.month
    keys: list[str] = []
    for _ in range(count):
        keys.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    return list(reversed(keys))


def _rows(aggregates: dict[str, dict]) -> list[ProfitabilityRow]:
    rows = [
        ProfitabilityRow(
            key=key,
            label=value["label"],
            revenue=money(value["revenue"]),
            expenses=money(value["expenses"]),
            contribution=money(value["revenue"] - value["expenses"]),
        )
        for key, value in aggregates.items()
    ]
    rows.sort(key=lambda row: row.contribution, reverse=True)
    return rows


def build_overview(
    session: Session, settings: Settings, *, narrative: bool = False
) -> IntelligenceOverview:
    orders = list(session.scalars(select(ServiceOrder)))
    payments = list(session.scalars(select(Payment)))
    expenses = list(session.scalars(select(ServiceExpense)))
    vehicles = list(session.scalars(select(Vehicle)))

    paid: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for payment in payments:
        paid[payment.service_order_id] += payment.amount
    spent: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for expense in expenses:
        spent[expense.service_order_id] += expense.amount

    customer_names = {c.id: c.name for c in session.scalars(select(Customer))}
    vehicle_labels = {v.id: f"{v.make} {v.model}" for v in vehicles}

    by_customer: dict[str, dict] = {}
    by_vehicle: dict[str, dict] = {}
    by_route: dict[str, dict] = {}

    def _bucket(
        store: dict[str, dict], key: str, label: str, revenue: Decimal, expense: Decimal
    ) -> None:
        entry = store.setdefault(key, {"label": label, "revenue": ZERO, "expenses": ZERO})
        entry["revenue"] += revenue
        entry["expenses"] += expense

    for order in orders:
        order_revenue = paid[order.id]
        order_expense = spent[order.id]
        if order_revenue == 0 and order_expense == 0:
            continue
        quotation = order.quotation
        customer_id = quotation.customer_id
        vehicle_id = quotation.vehicle_id
        _bucket(
            by_customer,
            customer_id,
            customer_names.get(customer_id, "?"),
            order_revenue,
            order_expense,
        )
        _bucket(
            by_vehicle,
            vehicle_id,
            vehicle_labels.get(vehicle_id, "?"),
            order_revenue,
            order_expense,
        )
        _bucket(
            by_route,
            f"{quotation.origin}->{quotation.destination}",
            f"{quotation.origin} -> {quotation.destination}",
            order_revenue,
            order_expense,
        )

    month_keys = _last_months()
    monthly: dict[str, dict] = {key: {"revenue": ZERO, "expenses": ZERO} for key in month_keys}
    for payment in payments:
        key = _month_key(payment.received_at)
        if key in monthly:
            monthly[key]["revenue"] += payment.amount
    for exp in expenses:
        key = _month_key(exp.paid_at)
        if key in monthly:
            monthly[key]["expenses"] += exp.amount

    revenue_evolution = [
        MonthlyRevenue(
            month=key,
            revenue=money(value["revenue"]),
            expenses=money(value["expenses"]),
            contribution=money(value["revenue"] - value["expenses"]),
        )
        for key, value in monthly.items()
    ]

    fuel_efficiency: dict[str, Decimal | None] = {}
    fuel_warnings: list[Insight] = []
    for vehicle in vehicles:
        calibrated = calibrate_consumption(session, vehicle.id).calibrated_km_per_l
        fuel_efficiency[f"{vehicle.make} {vehicle.model}"] = calibrated
        if calibrated is not None and calibrated < vehicle.consumption_km_per_l_min:
            fuel_warnings.append(
                Insight(
                    code="eficiencia-combustivel",
                    severity="WARNING",
                    title="Consumo abaixo do baseline",
                    detail=(
                        f"{vehicle.make} {vehicle.model}: {calibrated} km/L calibrado vs "
                        f"minimo {vehicle.consumption_km_per_l_min} km/L."
                    ),
                    samples=1,
                )
            )

    leads = list(session.scalars(select(Lead)))
    won = sum(1 for lead in leads if lead.stage == "WON")
    conversion = (
        (Decimal(won) / Decimal(len(leads))).quantize(RATE_QUANT, rounding=ROUND_HALF_UP)
        if leads
        else ZERO
    )
    revenue_total = money(sum((p.amount for p in payments), ZERO))
    paid_orders = len({p.service_order_id for p in payments})
    average_ticket = money(revenue_total / paid_orders) if paid_orders else ZERO
    expense_total = money(sum((e.amount for e in expenses), ZERO))

    radar = contract_radar(session)
    receivables = sum(1 for order in orders if order.status == ServiceStatus.AWAITING_PAYMENT.value)
    rows_customer = _rows(by_customer)
    insights = _insights(
        by_customer=rows_customer,
        revenue_total=revenue_total,
        expenses_total=expense_total,
        receivables=receivables,
        contract_candidates=len(radar.candidates),
        fuel_warnings=fuel_warnings,
        samples=len(payments) + len(expenses),
    )

    overview = IntelligenceOverview(
        by_customer=rows_customer,
        by_vehicle=_rows(by_vehicle),
        by_route=_rows(by_route),
        revenue_evolution=revenue_evolution,
        fuel_efficiency=fuel_efficiency,
        lead_conversion_rate=conversion,
        average_ticket=average_ticket,
        insights=insights,
        narrative=None,
    )
    if narrative:
        overview = overview.model_copy(update={"narrative": _narrative(overview, settings)})
    return overview


def _insights(
    *,
    by_customer: list[ProfitabilityRow],
    revenue_total: Decimal,
    expenses_total: Decimal,
    receivables: int,
    contract_candidates: int,
    fuel_warnings: list[Insight],
    samples: int,
) -> list[Insight]:
    if samples == 0:
        return [
            Insight(
                code="sem-dados",
                severity="INFO",
                title="Sem dados suficientes",
                detail="Registre servicos, despesas e pagamentos para gerar insights.",
                samples=0,
            )
        ]

    insights: list[Insight] = []
    if by_customer and revenue_total > 0:
        top = by_customer[0]
        share = top.revenue / revenue_total
        if share >= Decimal("0.7"):
            insights.append(
                Insight(
                    code="concentracao-cliente",
                    severity="WARNING",
                    title="Concentracao de receita",
                    detail=f"{top.label} responde por {(share * 100):.0f}% da receita total.",
                    samples=len(by_customer),
                )
            )
    if revenue_total > 0 and expenses_total / revenue_total > Decimal("0.5"):
        insights.append(
            Insight(
                code="despesa-alta",
                severity="WARNING",
                title="Despesas acima de 50% da receita",
                detail=f"Despesas R$ {expenses_total:.2f} sobre receita R$ {revenue_total:.2f}.",
                samples=len(by_customer),
            )
        )
    if receivables > 0:
        insights.append(
            Insight(
                code="recebivel-pendente",
                severity="WARNING",
                title="Servicos aguardando pagamento",
                detail=f"{receivables} OS em AWAITING_PAYMENT aguardando recebimento.",
                samples=receivables,
            )
        )
    if contract_candidates > 0:
        insights.append(
            Insight(
                code="contrato-oportunidade",
                severity="OPPORTUNITY",
                title="Clientes recorrentes sem contrato",
                detail=(
                    f"{contract_candidates} cliente(s) com 2+ servicos recentes sem contrato "
                    "recorrente ativo."
                ),
                samples=contract_candidates,
            )
        )
    insights.extend(fuel_warnings)
    return insights


def _narrative(overview: IntelligenceOverview, settings: Settings) -> str:
    revenue = money(sum((row.revenue for row in overview.by_customer), ZERO))
    expenses = money(sum((row.expenses for row in overview.by_customer), ZERO))
    alerts = [f"{i.title}: {i.detail}" for i in overview.insights if i.severity != "INFO"]
    base = (
        f"Resumo do negocio: receita R$ {revenue:.2f}, despesas R$ {expenses:.2f}, "
        f"contribuicao R$ {money(revenue - expenses):.2f}, ticket medio R$ "
        f"{overview.average_ticket:.2f}. "
        + (f"Pontos de atencao: {'; '.join(alerts[:3])}." if alerts else "Sem alertas criticos.")
    )
    if settings.openrouter_api_key:
        from app.assistant import generate_text

        prompt = (
            "Escreva um resumo executivo curto, em portugues do Brasil, com base nestes "
            f"agregados (nao invente numeros): {base}"
        )
        text = generate_text(prompt, settings)
        if text:
            return text
    return base


def build_retention(session: Session) -> RetentionReport:
    now = utcnow()
    customers = list(session.scalars(select(Customer).where(Customer.active.is_(True))))
    orders = list(session.scalars(select(ServiceOrder)))
    payments = list(session.scalars(select(Payment)))

    last_by_customer: dict[str, datetime] = {}
    for order in orders:
        customer_id = order.quotation.customer_id
        created = _as_utc(order.created_at)
        if customer_id not in last_by_customer or created > last_by_customer[customer_id]:
            last_by_customer[customer_id] = created

    inactive: list[InactiveCustomer] = []
    for customer in customers:
        last = last_by_customer.get(customer.id)
        reference = last or _as_utc(customer.created_at)
        days = (now - reference).days
        if days >= INACTIVE_DAYS:
            inactive.append(
                InactiveCustomer(
                    customer_id=UUID(customer.id),
                    name=customer.name,
                    last_service_at=last,
                    days_inactive=days,
                )
            )
    inactive.sort(key=lambda item: item.days_inactive, reverse=True)

    paid: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for payment in payments:
        paid[payment.service_order_id] += payment.amount

    overdue: list[OverdueReceivable] = []
    pending: list[PendingFeedback] = []
    feedback_ids = set(session.scalars(select(CustomerFeedback.service_order_id)))
    for order in orders:
        if order.status == ServiceStatus.AWAITING_PAYMENT.value:
            outstanding = money(order.price - paid[order.id])
            overdue.append(
                OverdueReceivable(
                    service_order_id=UUID(order.id),
                    price=order.price,
                    paid=money(paid[order.id]),
                    outstanding=outstanding,
                    delivered_at=order.delivered_at,
                )
            )
        if order.status in FEEDBACK_STATUSES and order.id not in feedback_ids:
            pending.append(
                PendingFeedback(
                    service_order_id=UUID(order.id),
                    status=order.status,
                    delivered_at=order.delivered_at,
                )
            )

    radar = contract_radar(session)
    return RetentionReport(
        inactive_customers=inactive,
        overdue_receivables=overdue,
        contract_candidates=radar.candidates,
        pending_feedback=pending,
    )


def active_contracts_count(session: Session) -> int:
    return len(list(session.scalars(select(Contract).where(Contract.active.is_(True)))))
