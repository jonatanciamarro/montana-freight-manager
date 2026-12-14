"""Assistente de IA: contexto agregado (sem PII) + LLM com fallback local."""

from __future__ import annotations

import json

import httpx
from sqlalchemy.orm import Session

from app.contracts import AssistantAnswer
from app.core import Settings
from app.finance import build_dashboard

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def build_context(session: Session) -> dict:
    """Resumo do negocio para o LLM. Nunca inclui telefone, e-mail, documento ou nome de contato."""
    from app import crm as crm_service
    from app import fleet as fleet_service
    from app import orders as order_service

    dashboard = build_dashboard(session)
    vehicles = fleet_service.list_vehicles(session)
    orders = order_service.list_orders(session)
    leads = crm_service.list_leads(session)

    leads_by_stage: dict[str, int] = {}
    for lead in leads:
        leads_by_stage[lead.stage] = leads_by_stage.get(lead.stage, 0) + 1

    return {
        "financeiro": {
            "receita_total": str(dashboard.revenue_total),
            "despesas_total": str(dashboard.expenses_total),
            "contribuicao_total": str(dashboard.contribution_total),
            "receita_mes": str(dashboard.revenue_month),
            "despesas_mes": str(dashboard.expenses_month),
            "contribuicao_mes": str(dashboard.contribution_month),
            "a_receber": str(dashboard.outstanding_receivables),
        },
        "veiculos": [
            {
                "nome": f"{vehicle.make} {vehicle.model}",
                "tipo": vehicle.kind,
                "consumo_min_km_l": str(vehicle.consumption_km_per_l_min),
                "consumo_max_km_l": str(vehicle.consumption_km_per_l_max),
                "preco_combustivel": str(vehicle.fuel_price_per_l),
            }
            for vehicle in vehicles
        ],
        "ordens": [
            {
                "status": order.status,
                "preco": str(order.price),
                "distancia_km": str(order.actual_distance_km or ""),
            }
            for order in orders
        ],
        "ordens_por_status": dashboard.services_by_status,
        "leads_por_estagio": leads_by_stage,
    }


def _resolve_model(settings: Settings) -> str:
    raw = (settings.assistant_model or "openrouter/auto").strip()
    return raw.removeprefix("openrouter/")


def _chat(system: str, user: str, settings: Settings) -> str | None:
    if not settings.openrouter_api_key:
        return None
    payload = {
        "model": _resolve_model(settings),
        "temperature": 0,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    try:
        response = httpx.post(
            OPENROUTER_URL,
            headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
            json=payload,
            timeout=20,
        )
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"]
        return content.strip() if isinstance(content, str) and content.strip() else None
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
        return None


def generate_text(prompt: str, settings: Settings) -> str | None:
    system = (
        "Voce e um assistente comercial de um operador de fretes. Responda em portugues "
        "do Brasil, de forma curta, profissional e sem inventar dados."
    )
    return _chat(system, prompt, settings)


def _call_llm(question: str, context: dict, settings: Settings) -> str | None:
    system = (
        "Voce e o gerente virtual de uma operacao de fretes. Responda em portugues do Brasil "
        "usando SOMENTE os dados do contexto. Distinga valores confirmados de estimativas; se "
        "faltar dado, diga o que falta. Nunca invente numeros."
    )
    user = (
        f"Pergunta: {question}\n\n"
        f"Contexto JSON:\n{json.dumps(context, ensure_ascii=False, default=str)}"
    )
    return _chat(system, user, settings)


def _local_answer(question: str, context: dict) -> str:
    finance = context["financeiro"]
    vehicles = context["veiculos"]
    orders = context["ordens"]
    leads = context["leads_por_estagio"]
    return (
        "Resumo local do negocio: "
        f"receita total R$ {finance['receita_total']}, despesas R$ {finance['despesas_total']}, "
        f"contribuicao R$ {finance['contribuicao_total']}, a receber R$ {finance['a_receber']}. "
        f"Veiculos cadastrados: {len(vehicles)}; ordens de servico: {len(orders)}; "
        f"leads: {sum(leads.values())}. "
        f"Pergunta registrada: {question[:120]}"
    )


def ask(session: Session, question: str, settings: Settings) -> AssistantAnswer:
    context = build_context(session)
    answer = _call_llm(question, context, settings)
    if answer:
        return AssistantAnswer(answer=answer, source="llm", model=_resolve_model(settings))
    return AssistantAnswer(answer=_local_answer(question, context), source="local", model=None)
