"""Relatorios exportaveis em CSV e PDF (registry extensivel)."""

from __future__ import annotations

import csv
import io
from collections.abc import Callable
from dataclasses import dataclass

from fpdf import FPDF
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.contracts import ReportInfo
from app.core import NotFoundError
from app.models import Customer, Payment, ServiceExpense, ServiceOrder, Vehicle

FORMATS = ("csv", "pdf")


@dataclass(frozen=True)
class ReportSpec:
    name: str
    title: str
    columns: tuple[str, ...]
    loader: Callable[[Session], list[list[str]]]


def _services(session: Session) -> list[list[str]]:
    rows: list[list[str]] = []
    for order in session.scalars(select(ServiceOrder).order_by(ServiceOrder.created_at)):
        quotation = order.quotation
        customer = session.get(Customer, quotation.customer_id)
        vehicle = session.get(Vehicle, quotation.vehicle_id)
        rows.append(
            [
                order.id,
                order.status,
                str(order.price),
                customer.name if customer else "",
                f"{vehicle.make} {vehicle.model}" if vehicle else "",
                quotation.origin,
                quotation.destination,
                str(order.actual_distance_km or ""),
                str(order.delivered_at or ""),
            ]
        )
    return rows


def _finance(session: Session) -> list[list[str]]:
    rows: list[list[str]] = []
    for payment in session.scalars(select(Payment).order_by(Payment.received_at)):
        rows.append(
            [
                "pagamento",
                payment.service_order_id,
                str(payment.amount),
                str(payment.received_at),
                payment.method,
            ]
        )
    for expense in session.scalars(select(ServiceExpense).order_by(ServiceExpense.paid_at)):
        rows.append(
            [
                "despesa",
                expense.service_order_id,
                str(expense.amount),
                str(expense.paid_at),
                expense.category,
            ]
        )
    return rows


def _customers(session: Session) -> list[list[str]]:
    return [
        [
            customer.id,
            customer.name,
            customer.city,
            customer.segment or "",
            str(customer.payment_terms_days),
            "ativa" if customer.active else "inativa",
        ]
        for customer in session.scalars(select(Customer).order_by(Customer.name))
    ]


def _vehicles(session: Session) -> list[list[str]]:
    return [
        [
            vehicle.id,
            vehicle.kind,
            vehicle.make,
            vehicle.model,
            str(vehicle.year),
            str(vehicle.consumption_km_per_l_min),
            str(vehicle.consumption_km_per_l_max),
            str(vehicle.fuel_price_per_l),
            "ativo" if vehicle.active else "inativo",
        ]
        for vehicle in session.scalars(select(Vehicle).order_by(Vehicle.make))
    ]


SPECS: tuple[ReportSpec, ...] = (
    ReportSpec(
        "services",
        "Ordens de servico",
        (
            "id",
            "status",
            "preco",
            "cliente",
            "veiculo",
            "origem",
            "destino",
            "distancia_real_km",
            "entregue_em",
        ),
        _services,
    ),
    ReportSpec(
        "finance",
        "Financeiro (pagamentos e despesas)",
        ("tipo", "os_id", "valor", "data", "categoria_ou_metodo"),
        _finance,
    ),
    ReportSpec(
        "customers",
        "Clientes",
        ("id", "nome", "cidade", "segmento", "prazo_pagamento_dias", "situacao"),
        _customers,
    ),
    ReportSpec(
        "vehicles",
        "Veiculos",
        (
            "id",
            "tipo",
            "marca",
            "modelo",
            "ano",
            "consumo_min_km_l",
            "consumo_max_km_l",
            "preco_combustivel",
            "situacao",
        ),
        _vehicles,
    ),
)
REPORTS = {spec.name: spec for spec in SPECS}


def get_spec(name: str) -> ReportSpec:
    spec = REPORTS.get(name)
    if spec is None:
        raise NotFoundError(f"Relatorio desconhecido: {name}")
    return spec


def list_reports() -> list[ReportInfo]:
    return [ReportInfo(name=spec.name, title=spec.title, formats=list(FORMATS)) for spec in SPECS]


def render_csv(session: Session, name: str) -> str:
    spec = get_spec(name)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(spec.columns)
    writer.writerows(spec.loader(session))
    return buffer.getvalue()


def _latin(text: str) -> str:
    return str(text).encode("latin-1", "replace").decode("latin-1")


def render_pdf(session: Session, name: str) -> bytes:
    spec = get_spec(name)
    rows = spec.loader(session)
    pdf = FPDF()
    pdf.set_title(_latin(spec.title))
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 10, _latin(spec.title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 8)
    pdf.multi_cell(0, 5, _latin(" | ".join(spec.columns)), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8)
    for row in rows:
        pdf.multi_cell(
            0,
            5,
            _latin(" | ".join(str(value) for value in row)),
            new_x="LMARGIN",
            new_y="NEXT",
        )
    return bytes(pdf.output())
