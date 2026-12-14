"""Recibos de pagamento em PDF."""

from __future__ import annotations

from fpdf import FPDF
from sqlalchemy.orm import Session

from app.core import NotFoundError, Settings, utcnow
from app.models import Customer, Payment, ServiceOrder

METHOD_LABELS = {
    "PIX": "PIX",
    "CASH": "Dinheiro",
    "CARD": "Cartao",
    "TRANSFER": "Transferencia bancaria",
}


def _latin(text: str) -> str:
    return str(text).encode("latin-1", "replace").decode("latin-1")


def _brl(value: object) -> str:
    return f"R$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def render_payment_receipt(session: Session, payment_id: str, settings: Settings) -> bytes:
    payment = session.get(Payment, payment_id)
    if payment is None:
        raise NotFoundError(f"Pagamento nao encontrado: {payment_id}")
    order = session.get(ServiceOrder, payment.service_order_id)
    quotation = order.quotation if order is not None else None
    customer = session.get(Customer, quotation.customer_id) if quotation else None

    pdf = FPDF()
    pdf.set_title(_latin("Recibo de Pagamento"))
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, _latin(settings.business_name), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(
        0,
        6,
        _latin(f"{settings.business_city} - {utcnow():%d/%m/%Y}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(
        0,
        10,
        _latin(f"RECIBO DE PAGAMENTO No {payment.id[:8].upper()}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(2)

    pdf.set_font("Helvetica", "", 11)
    body = (
        f"Recebi(emos) de {customer.name if customer else 'cliente'} a importancia de "
        f"{_brl(payment.amount)} referente ao servico de transporte"
    )
    if order is not None:
        body += f" (OS {order.id[:8].upper()})"
    body += f", pago via {METHOD_LABELS.get(payment.method, payment.method)}."
    pdf.multi_cell(0, 7, _latin(body), new_x="LMARGIN", new_y="NEXT")

    pdf.ln(2)
    pdf.multi_cell(0, 7, _latin(f"Valor: {_brl(payment.amount)}"), new_x="LMARGIN", new_y="NEXT")
    pdf.multi_cell(
        0,
        7,
        _latin(f"Data do pagamento: {payment.received_at:%d/%m/%Y %H:%M}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    if payment.note:
        pdf.multi_cell(0, 7, _latin(f"Observacao: {payment.note}"), new_x="LMARGIN", new_y="NEXT")

    pdf.ln(4)
    pdf.multi_cell(
        0, 7, _latin("Para clareza, firmo o presente recibo."), new_x="LMARGIN", new_y="NEXT"
    )
    pdf.ln(18)
    pdf.cell(0, 6, _latin("_______________________________"), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(
        0,
        6,
        _latin(f"{settings.business_name} - operador"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(6)
    pdf.set_font("Helvetica", "I", 8)
    pdf.multi_cell(
        0,
        5,
        _latin("Este recibo comprova o pagamento e nao substitui documento fiscal."),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    return bytes(pdf.output())
