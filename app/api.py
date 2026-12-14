"""Camada HTTP (FastAPI) do Montana Freight Manager."""

from __future__ import annotations

import json
from collections.abc import Iterator
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import assistant as assistant_service
from app import contracts_b2b as contracts_service
from app import crm as crm_service
from app import customers as customer_service
from app import finance as finance_service
from app import fleet as fleet_service
from app import fleet_ops as fleet_ops_service
from app import importing as importing_service
from app import intelligence as intelligence_service
from app import marketing as marketing_service
from app import orders as order_service
from app import receipts as receipts_service
from app import reports as reports_service
from app import routing as routing_service
from app.contracts import (
    AssistantAnswer,
    AssistantQuestion,
    ConsumptionRead,
    ContactCreated,
    ContactRequest,
    ContractCreate,
    ContractRadar,
    ContractRead,
    ContractUpdate,
    CustomerCreate,
    CustomerFeedbackSummary,
    CustomerRead,
    CustomerUpdate,
    DashboardRead,
    DeliveryInput,
    ExecutionUpdate,
    ExpenseCreate,
    ExpenseRead,
    FeedbackCreate,
    FeedbackRead,
    FuelRecordCreate,
    FuelRecordRead,
    ImportEntity,
    ImportReport,
    ImportRequest,
    IntelligenceOverview,
    LeadActivityCreate,
    LeadActivityRead,
    LeadCreate,
    LeadRead,
    LeadStageUpdate,
    LeadUpdate,
    LoginRequest,
    MaintenanceAlert,
    MaintenanceCreate,
    MaintenanceRead,
    MaintenanceRuleRead,
    MarketingAnalytics,
    MarketingCatalog,
    MarketingMessage,
    MarketingMessageRequest,
    OutreachSuggestion,
    PaymentCreate,
    PaymentRead,
    QuotationCreate,
    QuotationRead,
    ReportInfo,
    RetentionReport,
    RouteQuote,
    RouteQuoteRequest,
    ServiceContribution,
    ServiceOrderRead,
    SessionUser,
    StatusHistoryRead,
    VehicleCreate,
    VehicleRead,
    VehicleUpdate,
)
from app.core import (
    SESSION_COOKIE,
    AuthError,
    NotFoundError,
    RateLimitError,
    Settings,
    create_session_token,
    verify_password,
    verify_session_token,
)
from app.models import AuditLog, Customer, LandingView, User

router = APIRouter(prefix="/api")
public_router = APIRouter()


