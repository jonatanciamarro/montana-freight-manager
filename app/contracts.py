"""Contratos publicos (DTOs Pydantic v2 imutaveis) do Montana Freight Manager."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class FrozenDTO(BaseModel):
    """Base imutavel: nada entra ou sai do dominio mutavel por acidente."""

    model_config = ConfigDict(frozen=True, extra="forbid", from_attributes=True)


class VehicleKind(StrEnum):
    CAR = "CAR"
    MOTORCYCLE = "MOTORCYCLE"


class FuelType(StrEnum):
    ETHANOL = "ETHANOL"
    GASOLINE = "GASOLINE"
    FLEX = "FLEX"


class QuotationStatus(StrEnum):
    DRAFT = "DRAFT"
    SENT = "SENT"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


class ServiceStatus(StrEnum):
    ACCEPTED = "ACCEPTED"
    SCHEDULED = "SCHEDULED"
    IN_PROGRESS = "IN_PROGRESS"
    PICKED_UP = "PICKED_UP"
    DELIVERED = "DELIVERED"
    AWAITING_PAYMENT = "AWAITING_PAYMENT"
    PAID = "PAID"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"


class ExpenseCategory(StrEnum):
    FUEL = "FUEL"
    TOLL = "TOLL"
    MAINTENANCE = "MAINTENANCE"
    TIRES = "TIRES"
    PARKING = "PARKING"
    FOOD = "FOOD"
    OTHER = "OTHER"


class PaymentMethod(StrEnum):
    PIX = "PIX"
    CASH = "CASH"
    CARD = "CARD"
    TRANSFER = "TRANSFER"


# ---------------------------------------------------------------------------
# Identity
# ---------------------------------------------------------------------------
class LoginRequest(FrozenDTO):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class SessionUser(FrozenDTO):
    username: str


# ---------------------------------------------------------------------------
# Fleet
# ---------------------------------------------------------------------------
class VehicleBase(FrozenDTO):
    kind: VehicleKind
    make: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=80)
    year: int = Field(ge=1950, le=2100)
    fuel_type: FuelType
    consumption_km_per_l_min: Decimal = Field(gt=0, le=100)
    consumption_km_per_l_max: Decimal = Field(gt=0, le=100)
    fuel_price_per_l: Decimal = Field(ge=0, le=100)
    plate: str | None = Field(default=None, max_length=16)

    @model_validator(mode="after")
    def _check_consumption_range(self) -> VehicleBase:
        if self.consumption_km_per_l_max < self.consumption_km_per_l_min:
            raise ValueError("consumption_km_per_l_max deve ser >= consumption_km_per_l_min")
        return self


class VehicleCreate(VehicleBase):
    pass


class VehicleUpdate(FrozenDTO):
    kind: VehicleKind | None = None
    make: str | None = Field(default=None, min_length=1, max_length=80)
    model: str | None = Field(default=None, min_length=1, max_length=80)
    year: int | None = Field(default=None, ge=1950, le=2100)
    fuel_type: FuelType | None = None
    consumption_km_per_l_min: Decimal | None = Field(default=None, gt=0, le=100)
    consumption_km_per_l_max: Decimal | None = Field(default=None, gt=0, le=100)
    fuel_price_per_l: Decimal | None = Field(default=None, ge=0, le=100)
    plate: str | None = Field(default=None, max_length=16)
    active: bool | None = None


class VehicleRead(VehicleBase):
    id: UUID
    active: bool
    created_at: datetime


# ---------------------------------------------------------------------------
# Customers
# ---------------------------------------------------------------------------
class CustomerBase(FrozenDTO):
    name: str = Field(min_length=1, max_length=120)
    document: str | None = Field(default=None, max_length=20)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    city: str = Field(default="Rio Claro", min_length=1, max_length=80)
    segment: str | None = Field(default=None, max_length=80)
    payment_terms_days: int = Field(default=0, ge=0, le=365)
    notes: str | None = Field(default=None, max_length=2000)


class CustomerCreate(CustomerBase):
    pass


class CustomerUpdate(FrozenDTO):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    document: str | None = Field(default=None, max_length=20)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    city: str | None = Field(default=None, min_length=1, max_length=80)
    segment: str | None = Field(default=None, max_length=80)
    payment_terms_days: int | None = Field(default=None, ge=0, le=365)
    notes: str | None = Field(default=None, max_length=2000)
    active: bool | None = None


class CustomerRead(CustomerBase):
    id: UUID
    active: bool
    referral_code: str | None = None
    created_at: datetime


# ---------------------------------------------------------------------------
# Quotations
# ---------------------------------------------------------------------------
class QuotationCreate(FrozenDTO):
    customer_id: UUID
    vehicle_id: UUID
    origin: str = Field(min_length=1, max_length=120)
    destination: str = Field(min_length=1, max_length=120)
    distance_km: Decimal = Field(gt=0, le=10000)
    return_distance_km: Decimal = Field(default=Decimal("0"), ge=0, le=10000)
    tolls: Decimal = Field(default=Decimal("0"), ge=0)
    extra_costs: Decimal = Field(default=Decimal("0"), ge=0)
    target_margin: Decimal = Field(default=Decimal("0.30"), gt=0, lt=1)
    price: Decimal | None = Field(default=None, gt=0)
    notes: str | None = Field(default=None, max_length=2000)
    valid_until: datetime | None = None


class QuotationRead(FrozenDTO):
    id: UUID
    customer_id: UUID
    vehicle_id: UUID
    origin: str
    destination: str
    distance_km: Decimal
    return_distance_km: Decimal
    price: Decimal
    cost_estimate: Decimal
    status: QuotationStatus
    notes: str | None
    valid_until: datetime | None
    created_at: datetime
    breakdown: PricingBreakdown | None = None


# ---------------------------------------------------------------------------
# Service orders
# ---------------------------------------------------------------------------
class ExecutionUpdate(FrozenDTO):
    odometer_start_km: Decimal | None = Field(default=None, ge=0)
    odometer_end_km: Decimal | None = Field(default=None, ge=0)


class DeliveryInput(FrozenDTO):
    proof_of_delivery: str = Field(min_length=1, max_length=500)
    odometer_end_km: Decimal | None = Field(default=None, ge=0)


class ServiceOrderRead(FrozenDTO):
    id: UUID
    quotation_id: UUID
    customer_id: UUID
    vehicle_id: UUID
    price: Decimal
    status: ServiceStatus
    odometer_start_km: Decimal | None
    odometer_end_km: Decimal | None
    actual_distance_km: Decimal | None
    delivered_at: datetime | None
    proof_of_delivery: str | None
    created_at: datetime
    updated_at: datetime


class StatusHistoryRead(FrozenDTO):
    id: UUID
    from_status: str | None
    to_status: str
    changed_at: datetime
    note: str | None


# ---------------------------------------------------------------------------
# Finance
# ---------------------------------------------------------------------------
class ExpenseCreate(FrozenDTO):
    category: ExpenseCategory
    amount: Decimal = Field(gt=0, le=Decimal("1000000"))
    paid_at: datetime
    note: str | None = Field(default=None, max_length=500)


class ExpenseRead(FrozenDTO):
    id: UUID
    service_order_id: UUID
    category: ExpenseCategory
    amount: Decimal
    paid_at: datetime
    note: str | None
    created_at: datetime


class PaymentCreate(FrozenDTO):
    amount: Decimal = Field(gt=0, le=Decimal("1000000"))
    method: PaymentMethod
    received_at: datetime
    note: str | None = Field(default=None, max_length=500)


class PaymentRead(FrozenDTO):
    id: UUID
    service_order_id: UUID
    amount: Decimal
    method: PaymentMethod
    received_at: datetime
    note: str | None
    created_at: datetime


class ServiceContribution(FrozenDTO):
    service_order_id: UUID
    revenue: Decimal
    expenses: Decimal
    contribution: Decimal
    margin: Decimal


class TopCustomer(FrozenDTO):
    customer_id: UUID
    name: str
    revenue: Decimal


class DashboardRead(FrozenDTO):
    revenue_total: Decimal
    expenses_total: Decimal
    contribution_total: Decimal
    revenue_month: Decimal
    expenses_month: Decimal
    contribution_month: Decimal
    outstanding_receivables: Decimal
    services_by_status: dict[str, int]
    top_customers: list[TopCustomer]


# ---------------------------------------------------------------------------
# CRM / Leads
# ---------------------------------------------------------------------------
class LeadStage(StrEnum):
    DISCOVERED = "DISCOVERED"
    UNQUALIFIED = "UNQUALIFIED"
    QUALIFIED = "QUALIFIED"
    CONTACT_PENDING = "CONTACT_PENDING"
    CONTACTED = "CONTACTED"
    INTERESTED = "INTERESTED"
    NEGOTIATING = "NEGOTIATING"
    PROPOSAL_SENT = "PROPOSAL_SENT"
    WON = "WON"
    LOST = "LOST"
    FOLLOW_UP = "FOLLOW_UP"


class LeadBase(FrozenDTO):
    company_name: str = Field(min_length=1, max_length=120)
    contact_name: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    city: str = Field(default="Rio Claro", min_length=1, max_length=80)
    segment: str | None = Field(default=None, max_length=80)
    estimated_monthly_revenue: Decimal = Field(default=Decimal("0"), ge=0)
    service_frequency: str | None = Field(default=None, max_length=16)
    source: str | None = Field(default=None, max_length=80)
    notes: str | None = Field(default=None, max_length=2000)


class LeadCreate(LeadBase):
    pass


class LeadUpdate(FrozenDTO):
    company_name: str | None = Field(default=None, min_length=1, max_length=120)
    contact_name: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    city: str | None = Field(default=None, min_length=1, max_length=80)
    segment: str | None = Field(default=None, max_length=80)
    estimated_monthly_revenue: Decimal | None = Field(default=None, ge=0)
    service_frequency: str | None = Field(default=None, max_length=16)
    source: str | None = Field(default=None, max_length=80)
    notes: str | None = Field(default=None, max_length=2000)
    next_action_at: datetime | None = None


class LeadRead(LeadBase):
    id: UUID
    stage: LeadStage
    score: int
    conversion_probability: Decimal
    next_action_at: datetime | None
    referred_by_customer_id: UUID | None = None
    created_at: datetime


class LeadStageUpdate(FrozenDTO):
    stage: LeadStage


class LeadActivityCreate(FrozenDTO):
    kind: str = Field(min_length=1, max_length=16)
    summary: str = Field(min_length=1, max_length=1000)
    happened_at: datetime


class LeadActivityRead(FrozenDTO):
    id: UUID
    lead_id: UUID
    kind: str
    summary: str
    happened_at: datetime


class OutreachSuggestion(FrozenDTO):
    message: str
    source: str


# ---------------------------------------------------------------------------
# Frota: combustivel e manutencao
# ---------------------------------------------------------------------------
class FuelRecordCreate(FrozenDTO):
    odometer_km: Decimal = Field(ge=0, le=Decimal("10000000"))
    liters: Decimal = Field(gt=0, le=Decimal("1000"))
    price_per_liter: Decimal = Field(gt=0, le=Decimal("100"))
    fueled_at: datetime
    full_tank: bool = True


class FuelRecordRead(FuelRecordCreate):
    id: UUID
    vehicle_id: UUID
    total_amount: Decimal
    created_at: datetime


class ConsumptionRead(FrozenDTO):
    vehicle_id: UUID
    calibrated_km_per_l: Decimal | None
    samples: int
    baseline_min: Decimal
    baseline_max: Decimal


class MaintenanceKind(StrEnum):
    OIL = "OIL"
    FILTER = "FILTER"
    TIRES = "TIRES"
    BRAKES = "BRAKES"
    BATTERY = "BATTERY"
    INSPECTION = "INSPECTION"
    OTHER = "OTHER"


class MaintenanceCreate(FrozenDTO):
    kind: MaintenanceKind
    odometer_km: Decimal = Field(ge=0, le=Decimal("10000000"))
    cost: Decimal = Field(ge=0, le=Decimal("1000000"))
    performed_at: datetime
    workshop: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)


class MaintenanceRead(MaintenanceCreate):
    id: UUID
    vehicle_id: UUID
    next_due_km: Decimal | None
    next_due_at: datetime | None
    created_at: datetime


class MaintenanceRuleRead(FrozenDTO):
    kind: MaintenanceKind
    interval_km: int
    interval_days: int


class MaintenanceAlert(FrozenDTO):
    kind: MaintenanceKind
    status: str
    last_km: Decimal | None
    due_km: Decimal | None
    due_at: datetime | None
    remaining_km: Decimal | None
    remaining_days: int | None


# ---------------------------------------------------------------------------
# Assistente de IA
# ---------------------------------------------------------------------------
class AssistantQuestion(FrozenDTO):
    question: str = Field(min_length=3, max_length=500)


class AssistantAnswer(FrozenDTO):
    answer: str
    source: str
    model: str | None = None


# ---------------------------------------------------------------------------
# Rotas (Qualp)
# ---------------------------------------------------------------------------
class PricingBreakdown(FrozenDTO):
    fuel_cost: Decimal
    toll_cost: Decimal
    maintenance_reserve: Decimal
    tire_reserve: Decimal
    depreciation_reserve: Decimal
    extra_costs: Decimal
    total_operational_cost: Decimal
    minimum_price: Decimal
    recommended_price: Decimal
    premium_price: Decimal
    expected_contribution: Decimal
    expected_margin: Decimal


class RouteQuoteRequest(FrozenDTO):
    origin: str = Field(min_length=1, max_length=200)
    destination: str = Field(min_length=1, max_length=200)
    vehicle_id: UUID
    round_trip: bool = True


class RouteQuote(FrozenDTO):
    distance_km: Decimal | None
    return_distance_km: Decimal | None
    tolls: Decimal | None
    duration_min: int | None
    source: str
    message: str | None = None


# ---------------------------------------------------------------------------
# Contratos recorrentes (P2)
# ---------------------------------------------------------------------------
class ContractFrequency(StrEnum):
    DAILY = "DAILY"
    WEEKLY = "WEEKLY"
    BIWEEKLY = "BIWEEKLY"
    MONTHLY = "MONTHLY"


class ContractBase(FrozenDTO):
    customer_id: UUID
    vehicle_id: UUID
    title: str = Field(min_length=1, max_length=120)
    monthly_value: Decimal = Field(gt=0, le=Decimal("1000000"))
    frequency: ContractFrequency = ContractFrequency.MONTHLY
    start_date: date
    end_date: date | None = None
    origin: str = Field(min_length=1, max_length=120)
    destination: str = Field(min_length=1, max_length=120)
    distance_km: Decimal = Field(gt=0, le=10000)
    return_distance_km: Decimal = Field(default=Decimal("0"), ge=0, le=10000)
    notes: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _check_dates(self) -> ContractBase:
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date deve ser >= start_date")
        return self


class ContractCreate(ContractBase):
    pass


class ContractUpdate(FrozenDTO):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    monthly_value: Decimal | None = Field(default=None, gt=0, le=Decimal("1000000"))
    frequency: ContractFrequency | None = None
    end_date: date | None = None
    origin: str | None = Field(default=None, min_length=1, max_length=120)
    destination: str | None = Field(default=None, min_length=1, max_length=120)
    distance_km: Decimal | None = Field(default=None, gt=0, le=10000)
    return_distance_km: Decimal | None = Field(default=None, ge=0, le=10000)
    notes: str | None = Field(default=None, max_length=2000)
    active: bool | None = None


class ContractRead(ContractBase):
    id: UUID
    active: bool
    created_at: datetime


class ContractCandidate(FrozenDTO):
    customer_id: UUID
    name: str
    orders_count: int
    total_revenue: Decimal


class ContractRadar(FrozenDTO):
    candidates: list[ContractCandidate]
    expiring: list[ContractRead]


# ---------------------------------------------------------------------------
# Feedback (P2)
# ---------------------------------------------------------------------------
class FeedbackCreate(FrozenDTO):
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=1000)


class FeedbackRead(FrozenDTO):
    id: UUID
    service_order_id: UUID
    rating: int
    comment: str | None
    created_at: datetime


class CustomerFeedbackSummary(FrozenDTO):
    count: int
    average: Decimal | None
    items: list[FeedbackRead]


# ---------------------------------------------------------------------------
# Inteligencia / Retencao (P2)
# ---------------------------------------------------------------------------
class ProfitabilityRow(FrozenDTO):
    key: str
    label: str
    revenue: Decimal
    expenses: Decimal
    contribution: Decimal


class MonthlyRevenue(FrozenDTO):
    month: str
    revenue: Decimal
    expenses: Decimal
    contribution: Decimal


class Insight(FrozenDTO):
    code: str
    severity: str
    title: str
    detail: str
    samples: int


class IntelligenceOverview(FrozenDTO):
    by_customer: list[ProfitabilityRow]
    by_vehicle: list[ProfitabilityRow]
    by_route: list[ProfitabilityRow]
    revenue_evolution: list[MonthlyRevenue]
    fuel_efficiency: dict[str, Decimal | None]
    lead_conversion_rate: Decimal
    average_ticket: Decimal
    insights: list[Insight]
    narrative: str | None = None


class InactiveCustomer(FrozenDTO):
    customer_id: UUID
    name: str
    last_service_at: datetime | None
    days_inactive: int


class OverdueReceivable(FrozenDTO):
    service_order_id: UUID
    price: Decimal
    paid: Decimal
    outstanding: Decimal
    delivered_at: datetime | None


class PendingFeedback(FrozenDTO):
    service_order_id: UUID
    status: str
    delivered_at: datetime | None


class RetentionReport(FrozenDTO):
    inactive_customers: list[InactiveCustomer]
    overdue_receivables: list[OverdueReceivable]
    contract_candidates: list[ContractCandidate]
    pending_feedback: list[PendingFeedback]


# ---------------------------------------------------------------------------
# Relatorios (P2)
# ---------------------------------------------------------------------------
class ReportInfo(FrozenDTO):
    name: str
    title: str
    formats: list[str]


class HealthRead(FrozenDTO):
    status: str
    version: str
    database: str
    timestamp: datetime


# ---------------------------------------------------------------------------
# Marketing (P3b)
# ---------------------------------------------------------------------------
class ContactRequest(FrozenDTO):
    name: str = Field(min_length=1, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    city: str = Field(default="Rio Claro", min_length=1, max_length=80)
    message: str | None = Field(default=None, max_length=1000)
    ref: str | None = Field(default=None, max_length=16)
    website: str | None = Field(default=None, max_length=200)  # honeypot


class ContactCreated(FrozenDTO):
    status: str
    lead_id: UUID | None = None


class MarketingMessageRequest(FrozenDTO):
    segment: str = Field(min_length=1, max_length=80)
    company_name: str | None = Field(default=None, max_length=120)


class MarketingMessage(FrozenDTO):
    message: str
    source: str


class ServiceCatalogItem(FrozenDTO):
    code: str
    title: str
    description: str


class MarketingCatalog(FrozenDTO):
    business_name: str
    business_city: str
    business_phone: str | None
    cities: list[str]
    services: list[ServiceCatalogItem]


class SourceStat(FrozenDTO):
    source: str
    leads: int
    won: int
    conversion_rate: Decimal


class MarketingAnalytics(FrozenDTO):
    landing_views: int
    leads_total: int
    referrals: int
    by_source: list[SourceStat]


# ---------------------------------------------------------------------------
# Importacao em lote (P4a)
# ---------------------------------------------------------------------------
class ImportEntity(StrEnum):
    CUSTOMERS = "customers"
    LEADS = "leads"


class ImportRequest(FrozenDTO):
    entity: ImportEntity
    csv_text: str = Field(min_length=1, max_length=2_000_000)
    skip_duplicates: bool = True


class ImportRowError(FrozenDTO):
    line: int
    field: str | None = None
    message: str


class ImportReport(FrozenDTO):
    entity: ImportEntity
    total: int
    created: int
    skipped: int
    failed: int
    errors: list[ImportRowError]
