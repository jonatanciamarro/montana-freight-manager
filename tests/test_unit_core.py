from __future__ import annotations

from datetime import datetime
from decimal import Decimal

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.contracts import ServiceStatus
from app.core import (
    ConflictError,
    create_session_token,
    money,
    verify_session_token,
)
from app.orders import ServiceOrderFSM
from app.pricing import PricingEngine

D = Decimal


class TestSessionToken:
    def test_valid_token_roundtrip(self) -> None:
        token = create_session_token("operator", "secret")
        assert verify_session_token(token, "secret") == "operator"

    def test_tampered_token_is_rejected(self) -> None:
        token = create_session_token("operator", "secret")
        tampered = token[:-4] + ("0000" if token[-4:] != "0000" else "1111")
        assert verify_session_token(tampered, "secret") is None

    def test_wrong_secret_is_rejected(self) -> None:
        token = create_session_token("operator", "secret")
        assert verify_session_token(token, "other-secret") is None

    def test_expired_token_is_rejected(self) -> None:
        token = create_session_token("operator", "secret", ttl_hours=1, now=datetime(2020, 1, 1))
        assert verify_session_token(token, "secret", now=datetime(2020, 1, 2)) is None

    def test_garbage_is_rejected(self) -> None:
        assert verify_session_token("", "secret") is None
        assert verify_session_token("abc", "secret") is None


class TestMoney:
    def test_quantizes_half_up(self) -> None:
        assert money("10.005") == D("10.01")
        assert money("10.004") == D("10.00")
        assert money(10) == D("10.00")

    def test_returns_decimal_never_float(self) -> None:
        value = money(0.1)
        assert isinstance(value, Decimal)
        assert value == D("0.10")

    def test_negative_rounds_away_from_zero(self) -> None:
        assert money("-1.005") == D("-1.01")


class TestPricingEngine:
    def setup_method(self) -> None:
        self.engine = PricingEngine(
            maintenance_rate_per_km=D("0.10"),
            tire_rate_per_km=D("0.05"),
            depreciation_rate_per_km=D("0.08"),
        )

    def test_full_calculation(self) -> None:
        result = self.engine.calculate(
            consumption_kmpl=D("10"),
            fuel_price=D("5"),
            distance_km=D("100"),
            target_margin=D("0.20"),
        )
        assert result.fuel_cost == D("50.00")
        assert result.maintenance_reserve == D("10.00")
        assert result.tire_reserve == D("5.00")
        assert result.depreciation_reserve == D("8.00")
        assert result.total_operational_cost == D("73.00")
        assert result.minimum_price == D("80.30")
        assert result.recommended_price == D("91.25")
        assert result.premium_price == D("112.31")
        assert result.expected_contribution == D("18.25")
        assert result.expected_margin == D("0.2000")

    def test_return_distance_tolls_and_extra_costs(self) -> None:
        result = self.engine.calculate(
            consumption_kmpl=D("10"),
            fuel_price=D("5"),
            distance_km=D("100"),
            return_distance_km=D("20"),
            tolls=D("10"),
            extra_costs=D("5"),
            target_margin=D("0.30"),
        )
        assert result.fuel_cost == D("60.00")
        assert result.total_operational_cost == D("102.60")
        assert result.minimum_price == D("112.86")
        assert result.recommended_price == D("146.57")

    def test_customer_price_drives_contribution(self) -> None:
        result = self.engine.calculate(
            consumption_kmpl=D("10"),
            fuel_price=D("5"),
            distance_km=D("100"),
            target_margin=D("0.30"),
            customer_price=D("120"),
        )
        assert result.expected_contribution == D("47.00")
        assert result.expected_margin == D("0.3917")

    @pytest.mark.parametrize("margin", ["1", "0", "-0.1", "1.5"])
    def test_invalid_margin_raises(self, margin: str) -> None:
        with pytest.raises(ValueError):
            self.engine.calculate(
                consumption_kmpl=D("10"),
                fuel_price=D("5"),
                distance_km=D("100"),
                target_margin=D(margin),
            )

    @pytest.mark.parametrize("bad", ["0", "-1"])
    def test_non_positive_consumption_raises(self, bad: str) -> None:
        with pytest.raises(ValueError):
            self.engine.calculate(
                consumption_kmpl=D(bad),
                fuel_price=D("5"),
                distance_km=D("100"),
            )

    @settings(deadline=None)
    @given(
        distance=st.decimals(min_value=D("1"), max_value=D("1000"), places=1),
        consumption=st.decimals(min_value=D("1"), max_value=D("50"), places=1),
        fuel_price=st.decimals(min_value=D("1"), max_value=D("10"), places=2),
    )
    def test_recommended_above_minimum_and_monotonic(
        self, distance: Decimal, consumption: Decimal, fuel_price: Decimal
    ) -> None:
        base = self.engine.calculate(
            consumption_kmpl=consumption,
            fuel_price=fuel_price,
            distance_km=distance,
            target_margin=D("0.20"),
        )
        farther = self.engine.calculate(
            consumption_kmpl=consumption,
            fuel_price=fuel_price,
            distance_km=distance + D("10"),
            target_margin=D("0.20"),
        )
        assert base.recommended_price >= base.minimum_price
        assert farther.total_operational_cost > base.total_operational_cost


class TestServiceOrderFSM:
    def test_happy_path_chain(self) -> None:
        chain = [
            ServiceStatus.ACCEPTED,
            ServiceStatus.SCHEDULED,
            ServiceStatus.IN_PROGRESS,
            ServiceStatus.PICKED_UP,
            ServiceStatus.DELIVERED,
            ServiceStatus.AWAITING_PAYMENT,
            ServiceStatus.PAID,
            ServiceStatus.CLOSED,
        ]
        for current, target in zip(chain, chain[1:], strict=False):
            assert ServiceOrderFSM.can_transition(current, target), f"{current}->{target}"

    @pytest.mark.parametrize(
        ("current", "target"),
        [
            (ServiceStatus.ACCEPTED, ServiceStatus.DELIVERED),
            (ServiceStatus.DELIVERED, ServiceStatus.IN_PROGRESS),
            (ServiceStatus.CLOSED, ServiceStatus.PAID),
            (ServiceStatus.CANCELLED, ServiceStatus.SCHEDULED),
        ],
    )
    def test_invalid_transition(self, current: ServiceStatus, target: ServiceStatus) -> None:
        assert not ServiceOrderFSM.can_transition(current, target)
        with pytest.raises(ConflictError):
            ServiceOrderFSM.validate(current, target)

    def test_terminal_states_have_no_targets(self) -> None:
        for terminal in (
            ServiceStatus.CLOSED,
            ServiceStatus.CANCELLED,
            ServiceStatus.FAILED,
        ):
            assert ServiceOrderFSM.allowed_targets(terminal) == frozenset()
