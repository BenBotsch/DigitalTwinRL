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
class PeakCharge:
    """Charge on the highest import of a billing period.

    The whole episode belongs to one billing period. Only an increase above the previous peak
    is billed, because the peak itself was billed before.

    Attributes:
        eur_kw: Charge per kW of the highest mean import of one step.
        previous_kw: Highest import of the billing period before the episode.
    """

    eur_kw: float
    previous_kw: float

    def __post_init__(self) -> None:
        if not all(isfinite(value) and value >= 0 for value in astuple(self)):
            raise ValueError("the peak charge must be finite and not negative")


@dataclass(frozen=True, slots=True)
class CostSpec:
    """Cost parameters that are fixed before an experiment, so no number has a default.

    Attributes:
        wear_eur_kwh: Wear per kWh that the battery charges or discharges at the AC connection.
        intervention_eur_kwh: Cost per kWh by which the limits changed a request.
        failure_eur: Penalty for a failed episode. It is part of the reward only and never
            of the cost balance, because a failed step has no balance.
        peak_charge: Charge on the highest import, or None if the tariff has none.
    """

    wear_eur_kwh: float
    intervention_eur_kwh: float
    failure_eur: float
    peak_charge: PeakCharge | None = None

    def __post_init__(self) -> None:
        values = (self.wear_eur_kwh, self.intervention_eur_kwh, self.failure_eur)
        if not all(isfinite(value) and value >= 0 for value in values):
            raise ValueError("cost parameters must be finite and not negative")


@dataclass(frozen=True, slots=True)
class StepCost:
    """Parts of the cost of one step, kept apart for the report."""

    energy_eur: float
    wear_eur: float
    intervention_eur: float
    peak_eur: float

    @property
    def operating_eur(self) -> float:
        """Energy and wear, the step cost of the architecture document."""
        return self.energy_eur + self.wear_eur

    @property
    def total_eur(self) -> float:
        """Operating cost, intervention cost and peak charge, the negative reward of the step."""
        return self.operating_eur + self.intervention_eur + self.peak_eur


def step_cost(  # noqa: PLR0913
    step: PlantStep,
    price: Price,
    costs: CostSpec,
    *,
    step_hours: float,
    intervention_kw: float,
    peak_kw: float | None,
) -> StepCost:
    """Return the cost of the executed power. The requested power is never billed.

    Args:
        step: Executed step.
        price: Prices of the step.
        costs: Cost parameters.
        step_hours: Length of the step.
        intervention_kw: Change of the request by the limits.
        peak_kw: Highest import of the billing period before the step, or None without a
            peak charge.

    Raises:
        ValueError: If the tariff has a peak charge and the previous peak is unknown.
    """
    peak_eur = 0.0
    if costs.peak_charge is not None:
        if peak_kw is None:
            raise ValueError("a peak charge needs the previous peak")
        peak_eur = costs.peak_charge.eur_kw * max(0.0, step.grid_kw - peak_kw)
    price_eur_kwh = price.buy_eur_kwh if step.grid_kw > 0 else price.sell_eur_kwh
    return StepCost(
        energy_eur=step_hours * step.grid_kw * price_eur_kwh,
        wear_eur=step_hours * abs(step.executed_kw) * costs.wear_eur_kwh,
        intervention_eur=step_hours * abs(intervention_kw) * costs.intervention_eur_kwh,
        peak_eur=peak_eur,
    )