# ---------------------------------------------------------------------------
# Dependencias
# ---------------------------------------------------------------------------
def get_session(request: Request) -> Iterator[Session]:
    session: Session = request.app.state.session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def require_user(
    request: Request,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> str:
    token = request.cookies.get(SESSION_COOKIE)
    username = verify_session_token(token, settings.session_secret) if token else None
    if not username:
        raise AuthError("Sessao invalida ou expirada")
    user = session.scalar(select(User).where(User.username == username))
    if user is None:
        raise AuthError("Usuario nao encontrado")
    return user.username


def _audit(
    session: Session,
    entity: str,
    entity_id: str,
    action: str,
    actor: str,
    payload: dict | None = None,
) -> None:
    session.add(
        AuditLog(
            entity=entity,
            entity_id=entity_id,
            action=action,
            actor=actor,
            payload=json.dumps(payload, ensure_ascii=False, default=str) if payload else None,
        )
    )


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
@router.post("/auth/login", response_model=SessionUser)
def login(
    payload: LoginRequest,
    response: Response,
    request: Request,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> SessionUser:
    limiter = request.app.state.login_limiter
    key = payload.username.strip().lower()
    if limiter.is_blocked(key):
        raise RateLimitError("Muitas tentativas de login. Tente novamente em alguns minutos.")
    user = session.scalar(select(User).where(User.username == payload.username))
    if user is None or not verify_password(payload.password, user.password_hash):
        limiter.register_failure(key)
        raise AuthError("Credenciais invalidas")
    limiter.reset(key)
    token = create_session_token(user.username, settings.session_secret, settings.session_ttl_hours)
    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.session_ttl_hours * 3600,
    )
    return SessionUser(username=user.username)


@router.post("/auth/logout", status_code=204)
def logout(response: Response, _user: str = Depends(require_user)) -> None:
    response.delete_cookie(SESSION_COOKIE)


@router.get("/auth/me", response_model=SessionUser)
def me(username: str = Depends(require_user)) -> SessionUser:
    return SessionUser(username=username)


# ---------------------------------------------------------------------------
# Frota
# ---------------------------------------------------------------------------
@router.get("/vehicles", response_model=list[VehicleRead])
def list_vehicles(session: Session = Depends(get_session), _user: str = Depends(require_user)):
    return fleet_service.list_vehicles(session)


@router.post("/vehicles", response_model=VehicleRead, status_code=201)
def create_vehicle(
    payload: VehicleCreate,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    vehicle = fleet_service.create_vehicle(session, payload)
    _audit(session, "vehicle", vehicle.id, "create", user)
    return vehicle


@router.get("/vehicles/{vehicle_id}", response_model=VehicleRead)
def get_vehicle(
    vehicle_id: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return fleet_service.get_vehicle(session, vehicle_id)


@router.patch("/vehicles/{vehicle_id}", response_model=VehicleRead)
def update_vehicle(
    vehicle_id: str,
    payload: VehicleUpdate,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    vehicle = fleet_service.update_vehicle(session, vehicle_id, payload)
    _audit(session, "vehicle", vehicle.id, "update", user, payload.model_dump(exclude_unset=True))
    return vehicle


@router.delete("/vehicles/{vehicle_id}", status_code=204)
def delete_vehicle(
    vehicle_id: str,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
) -> None:
    fleet_service.deactivate_vehicle(session, vehicle_id)
    _audit(session, "vehicle", vehicle_id, "deactivate", user)


# ---------------------------------------------------------------------------
# Clientes
# ---------------------------------------------------------------------------
@router.get("/customers", response_model=list[CustomerRead])
def list_customers(session: Session = Depends(get_session), _user: str = Depends(require_user)):
    return customer_service.list_customers(session)


@router.post("/customers", response_model=CustomerRead, status_code=201)
def create_customer(
    payload: CustomerCreate,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    customer = customer_service.create_customer(session, payload)
    _audit(session, "customer", customer.id, "create", user)
    return customer


@router.get("/customers/{customer_id}", response_model=CustomerRead)
def get_customer(
    customer_id: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return customer_service.get_customer(session, customer_id)


@router.patch("/customers/{customer_id}", response_model=CustomerRead)
def update_customer(
    customer_id: str,
    payload: CustomerUpdate,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    customer = customer_service.update_customer(session, customer_id, payload)
    _audit(session, "customer", customer.id, "update", user, payload.model_dump(exclude_unset=True))
    return customer


@router.delete("/customers/{customer_id}", status_code=204)
def delete_customer(
    customer_id: str,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
) -> None:
    customer_service.deactivate_customer(session, customer_id)
    _audit(session, "customer", customer_id, "deactivate", user)


# ---------------------------------------------------------------------------
# Cotacoes
# ---------------------------------------------------------------------------
@router.get("/quotations", response_model=list[QuotationRead])
def list_quotations(session: Session = Depends(get_session), _user: str = Depends(require_user)):
    return order_service.list_quotations(session)


@router.post("/quotations", response_model=QuotationRead, status_code=201)
def create_quotation(
    payload: QuotationCreate,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    quotation = order_service.create_quotation(session, payload)
    _audit(session, "quotation", quotation.id, "create", user)
    return quotation


@router.post("/quotations/{quotation_id}/send", response_model=QuotationRead)
def send_quotation(
    quotation_id: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return order_service.send_quotation(session, quotation_id)


@router.post("/quotations/{quotation_id}/reject", response_model=QuotationRead)
def reject_quotation(
    quotation_id: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return order_service.reject_quotation(session, quotation_id)


@router.post("/quotations/{quotation_id}/accept", response_model=ServiceOrderRead, status_code=201)
def accept_quotation(
    quotation_id: str,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    order = order_service.accept_quotation(session, quotation_id)
    _audit(session, "service_order", order.id, "create", user, {"quotation_id": quotation_id})
    return order


# ---------------------------------------------------------------------------
# Ordens de servico
# ---------------------------------------------------------------------------
@router.get("/service-orders", response_model=list[ServiceOrderRead])
def list_orders(session: Session = Depends(get_session), _user: str = Depends(require_user)):
    return order_service.list_orders(session)


@router.get("/service-orders/{order_id}", response_model=ServiceOrderRead)
def get_order(
    order_id: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return order_service.get_order(session, order_id)


@router.patch("/service-orders/{order_id}/execution", response_model=ServiceOrderRead)
def update_execution(
    order_id: str,
    payload: ExecutionUpdate,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return order_service.update_execution(session, order_id, payload)


@router.post("/service-orders/{order_id}/deliver", response_model=ServiceOrderRead)
def deliver(
    order_id: str,
    payload: DeliveryInput,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    order = order_service.deliver(session, order_id, payload)
    _audit(
        session, "service_order", order.id, "deliver", user, {"proof": payload.proof_of_delivery}
    )
    return order


def _make_transition(action_name: str, action) -> None:
    def endpoint(
        order_id: str,
        session: Session = Depends(get_session),
        user: str = Depends(require_user),
    ):
        order = action(session, order_id)
        _audit(session, "service_order", order.id, f"status:{order.status}", user)
        return order

    endpoint.__name__ = f"{action_name}_service_order"
    router.post(f"/service-orders/{{order_id}}/{action_name}", response_model=ServiceOrderRead)(
        endpoint
    )


_make_transition("schedule", order_service.schedule)
_make_transition("start", order_service.start)
_make_transition("pickup", order_service.pickup)
_make_transition("awaiting-payment", order_service.awaiting_payment)
_make_transition("close", order_service.close)
_make_transition("cancel", order_service.cancel)
_make_transition("fail", order_service.fail)


@router.get("/service-orders/{order_id}/history", response_model=list[StatusHistoryRead])
def order_history(
    order_id: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return order_service.history(session, order_id)


# ---------------------------------------------------------------------------
# Financeiro
# ---------------------------------------------------------------------------
@router.post("/service-orders/{order_id}/expenses", response_model=ExpenseRead, status_code=201)
def create_expense(
    order_id: str,
    payload: ExpenseCreate,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    expense = finance_service.register_expense(session, order_id, payload)
    _audit(
        session,
        "expense",
        expense.id,
        "create",
        user,
        {"service_order_id": order_id, "amount": str(payload.amount)},
    )
    return expense


@router.get("/service-orders/{order_id}/expenses", response_model=list[ExpenseRead])
def list_expenses(
    order_id: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return finance_service.list_expenses(session, order_id)


@router.post("/service-orders/{order_id}/payments", response_model=PaymentRead, status_code=201)
def create_payment(
    order_id: str,
    payload: PaymentCreate,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    payment = finance_service.register_payment(session, order_id, payload)
    _audit(
        session,
        "payment",
        payment.id,
        "create",
        user,
        {"service_order_id": order_id, "amount": str(payload.amount)},
    )
    return payment


@router.get("/service-orders/{order_id}/payments", response_model=list[PaymentRead])
def list_payments(
    order_id: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return finance_service.list_payments(session, order_id)


@router.get("/service-orders/{order_id}/contribution", response_model=ServiceContribution)
def order_contribution(
    order_id: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return finance_service.service_contribution(session, order_id)


@router.get("/dashboard", response_model=DashboardRead)
def dashboard(session: Session = Depends(get_session), _user: str = Depends(require_user)):
    return finance_service.build_dashboard(session)


# ---------------------------------------------------------------------------
# CRM / Leads
# ---------------------------------------------------------------------------
@router.get("/leads", response_model=list[LeadRead])
def list_leads(
    stage: str | None = None,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return crm_service.list_leads(session, stage)


@router.post("/leads", response_model=LeadRead, status_code=201)
def create_lead(
    payload: LeadCreate,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    lead = crm_service.create_lead(session, payload)
    _audit(session, "lead", lead.id, "create", user)
    return lead


@router.get("/leads/{lead_id}", response_model=LeadRead)
def get_lead(
    lead_id: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return crm_service.get_lead(session, lead_id)


@router.patch("/leads/{lead_id}", response_model=LeadRead)
def update_lead(
    lead_id: str,
    payload: LeadUpdate,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    lead = crm_service.update_lead(session, lead_id, payload)
    _audit(session, "lead", lead.id, "update", user)
    return lead


@router.post("/leads/{lead_id}/stage", response_model=LeadRead)
def change_lead_stage(
    lead_id: str,
    payload: LeadStageUpdate,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    lead = crm_service.change_stage(session, lead_id, payload.stage)
    _audit(session, "lead", lead.id, f"stage:{lead.stage}", user)
    return lead


@router.post("/leads/{lead_id}/activities", response_model=LeadActivityRead, status_code=201)
def create_lead_activity(
    lead_id: str,
    payload: LeadActivityCreate,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return crm_service.add_activity(session, lead_id, payload)


@router.get("/leads/{lead_id}/activities", response_model=list[LeadActivityRead])
def list_lead_activities(
    lead_id: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return crm_service.list_activities(session, lead_id)


@router.post("/leads/{lead_id}/convert", response_model=CustomerRead, status_code=201)
def convert_lead(
    lead_id: str,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    customer = crm_service.convert_to_customer(session, lead_id)
    _audit(session, "lead", lead_id, f"convert:{customer.id}", user)
    return customer


@router.post("/leads/{lead_id}/outreach", response_model=OutreachSuggestion)
def lead_outreach(
    lead_id: str,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
    _user: str = Depends(require_user),
):
    return crm_service.suggest_outreach(session, lead_id, settings)


# ---------------------------------------------------------------------------
# Frota: combustivel, manutencao e alertas
# ---------------------------------------------------------------------------
@router.post("/vehicles/{vehicle_id}/fuel", response_model=FuelRecordRead, status_code=201)
def create_fuel_record(
    vehicle_id: str,
    payload: FuelRecordCreate,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    record = fleet_ops_service.add_fuel_record(session, vehicle_id, payload)
    _audit(session, "fuel_record", record.id, "create", user)
    return record


@router.get("/vehicles/{vehicle_id}/fuel", response_model=list[FuelRecordRead])
def list_fuel_records(
    vehicle_id: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return fleet_ops_service.list_fuel_records(session, vehicle_id)


@router.get("/vehicles/{vehicle_id}/consumption", response_model=ConsumptionRead)
def vehicle_consumption(
    vehicle_id: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return fleet_ops_service.calibrate_consumption(session, vehicle_id)


@router.post("/vehicles/{vehicle_id}/maintenance", response_model=MaintenanceRead, status_code=201)
def create_maintenance(
    vehicle_id: str,
    payload: MaintenanceCreate,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    record = fleet_ops_service.add_maintenance(session, vehicle_id, payload)
    _audit(session, "maintenance", record.id, "create", user)
    return record


@router.get("/vehicles/{vehicle_id}/maintenance", response_model=list[MaintenanceRead])
def list_maintenance(
    vehicle_id: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return fleet_ops_service.list_maintenance(session, vehicle_id)


@router.get("/vehicles/{vehicle_id}/alerts", response_model=list[MaintenanceAlert])
def vehicle_alerts(
    vehicle_id: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return fleet_ops_service.vehicle_alerts(session, vehicle_id)


@router.get("/maintenance-rules", response_model=list[MaintenanceRuleRead])
def maintenance_rules(session: Session = Depends(get_session), _user: str = Depends(require_user)):
    return fleet_ops_service.rules_as_read(session)


# ---------------------------------------------------------------------------
# Rotas (Qualp)
# ---------------------------------------------------------------------------
@router.post("/routes/quote", response_model=RouteQuote)
def route_quote(
    payload: RouteQuoteRequest,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
    _user: str = Depends(require_user),
):
    vehicle = fleet_service.get_vehicle(session, str(payload.vehicle_id))
    return routing_service.quote_route(
        vehicle, payload.origin, payload.destination, payload.round_trip, settings
    )


# ---------------------------------------------------------------------------
# Assistente de IA
# ---------------------------------------------------------------------------
@router.post("/assistant/ask", response_model=AssistantAnswer)
def ask_assistant(
    payload: AssistantQuestion,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
    _user: str = Depends(require_user),
):
    return assistant_service.ask(session, payload.question, settings)


# ---------------------------------------------------------------------------
# Contratos recorrentes (P2)
# ---------------------------------------------------------------------------
@router.get("/contracts/radar", response_model=ContractRadar)
def contracts_radar(session: Session = Depends(get_session), _user: str = Depends(require_user)):
    return contracts_service.contract_radar(session)


@router.get("/contracts", response_model=list[ContractRead])
def list_contracts(session: Session = Depends(get_session), _user: str = Depends(require_user)):
    return contracts_service.list_contracts(session)


@router.post("/contracts", response_model=ContractRead, status_code=201)
def create_contract(
    payload: ContractCreate,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    contract = contracts_service.create_contract(session, payload)
    _audit(session, "contract", contract.id, "create", user)
    return contract


@router.get("/contracts/{contract_id}", response_model=ContractRead)
def get_contract(
    contract_id: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return contracts_service.get_contract(session, contract_id)


@router.patch("/contracts/{contract_id}", response_model=ContractRead)
def update_contract(
    contract_id: str,
    payload: ContractUpdate,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    contract = contracts_service.update_contract(session, contract_id, payload)
    _audit(session, "contract", contract.id, "update", user)
    return contract


@router.post(
    "/contracts/{contract_id}/generate-order",
    response_model=ServiceOrderRead,
    status_code=201,
)
def generate_contract_order(
    contract_id: str,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    order = contracts_service.generate_order(session, contract_id)
    _audit(session, "service_order", order.id, f"contract:{contract_id}", user)
    return order


# ---------------------------------------------------------------------------
# Feedback pos-servico (P2)
# ---------------------------------------------------------------------------
@router.post("/service-orders/{order_id}/feedback", response_model=FeedbackRead, status_code=201)
def create_feedback(
    order_id: str,
    payload: FeedbackCreate,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return crm_service.create_feedback(session, order_id, payload)


@router.get("/customers/{customer_id}/feedback", response_model=CustomerFeedbackSummary)
def customer_feedback(
    customer_id: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    return crm_service.customer_feedback_summary(session, customer_id)


# ---------------------------------------------------------------------------
# Inteligencia e retencao (P2)
# ---------------------------------------------------------------------------
@router.get("/intelligence/overview", response_model=IntelligenceOverview)
def intelligence_overview(
    narrative: bool = False,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
    _user: str = Depends(require_user),
):
    return intelligence_service.build_overview(session, settings, narrative=narrative)


@router.get("/intelligence/retention", response_model=RetentionReport)
def intelligence_retention(
    session: Session = Depends(get_session), _user: str = Depends(require_user)
):
    return intelligence_service.build_retention(session)


# ---------------------------------------------------------------------------
# Relatorios (P2)
# ---------------------------------------------------------------------------
@router.get("/reports", response_model=list[ReportInfo])
def list_reports(_user: str = Depends(require_user)):
    return reports_service.list_reports()


@router.get("/reports/{report_ref}")
def download_report(
    report_ref: str,
    session: Session = Depends(get_session),
    _user: str = Depends(require_user),
):
    name, _, report_format = report_ref.rpartition(".")
    if not name or report_format not in reports_service.FORMATS:
        raise NotFoundError(f"Relatorio desconhecido: {report_ref}")
    if report_format == "csv":
        content = reports_service.render_csv(session, name)
        return Response(
            content=content.encode("utf-8-sig"),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{name}.csv"'},
        )
    pdf_bytes = reports_service.render_pdf(session, name)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}.pdf"'},
    )


# ---------------------------------------------------------------------------
# Marketing (P3b)
# ---------------------------------------------------------------------------
@router.get("/marketing/catalog", response_model=MarketingCatalog)
def marketing_catalog(
    settings: Settings = Depends(get_settings), _user: str = Depends(require_user)
):
    return marketing_service.catalog(settings)


@router.post("/marketing/message", response_model=MarketingMessage)
def marketing_message(
    payload: MarketingMessageRequest,
    settings: Settings = Depends(get_settings),
    _user: str = Depends(require_user),
):
    return marketing_service.generate_message(payload, settings)


@router.get("/marketing/flyer.pdf")
def marketing_flyer(settings: Settings = Depends(get_settings), _user: str = Depends(require_user)):
    return Response(
        content=marketing_service.render_flyer_pdf(settings),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="montana-freight.pdf"'},
    )


@router.get("/marketing/analytics", response_model=MarketingAnalytics)
def marketing_analytics(
    session: Session = Depends(get_session), _user: str = Depends(require_user)
):
    return marketing_service.analytics(session)


# ---------------------------------------------------------------------------
# Importacao em lote e recibos (P4a)
# ---------------------------------------------------------------------------
@router.post("/import", response_model=ImportReport)
def import_data(
    payload: ImportRequest,
    session: Session = Depends(get_session),
    user: str = Depends(require_user),
):
    report = importing_service.import_csv(session, payload)
    _audit(
        session,
        "import",
        payload.entity.value,
        "import",
        user,
        {
            "created": report.created,
            "skipped": report.skipped,
            "failed": report.failed,
        },
    )
    return report


@router.get("/import/template.csv")
def import_template(entity: ImportEntity, _user: str = Depends(require_user)):
    content = importing_service.template_csv(entity).encode("utf-8-sig")
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="modelo-{entity.value}.csv"'},
    )


@router.get("/payments/{payment_id}/receipt.pdf")
def payment_receipt(
    payment_id: str,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
    _user: str = Depends(require_user),
):
    data = receipts_service.render_payment_receipt(session, payment_id, settings)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="recibo-{payment_id[:8]}.pdf"'},
    )


# ---------------------------------------------------------------------------
# Rotas publicas: landing page e captura de contato (sem sessao)
# ---------------------------------------------------------------------------
@public_router.get("/site", response_class=HTMLResponse)
def landing_site(
    ref: str | None = None,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
):
    session.add(LandingView(path="/site"))
    return HTMLResponse(marketing_service.render_landing(settings, ref=ref))


@public_router.post("/site/contact", response_model=ContactCreated, status_code=201)
def landing_contact(
    payload: ContactRequest,
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
):
    if payload.website:
        # Honeypot: bots recebem sucesso silencioso, nada e gravado.
        response.status_code = 200
        return ContactCreated(status="ok", lead_id=None)

    limiter = request.app.state.contact_limiter
    key = request.client.host if request.client else "unknown"
    if limiter.is_blocked(key):
        raise RateLimitError("Muitos contatos em sequencia. Aguarde alguns minutos.")
    limiter.register_failure(key)

    referred_by = None
    source = "landing"
    if payload.ref:
        customer = session.scalar(
            select(Customer).where(Customer.referral_code == payload.ref.strip().upper())
        )
        if customer is not None:
            referred_by = customer.id
            source = "indicacao"

    lead = crm_service.create_lead(
        session,
        LeadCreate(
            company_name=payload.name,
            contact_name=payload.name,
            phone=payload.phone,
            city=payload.city,
            source=source,
            notes=payload.message,
        ),
    )
    lead.referred_by_customer_id = referred_by
    session.flush()
    return ContactCreated(status="ok", lead_id=UUID(lead.id))
