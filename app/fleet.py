"""CRUD de veiculos da frota."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.contracts import VehicleCreate, VehicleUpdate
from app.core import NotFoundError
from app.models import Vehicle

_ENUM_FIELDS = ("kind", "fuel_type")


def _to_columns(payload: VehicleCreate | VehicleUpdate, *, partial: bool) -> dict:
    data = payload.model_dump(exclude_unset=partial)
    for field in _ENUM_FIELDS:
        value = data.get(field)
        if value is not None and hasattr(value, "value"):
            data[field] = value.value
    return data


def create_vehicle(session: Session, payload: VehicleCreate) -> Vehicle:
    vehicle = Vehicle(**_to_columns(payload, partial=False))
    session.add(vehicle)
    session.flush()
    return vehicle


def list_vehicles(session: Session) -> list[Vehicle]:
    statement = select(Vehicle).where(Vehicle.active.is_(True)).order_by(Vehicle.created_at)
    return list(session.scalars(statement))


def get_vehicle(session: Session, vehicle_id: str) -> Vehicle:
    vehicle = session.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise NotFoundError(f"Veiculo nao encontrado: {vehicle_id}")
    return vehicle


def update_vehicle(session: Session, vehicle_id: str, payload: VehicleUpdate) -> Vehicle:
    vehicle = get_vehicle(session, vehicle_id)
    for field, value in _to_columns(payload, partial=True).items():
        setattr(vehicle, field, value)
    session.flush()
    return vehicle


def deactivate_vehicle(session: Session, vehicle_id: str) -> None:
    vehicle = get_vehicle(session, vehicle_id)
    vehicle.active = False
    session.flush()
