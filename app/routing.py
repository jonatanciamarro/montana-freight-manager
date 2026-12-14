"""Integracao com a API Qualp v4 (rotas, pedagios) com degradacao segura."""

from __future__ import annotations

from decimal import Decimal

import httpx

from app.contracts import RouteQuote
from app.core import Settings, money
from app.models import Vehicle

QUALP_PATH = "/rotas/v4"
AXIS_BY_KIND = {"CAR": 2, "MOTORCYCLE": 2}
TYPE_BY_KIND = {"CAR": "car", "MOTORCYCLE": "motorcycle"}


class QualpError(Exception):
    """Falha ao consultar a Qualp (rede, auth ou resposta invalida)."""


def build_payload(vehicle: Vehicle, origin: str, destination: str, round_trip: bool) -> dict:
    axis = AXIS_BY_KIND.get(vehicle.kind, 2)
    return {
        "locations": [origin, destination],
        "config": {
            "route": {"type_route": "efficient", "calculate_return": round_trip},
            "vehicle": {
                "type": TYPE_BY_KIND.get(vehicle.kind, "car"),
                "axis": axis,
            },
        },
        "show": {"tolls": True},
    }


def _post_qualp(payload: dict, settings: Settings) -> dict:
    try:
        response = httpx.post(
            f"{settings.qualp_base_url.rstrip('/')}{QUALP_PATH}",
            headers={
                "Access-Token": settings.qualp_api_key,
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=20,
        )
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPError as exc:
        raise QualpError(str(exc)) from exc
    except ValueError as exc:
        raise QualpError("resposta invalida da Qualp") from exc
    if not isinstance(data, dict):
        raise QualpError("resposta inesperada da Qualp")
    return data


def _toll_total(tolls: list, axis: int) -> Decimal:
    total = Decimal("0")
    for toll in tolls:
        tariffs = toll.get("tarifa") or {}
        if not isinstance(tariffs, dict):
            continue
        if str(axis) in tariffs:
            total += Decimal(str(tariffs[str(axis)]))
        elif tariffs:
            total += min(Decimal(str(value)) for value in tariffs.values())
    return money(total)


def _unavailable(message: str) -> RouteQuote:
    return RouteQuote(
        distance_km=None,
        return_distance_km=None,
        tolls=None,
        duration_min=None,
        source="unavailable",
        message=message,
    )


def quote_route(
    vehicle: Vehicle,
    origin: str,
    destination: str,
    round_trip: bool,
    settings: Settings,
) -> RouteQuote:
    if not settings.qualp_api_key:
        return _unavailable("Qualp nao configurada: defina QUALP_API_KEY no .env")

    payload = build_payload(vehicle, origin, destination, round_trip)
    try:
        data = _post_qualp(payload, settings)
    except QualpError as exc:
        return _unavailable(f"Qualp indisponivel: {exc}")

    distance = Decimal(str((data.get("distancia") or {}).get("valor") or 0))
    if distance <= 0:
        return _unavailable("Qualp nao retornou distancia para a rota")
    duration_s = int((data.get("duracao") or {}).get("valor") or 0)
    axis = AXIS_BY_KIND.get(vehicle.kind, 2)
    tolls = _toll_total(data.get("pedagios") or [], axis)

    if round_trip:
        outbound = money(distance / 2)
        way_back = money(distance - outbound)
    else:
        outbound = money(distance)
        way_back = Decimal("0.00")

    return RouteQuote(
        distance_km=outbound,
        return_distance_km=way_back,
        tolls=tolls,
        duration_min=duration_s // 60 if duration_s else None,
        source="qualp",
        message=f"Rota Qualp: {len(data.get('pedagios') or [])} pedagio(s)",
    )
