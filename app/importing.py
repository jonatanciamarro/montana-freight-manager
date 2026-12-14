"""Importacao em lote de clientes e leads via CSV (texto, sem persistir arquivo)."""

from __future__ import annotations

import csv
import io
import unicodedata

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import crm as crm_service
from app import customers as customer_service
from app.contracts import (
    CustomerCreate,
    ImportEntity,
    ImportReport,
    ImportRequest,
    ImportRowError,
    LeadCreate,
)
from app.core import DomainError
from app.models import Customer, Lead

MAX_ROWS = 1000

CUSTOMER_ALIASES = {
    "nome": "name",
    "name": "name",
    "telefone": "phone",
    "phone": "phone",
    "email": "email",
    "cidade": "city",
    "city": "city",
    "segmento": "segment",
    "segment": "segment",
    "observacoes": "notes",
    "notes": "notes",
}

LEAD_ALIASES = {
    "empresa": "company_name",
    "company_name": "company_name",
    "company": "company_name",
    "nome": "company_name",
    "contato": "contact_name",
    "contact_name": "contact_name",
    "telefone": "phone",
    "phone": "phone",
    "email": "email",
    "cidade": "city",
    "city": "city",
    "segmento": "segment",
    "segment": "segment",
    "receita_mensal": "estimated_monthly_revenue",
    "estimated_monthly_revenue": "estimated_monthly_revenue",
    "frequencia": "service_frequency",
    "service_frequency": "service_frequency",
    "origem": "source",
    "source": "source",
    "observacoes": "notes",
    "notes": "notes",
}

FREQUENCY_ALIASES = {
    "diario": "DAILY",
    "semanal": "WEEKLY",
    "quinzenal": "BIWEEKLY",
    "mensal": "MONTHLY",
    "ocasional": "OCCASIONAL",
    "daily": "DAILY",
    "weekly": "WEEKLY",
    "biweekly": "BIWEEKLY",
    "monthly": "MONTHLY",
    "occasional": "OCCASIONAL",
}

TEMPLATES = {
    ImportEntity.CUSTOMERS: "nome,telefone,email,cidade,segmento,observacoes\n",
    ImportEntity.LEADS: (
        "empresa,contato,telefone,email,cidade,segmento,receita_mensal,frequencia,"
        "origem,observacoes\n"
    ),
}


def normalize_header(name: str) -> str:
    text = unicodedata.normalize("NFKD", name or "")
    text = text.encode("ascii", "ignore").decode("ascii")
    return text.strip().lower().replace(" ", "_")


def template_csv(entity: ImportEntity) -> str:
    return TEMPLATES[entity]


def _parse_rows(csv_text: str, aliases: dict[str, str]) -> list[tuple[int, dict]]:
    reader = csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff")))
    if not reader.fieldnames:
        raise DomainError("CSV sem cabecalho")
    mapping = {header: aliases.get(normalize_header(header)) for header in reader.fieldnames}
    if not any(mapping.values()):
        raise DomainError(
            "CSV sem colunas reconhecidas. Cabeçalho esperado: " + ", ".join(sorted(set(aliases)))
        )
    rows: list[tuple[int, dict]] = []
    for line, raw in enumerate(reader, start=2):
        data: dict = {}
        for header, value in raw.items():
            field = mapping.get(header) if header else None
            if field:
                cleaned = (value or "").strip()
                data[field] = cleaned or None
        if any(value is not None for value in data.values()):
            rows.append((line, data))
    return rows[:MAX_ROWS]


def _first_error(exc: ValidationError) -> tuple[str | None, str]:
    detail = exc.errors()[0]
    field = str(detail["loc"][0]) if detail.get("loc") else None
    return field, str(detail.get("msg", "valor invalido"))


def import_csv(session: Session, payload: ImportRequest) -> ImportReport:
    if payload.entity == ImportEntity.CUSTOMERS:
        return _import_customers(session, payload)
    return _import_leads(session, payload)


def _import_customers(session: Session, payload: ImportRequest) -> ImportReport:
    rows = _parse_rows(payload.csv_text, CUSTOMER_ALIASES)
    existing = list(session.scalars(select(Customer)))
    names = {customer.name.strip().lower() for customer in existing}
    phones = {customer.phone for customer in existing if customer.phone}

    created = skipped = failed = 0
    errors: list[ImportRowError] = []
    for line, data in rows:
        try:
            model = CustomerCreate(**data)
        except ValidationError as exc:
            field, message = _first_error(exc)
            errors.append(ImportRowError(line=line, field=field, message=message))
            failed += 1
            continue
        duplicate = model.name.strip().lower() in names or (
            model.phone is not None and model.phone in phones
        )
        if payload.skip_duplicates and duplicate:
            skipped += 1
            continue
        customer_service.create_customer(session, model)
        names.add(model.name.strip().lower())
        if model.phone:
            phones.add(model.phone)
        created += 1
    return ImportReport(
        entity=payload.entity,
        total=len(rows),
        created=created,
        skipped=skipped,
        failed=failed,
        errors=errors,
    )


def _import_leads(session: Session, payload: ImportRequest) -> ImportReport:
    rows = _parse_rows(payload.csv_text, LEAD_ALIASES)
    existing = list(session.scalars(select(Lead)))
    names = {lead.company_name.strip().lower() for lead in existing}
    phones = {lead.phone for lead in existing if lead.phone}

    created = skipped = failed = 0
    errors: list[ImportRowError] = []
    for line, data in rows:
        frequency = data.get("service_frequency")
        if frequency:
            data["service_frequency"] = FREQUENCY_ALIASES.get(
                normalize_header(str(frequency)), str(frequency).upper()
            )
        try:
            model = LeadCreate(**data)
        except ValidationError as exc:
            field, message = _first_error(exc)
            errors.append(ImportRowError(line=line, field=field, message=message))
            failed += 1
            continue
        duplicate = model.company_name.strip().lower() in names or (
            model.phone is not None and model.phone in phones
        )
        if payload.skip_duplicates and duplicate:
            skipped += 1
            continue
        crm_service.create_lead(session, model)
        names.add(model.company_name.strip().lower())
        if model.phone:
            phones.add(model.phone)
        created += 1
    return ImportReport(
        entity=payload.entity,
        total=len(rows),
        created=created,
        skipped=skipped,
        failed=failed,
        errors=errors,
    )
