"""Motor de precificacao deterministico (Decimal, sem float)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.core import money

ONE = Decimal("1")
MARGIN_QUANT = Decimal("0.0001")


@dataclass(frozen=True)
class PricingResult:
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


class PricingEngine:
    """Custo operacional -> preco minimo -> recomendado -> premium.

    FuelCost = (DistanceKm / ConsumptionKmPerLiter) * FuelPrice
    TotalOperationalCost = FuelCost + Tolls + Reserves + OtherExpenses
    MinimumPrice = TotalOperationalCost * (1 + MinimumContributionRate)
    RecommendedPrice = TotalOperationalCost / (1 - TargetMargin)
    """

    def __init__(
        self,
        *,
        maintenance_rate_per_km: Decimal = Decimal("0.10"),
        tire_rate_per_km: Decimal = Decimal("0.05"),
        depreciation_rate_per_km: Decimal = Decimal("0.08"),
        minimum_contribution_rate: Decimal = Decimal("0.10"),
        premium_margin_step: Decimal = Decimal("0.15"),
        max_premium_margin: Decimal = Decimal("0.90"),
    ) -> None:
        self.maintenance_rate_per_km = maintenance_rate_per_km
        self.tire_rate_per_km = tire_rate_per_km
        self.depreciation_rate_per_km = depreciation_rate_per_km
        self.minimum_contribution_rate = minimum_contribution_rate
        self.premium_margin_step = premium_margin_step
        self.max_premium_margin = max_premium_margin

    def fuel_cost_per_km(self, consumption_kmpl: Decimal, fuel_price: Decimal) -> Decimal:
        if consumption_kmpl <= 0:
            raise ValueError("consumption_kmpl deve ser > 0")
        if fuel_price < 0:
            raise ValueError("fuel_price nao pode ser negativo")
        return fuel_price / consumption_kmpl

    def calculate(
        self,
        *,
        consumption_kmpl: Decimal,
        fuel_price: Decimal,
        distance_km: Decimal,
        return_distance_km: Decimal = Decimal("0"),
        tolls: Decimal = Decimal("0"),
        extra_costs: Decimal = Decimal("0"),
        target_margin: Decimal = Decimal("0.30"),
        customer_price: Decimal | None = None,
    ) -> PricingResult:
        if consumption_kmpl <= 0:
            raise ValueError("consumption_kmpl deve ser > 0")
        if fuel_price < 0:
            raise ValueError("fuel_price nao pode ser negativo")
        if distance_km < 0 or return_distance_km < 0:
            raise ValueError("distancias nao podem ser negativas")
        if target_margin <= 0 or target_margin >= ONE:
            raise ValueError("target_margin deve estar entre 0 e 1 (exclusive)")

        total_km = distance_km + return_distance_km
        fuel_cost = money(total_km / consumption_kmpl * fuel_price)
        maintenance = money(total_km * self.maintenance_rate_per_km)
        tires = money(total_km * self.tire_rate_per_km)
        depreciation = money(total_km * self.depreciation_rate_per_km)
        toll_cost = money(tolls)
        extras = money(extra_costs)

        total = money(fuel_cost + toll_cost + maintenance + tires + depreciation + extras)
        minimum = money(total * (ONE + self.minimum_contribution_rate))
        recommended = money(total / (ONE - target_margin))
        premium_margin = min(target_margin + self.premium_margin_step, self.max_premium_margin)
        premium = money(total / (ONE - premium_margin))

        price = money(customer_price) if customer_price is not None else recommended
        contribution = money(price - total)
        margin = (
            (contribution / price).quantize(MARGIN_QUANT, rounding=ROUND_HALF_UP)
            if price > 0
            else Decimal("0")
        )

        return PricingResult(
            fuel_cost=fuel_cost,
            toll_cost=toll_cost,
            maintenance_reserve=maintenance,
            tire_reserve=tires,
            depreciation_reserve=depreciation,
            extra_costs=extras,
            total_operational_cost=total,
            minimum_price=minimum,
            recommended_price=recommended,
            premium_price=premium,
            expected_contribution=contribution,
            expected_margin=margin,
        )
