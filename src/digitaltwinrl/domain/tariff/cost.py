"""Cost of one executed step.

Prices are in EUR per kWh and costs in EUR without rounding. A negative cost is an income.
"""

from dataclasses import astuple, dataclass
from math import isfinite

from ..plant import PlantStep


@dataclass(frozen=True, slots=True)
class Price:
    """Prices of one step. Both of them may be negative."""

    buy_eur_kwh: float
    sell_eur_kwh: float

    def __post_init__(self) -> None:
        if not all(map(isfinite, astuple(self))):
            raise ValueError("prices must be finite")


@dataclass(frozen=True, slots=True)
class CostSpec:
    """Cost parameters that are fixed before an experiment, so none has a default.

    Attributes:
        wear_eur_kwh: Wear per kWh that the battery charges or discharges at the AC connection.
        intervention_eur_kwh: Cost per kWh by which the limits changed a request.
        failure_eur: Penalty for a failed episode. It is part of the reward only and never
            of the cost balance, because a failed step has no balance.
    """

    wear_eur_kwh: float
    intervention_eur_kwh: float
    failure_eur: float

    def __post_init__(self) -> None:
        if not all(isfinite(value) and value >= 0 for value in astuple(self)):
            raise ValueError("cost parameters must be finite and not negative")


@dataclass(frozen=True, slots=True)
class StepCost:
    """Parts of the cost of one step, kept apart for the report."""

    energy_eur: float
    wear_eur: float
    intervention_eur: float

    @property
    def operating_eur(self) -> float:
        """Energy and wear, the step cost of the architecture document."""
        return self.energy_eur + self.wear_eur

    @property
    def total_eur(self) -> float:
        """Operating cost and intervention cost, the negative reward of the step."""
        return self.operating_eur + self.intervention_eur


def step_cost(
    step: PlantStep, price: Price, costs: CostSpec, *, step_hours: float, intervention_kw: float
) -> StepCost:
    """Return the cost of the executed power. The requested power is never billed."""
    price_eur_kwh = price.buy_eur_kwh if step.grid_kw > 0 else price.sell_eur_kwh
    return StepCost(
        energy_eur=step_hours * step.grid_kw * price_eur_kwh,
        wear_eur=step_hours * abs(step.executed_kw) * costs.wear_eur_kwh,
        intervention_eur=step_hours * abs(intervention_kw) * costs.intervention_eur_kwh,
    )
