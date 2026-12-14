"""Bootstrap idempotente do workspace: usuario operador e catalogo inicial."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import Settings, hash_password
from app.customers import new_referral_code
from app.fleet_ops import ensure_default_rules
from app.models import Customer, User, Vehicle


def bootstrap(session: Session, settings: Settings) -> None:
    user = session.scalar(select(User).where(User.username == settings.admin_username))
    if user is None:
        session.add(
            User(
                username=settings.admin_username,
                password_hash=hash_password(settings.admin_password),
            )
        )

    if settings.seed_data and session.scalar(select(Vehicle).limit(1)) is None:
        session.add_all(
            [
                Vehicle(
                    kind="CAR",
                    make="Chevrolet",
                    model="Montana",
                    year=2013,
                    fuel_type="FLEX",
                    consumption_km_per_l_min=Decimal("6"),
                    consumption_km_per_l_max=Decimal("9"),
                    fuel_price_per_l=Decimal("4.10"),
                    plate=None,
                ),
                Vehicle(
                    kind="MOTORCYCLE",
                    make="Yamaha",
                    model="NMAX 160",
                    year=2024,
                    fuel_type="GASOLINE",
                    consumption_km_per_l_min=Decimal("30"),
                    consumption_km_per_l_max=Decimal("40"),
                    fuel_price_per_l=Decimal("6.30"),
                    plate=None,
                ),
            ]
        )
    ensure_default_rules(session)
    for customer in session.scalars(select(Customer).where(Customer.referral_code.is_(None))):
        customer.referral_code = new_referral_code()
    session.flush()
