"""CRM: leads, score transparente, atividades e conversao em cliente."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.contracts import (
    CustomerFeedbackSummary,
    FeedbackCreate,
    FeedbackRead,
    LeadActivityCreate,
    LeadCreate,
    LeadStage,
    LeadUpdate,
    OutreachSuggestion,
    ServiceStatus,
)
from app.core import ConflictError, NotFoundError, Settings
from app.customers import get_customer
from app.models import Customer, CustomerFeedback, Lead, LeadActivity, Quotation, ServiceOrder

TERMINAL_STAGES = {LeadStage.WON.value, LeadStage.LOST.value}
ACTIVITY_KINDS = {"CALL", "WHATSAPP", "EMAIL", "VISIT", "NOTE"}
FEEDBACK_STATUSES = {
    ServiceStatus.DELIVERED.value,
    ServiceStatus.AWAITING_PAYMENT.value,
    ServiceStatus.PAID.value,
    ServiceStatus.CLOSED.value,
}

SEGMENT_WEIGHTS = {
    "concessionaria": 25,
    "autopecas": 20,
    "distribuidora": 20,
    "oficina": 15,
    "varejo": 10,
}
FREQUENCY_WEIGHTS = {"DAILY": 25, "WEEKLY": 15, "MONTHLY": 10, "OCCASIONAL": 5}
PROBABILITY_QUANT = Decimal("0.0001")


def score_lead(
    *,
    segment: str | None,
    estimated_monthly_revenue: Decimal,
    service_frequency: str | None,
    has_contact: bool,
) -> int:
    """Score 0-100 transparente: segmento + receita + frequencia + contato + recorrencia."""
    segment_score = SEGMENT_WEIGHTS.get((segment or "").strip().lower(), 5)
    revenue = Decimal(str(estimated_monthly_revenue or 0))
    revenue_score = max(0, min(20, int(revenue / 100)))
    frequency = (service_frequency or "").upper()
    frequency_score = FREQUENCY_WEIGHTS.get(frequency, 5)
    contact_score = 10 if has_contact else 0
    recurring_score = 10 if frequency in {"DAILY", "WEEKLY"} else 5
    return min(
        100, segment_score + revenue_score + frequency_score + contact_score + recurring_score
    )


def _apply_score(lead: Lead) -> None:
    lead.score = score_lead(
        segment=lead.segment,
        estimated_monthly_revenue=lead.estimated_monthly_revenue or Decimal("0"),
        service_frequency=lead.service_frequency,
        has_contact=bool(lead.phone or lead.email),
    )
    lead.conversion_probability = (Decimal(lead.score) / 100).quantize(
        PROBABILITY_QUANT, rounding=ROUND_HALF_UP
    )


def get_lead(session: Session, lead_id: str) -> Lead:
    lead = session.get(Lead, lead_id)
    if lead is None:
        raise NotFoundError(f"Lead nao encontrado: {lead_id}")
    return lead


def create_lead(session: Session, payload: LeadCreate) -> Lead:
    lead = Lead(**payload.model_dump())
    _apply_score(lead)
    session.add(lead)
    session.flush()
    return lead


def list_leads(session: Session, stage: str | None = None) -> list[Lead]:
    statement = select(Lead).order_by(Lead.created_at.desc())
    if stage:
        statement = statement.where(Lead.stage == stage)
    return list(session.scalars(statement))


def update_lead(session: Session, lead_id: str, payload: LeadUpdate) -> Lead:
    lead = get_lead(session, lead_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(lead, field, value)
    _apply_score(lead)
    session.flush()
    return lead


def change_stage(session: Session, lead_id: str, stage: LeadStage) -> Lead:
    lead = get_lead(session, lead_id)
    if lead.stage in TERMINAL_STAGES:
        raise ConflictError(f"Lead em estado terminal ({lead.stage}) nao pode mudar de estagio")
    lead.stage = stage.value
    session.flush()
    return lead


def add_activity(session: Session, lead_id: str, payload: LeadActivityCreate) -> LeadActivity:
    lead = get_lead(session, lead_id)
    kind = payload.kind.strip().upper()
    if kind not in ACTIVITY_KINDS:
        raise ConflictError(f"Tipo de atividade invalido: {payload.kind}")
    activity = LeadActivity(
        lead_id=lead.id,
        kind=kind,
        summary=payload.summary,
        happened_at=payload.happened_at,
    )
    session.add(activity)
    session.flush()
    return activity


def list_activities(session: Session, lead_id: str) -> list[LeadActivity]:
    get_lead(session, lead_id)
    statement = (
        select(LeadActivity)
        .where(LeadActivity.lead_id == lead_id)
        .order_by(LeadActivity.happened_at.desc())
    )
    return list(session.scalars(statement))


def convert_to_customer(session: Session, lead_id: str) -> Customer:
    lead = get_lead(session, lead_id)
    if lead.converted_customer_id is not None:
        raise ConflictError(f"Lead {lead_id} ja convertido no cliente {lead.converted_customer_id}")
    customer = Customer(
        name=lead.company_name,
        phone=lead.phone,
        email=lead.email,
        city=lead.city,
        segment=lead.segment,
        notes=lead.notes,
    )
    session.add(customer)
    session.flush()
    lead.converted_customer_id = customer.id
    lead.stage = LeadStage.WON.value
    session.flush()
    return customer


def suggest_outreach(session: Session, lead_id: str, settings: Settings) -> OutreachSuggestion:
    lead = get_lead(session, lead_id)
    message: str | None = None
    if settings.openrouter_api_key:
        from app.assistant import generate_text

        prompt = (
            "Escreva uma mensagem curta e profissional de prospeccao comercial, em portugues "
            f"do Brasil, para a empresa {lead.company_name} "
            f"({lead.segment or 'transporte local'}) em {lead.city}. "
            "O remetente e um operador autonomo de fretes com carro de carga e moto. "
            "Nao invente precos nem dados; termine com uma pergunta de baixo compromisso."
        )
        message = generate_text(prompt, settings)
    if message:
        return OutreachSuggestion(message=message, source="llm")
    template = (
        f"Ola, {lead.company_name}! Sou operador de fretes em {lead.city} e atendo entregas "
        "locais e regionais com carro de carga e moto. "
        f"Vi que voces atuam em {lead.segment or 'seu segmento'} e posso ajudar com entregas "
        "urgentes de pecas e documentos. Posso enviar uma tabela de precos por destino?"
    )
    return OutreachSuggestion(message=template, source="template")


# ---------------------------------------------------------------------------
# Feedback pos-servico
# ---------------------------------------------------------------------------
def create_feedback(session: Session, order_id: str, payload: FeedbackCreate) -> CustomerFeedback:
    order = session.get(ServiceOrder, order_id)
    if order is None:
        raise NotFoundError(f"Ordem de servico nao encontrada: {order_id}")
    if order.status not in FEEDBACK_STATUSES:
        raise ConflictError(f"Feedback so e permitido apos a entrega (status={order.status})")
    existing = session.scalar(
        select(CustomerFeedback).where(CustomerFeedback.service_order_id == order.id)
    )
    if existing is not None:
        raise ConflictError(f"OS {order_id} ja possui feedback")
    feedback = CustomerFeedback(
        service_order_id=order.id,
        rating=payload.rating,
        comment=payload.comment,
    )
    session.add(feedback)
    session.flush()
    return feedback


def customer_feedback_summary(session: Session, customer_id: str) -> CustomerFeedbackSummary:
    customer = get_customer(session, customer_id)
    order_ids = (
        select(Quotation.id)
        .join(ServiceOrder, ServiceOrder.quotation_id == Quotation.id)
        .where(Quotation.customer_id == customer.id)
    )
    order_ids = select(ServiceOrder.id).where(ServiceOrder.quotation_id.in_(order_ids))
    feedbacks = list(
        session.scalars(
            select(CustomerFeedback)
            .where(CustomerFeedback.service_order_id.in_(order_ids))
            .order_by(CustomerFeedback.created_at.desc())
        )
    )
    average = None
    if feedbacks:
        average = (Decimal(sum(f.rating for f in feedbacks)) / Decimal(len(feedbacks))).quantize(
            Decimal("0.01")
        )
    return CustomerFeedbackSummary(
        count=len(feedbacks),
        average=average,
        items=[FeedbackRead.model_validate(feedback) for feedback in feedbacks],
    )
