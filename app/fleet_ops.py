"""Operacoes de frota: abastecimento, calibracao de consumo, manutencao e alertas."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.contracts import (
    ConsumptionRead,
    FuelRecordCreate,
    MaintenanceAlert,
    MaintenanceCreate,
    MaintenanceKind,
    MaintenanceRuleRead,
)
from app.core import NotFoundError, money, utcnow
from app.fleet import get_vehicle
from app.models import FuelRecord, MaintenanceRecord, MaintenanceRule, Vehicle

CONSUMPTION_QUANT = Decimal("0.01")
DUE_SOON_KM = Decimal("1000")
DUE_SOON_DAYS = 30

DEFAULT_RULES: dict[str, tuple[int, int]] = {
    MaintenanceKind.OIL.value: (10000, 180),
    MaintenanceKind.TIRES.value: (40000, 730),
    MaintenanceKind.BRAKES.value: (20000, 365),
    MaintenanceKind.INSPECTION.value: (10000, 365),
}


def _as_utc(moment: datetime) -> datetime:
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)


# ---------------------------------------------------------------------------
# Abastecimento e calibracao
# ---------------------------------------------------------------------------
def add_fuel_record(session: Session, vehicle_id: str, payload: FuelRecordCreate) -> FuelRecord:
    vehicle = get_vehicle(session, vehicle_id)
    total = money(payload.liters * payload.price_per_liter)
    record = FuelRecord(
        vehicle_id=vehicle.id,
        odometer_km=money(payload.odometer_km),
        liters=money(payload.liters),
        price_per_liter=money(payload.price_per_liter),
        total_amount=total,
        fueled_at=payload.fueled_at,
        full_tank=payload.full_tank,
    )
    session.add(record)
    session.flush()
    return record


def list_fuel_records(session: Session, vehicle_id: str) -> list[FuelRecord]:
    get_vehicle(session, vehicle_id)
    statement = (
        select(FuelRecord)
        .where(FuelRecord.vehicle_id == vehicle_id)
        .order_by(FuelRecord.odometer_km)
    )
    return list(session.scalars(statement))


def calibrate_consumption(session: Session, vehicle_id: str) -> ConsumptionRead:
    """km/L medio entre tanques cheios: distancia / litros acumulados.

    Abastecimentos parciais entram nos litros, mas nunca fecham uma amostra;
    o historico nunca e sobrescrito.
    """
    vehicle = get_vehicle(session, vehicle_id)
    records = list_fuel_records(session, vehicle_id)

    samples: list[Decimal] = []
    last_full_odometer: Decimal | None = None
    liters_since_full = Decimal("0")
    for record in records:
        if last_full_odometer is None:
            if record.full_tank:
                last_full_odometer = record.odometer_km
                liters_since_full = Decimal("0")
            continue
        liters_since_full += record.liters
        if record.full_tank:
            distance = record.odometer_km - last_full_odometer
            if distance > 0 and liters_since_full > 0:
                samples.append(distance / liters_since_full)
            last_full_odometer = record.odometer_km
            liters_since_full = Decimal("0")

    calibrated = (
        (sum(samples, Decimal("0")) / Decimal(len(samples))).quantize(
            CONSUMPTION_QUANT, rounding=ROUND_HALF_UP
        )
        if samples
        else None
    )
    return ConsumptionRead(
        vehicle_id=UUID(vehicle.id),
        calibrated_km_per_l=calibrated,
        samples=len(samples),
        baseline_min=vehicle.consumption_km_per_l_min,
        baseline_max=vehicle.consumption_km_per_l_max,
    )


# ---------------------------------------------------------------------------
# Manutencao
# ---------------------------------------------------------------------------
def ensure_default_rules(session: Session) -> None:
    existing = {rule.kind for rule in session.scalars(select(MaintenanceRule))}
    for kind, (interval_km, interval_days) in DEFAULT_RULES.items():
        if kind not in existing:
            session.add(
                MaintenanceRule(kind=kind, interval_km=interval_km, interval_days=interval_days)
            )
    session.flush()


def list_rules(session: Session) -> list[MaintenanceRule]:
    return list(session.scalars(select(MaintenanceRule).order_by(MaintenanceRule.kind)))


def _rule_for(session: Session, kind: str) -> MaintenanceRule:
    rule = session.scalar(select(MaintenanceRule).where(MaintenanceRule.kind == kind))
    if rule is None:
        interval_km, interval_days = DEFAULT_RULES.get(kind, (10000, 365))
        rule = MaintenanceRule(kind=kind, interval_km=interval_km, interval_days=interval_days)
        session.add(rule)
        session.flush()
    return rule


def current_odometer(session: Session, vehicle_id: str) -> Decimal:
    fuel_max = session.scalar(
        select(func.max(FuelRecord.odometer_km)).where(FuelRecord.vehicle_id == vehicle_id)
    )
    maintenance_max = session.scalar(
        select(func.max(MaintenanceRecord.odometer_km)).where(
            MaintenanceRecord.vehicle_id == vehicle_id
        )
    )
    values = [value for value in (fuel_max, maintenance_max) if value is not None]
    return money(max(values)) if values else Decimal("0.00")


def add_maintenance(
    session: Session, vehicle_id: str, payload: MaintenanceCreate
) -> MaintenanceRecord:
    vehicle = get_vehicle(session, vehicle_id)
    rule = _rule_for(session, payload.kind.value)
    record = MaintenanceRecord(
        vehicle_id=vehicle.id,
        kind=payload.kind.value,
        odometer_km=money(payload.odometer_km),
        cost=money(payload.cost),
        performed_at=payload.performed_at,
        workshop=payload.workshop,
        notes=payload.notes,
        next_due_km=money(payload.odometer_km + rule.interval_km),
        next_due_at=_as_utc(payload.performed_at) + timedelta(days=rule.interval_days),
    )
    session.add(record)
    session.flush()
    return record


def list_maintenance(session: Session, vehicle_id: str) -> list[MaintenanceRecord]:
    get_vehicle(session, vehicle_id)
    statement = (
        select(MaintenanceRecord)
        .where(MaintenanceRecord.vehicle_id == vehicle_id)
        .order_by(MaintenanceRecord.performed_at.desc())
    )
    return list(session.scalars(statement))


def vehicle_alerts(session: Session, vehicle_id: str) -> list[MaintenanceAlert]:
    get_vehicle(session, vehicle_id)
    current = current_odometer(session, vehicle_id)
    now = utcnow()
    alerts: list[MaintenanceAlert] = []

    for rule in list_rules(session):
        kind = MaintenanceKind(rule.kind)
        last = session.scalar(
            select(MaintenanceRecord)
            .where(
                MaintenanceRecord.vehicle_id == vehicle_id,
                MaintenanceRecord.kind == rule.kind,
            )
            .order_by(MaintenanceRecord.performed_at.desc())
            .limit(1)
        )
        if last is None:
            alerts.append(
                MaintenanceAlert(
                    kind=kind,
                    status="OK",
                    last_km=None,
                    due_km=None,
                    due_at=None,
                    remaining_km=None,
                    remaining_days=None,
                )
            )
            continue

        due_km = last.next_due_km
        due_at = _as_utc(last.next_due_at) if last.next_due_at else None
        remaining_km = money(due_km - current) if due_km is not None else None
        remaining_days = (due_at - now).days if due_at is not None else None

        if (remaining_km is not None and remaining_km <= 0) or (
            remaining_days is not None and remaining_days <= 0
        ):
            status = "OVERDUE"
        elif (remaining_km is not None and remaining_km <= DUE_SOON_KM) or (
            remaining_days is not None and remaining_days <= DUE_SOON_DAYS
        ):
            status = "DUE_SOON"
        else:
            status = "OK"

        alerts.append(
            MaintenanceAlert(
                kind=kind,
                status=status,
                last_km=last.odometer_km,
                due_km=due_km,
                due_at=due_at,
                remaining_km=remaining_km,
                remaining_days=remaining_days,
            )
        )
    return alerts


def get_vehicle_or_error(session: Session, vehicle_id: str) -> Vehicle:
    vehicle = session.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise NotFoundError(f"Veiculo nao encontrado: {vehicle_id}")
    return vehicle


def rules_as_read(session: Session) -> list[MaintenanceRuleRead]:
    return [
        MaintenanceRuleRead(
            kind=MaintenanceKind(rule.kind),
            interval_km=rule.interval_km,
            interval_days=rule.interval_days,
        )
        for rule in list_rules(session)
    ]
