from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient


def D(value: object) -> Decimal:
    """Parse a JSON money value (string or number) without float noise."""
    return Decimal(str(value)).quantize(Decimal("0.01"))


@pytest.fixture()
def app(tmp_path):
    from app.core import Settings
    from app.main import create_app

    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        session_secret="test-secret",
        admin_username="operator",
        admin_password="test-pass",
        seed_data=False,
        openrouter_api_key="",
    )
    return create_app(settings)


@pytest.fixture()
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def auth_client(client):
    response = client.post(
        "/api/auth/login", json={"username": "operator", "password": "test-pass"}
    )
    assert response.status_code == 200, response.text
    return client


@pytest.fixture()
def vehicle(auth_client):
    response = auth_client.post(
        "/api/vehicles",
        json={
            "kind": "CAR",
            "make": "Chevrolet",
            "model": "Montana",
            "year": 2013,
            "fuel_type": "FLEX",
            "consumption_km_per_l_min": "6",
            "consumption_km_per_l_max": "9",
            "fuel_price_per_l": "4.10",
            "plate": "ABC1D23",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture()
def motorcycle(auth_client):
    response = auth_client.post(
        "/api/vehicles",
        json={
            "kind": "MOTORCYCLE",
            "make": "Yamaha",
            "model": "NMAX 160",
            "year": 2024,
            "fuel_type": "GASOLINE",
            "consumption_km_per_l_min": "30",
            "consumption_km_per_l_max": "40",
            "fuel_price_per_l": "6.30",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture()
def customer(auth_client):
    response = auth_client.post(
        "/api/customers",
        json={
            "name": "Honda Aversa",
            "city": "Rio Claro",
            "phone": "19 99999-0000",
            "segment": "Concessionaria",
            "payment_terms_days": 15,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture()
def quotation(auth_client, vehicle, customer):
    response = auth_client.post(
        "/api/quotations",
        json={
            "customer_id": customer["id"],
            "vehicle_id": vehicle["id"],
            "origin": "Rio Claro",
            "destination": "Piracicaba",
            "distance_km": "45",
            "return_distance_km": "45",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()
