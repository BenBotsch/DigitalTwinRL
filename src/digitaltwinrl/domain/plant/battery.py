"""Battery model with limits that are applied before the step.

Energy is in kWh, power in kW and time in hours. Positive battery power means
charging at the AC connection. Positive grid power means import.
"""

from dataclasses import astuple, dataclass
from math import isfinite

RELATIVE_TOLERANCE = 1e-10
"""Rounding error that is accepted at an energy limit, relative to the capacity."""


class EnergyBalanceError(ArithmeticError):
    """The stored energy left its limits although the power was limited before."""


@dataclass(frozen=True, slots=True)
class BatterySpec:
    """Validated limits and efficiencies, the only source of the battery limits."""

    min_kwh: float
    max_kwh: float
    max_kw: float
    eta_charge: float
    eta_discharge: float

    def __post_init__(self) -> None:
        if not all(map(isfinite, astuple(self))):
            raise ValueError("battery values must be finite")
        if not 0 <= self.min_kwh <= self.max_kwh:
            raise ValueError("energy limits must satisfy 0 <= min_kwh <= max_kwh")
        if self.max_kw < 0:
            raise ValueError("max_kw must not be negative")
        if not (0 < self.eta_charge <= 1 and 0 < self.eta_discharge <= 1):
            raise ValueError("efficiencies must be above 0 and at most 1")

    def contains(self, energy_kwh: float) -> bool:
        """Return whether the energy is within the limits, apart from rounding."""
        tolerance = RELATIVE_TOLERANCE * max(1.0, self.max_kwh)
        return self.min_kwh - tolerance <= energy_kwh <= self.max_kwh + tolerance


@dataclass(frozen=True, slots=True)
class PlantStep:
    """Result of one step with the requested and the executed battery power."""

    energy_before_kwh: float
    energy_after_kwh: float
    requested_kw: float
    executed_kw: float
    grid_kw: float


class Plant:
    """Simulated battery behind one grid connection. It keeps no state between steps."""

    def __init__(self, battery: BatterySpec) -> None:
        self.battery = battery

    def power_bounds(self, energy_kwh: float, step_hours: float) -> tuple[float, float]:
        """Return the lowest and the highest battery power that the battery permits.

        Raises:
            ValueError: If the energy is outside the limits or the step is not positive.
        """
        if not (isfinite(energy_kwh) and isfinite(step_hours)):
            raise ValueError("energy and step length must be finite")
        if not self.battery.contains(energy_kwh):
            raise ValueError("stored energy is outside the battery limits")
        if step_hours <= 0:
            raise ValueError("step length must be positive")
        spec = self.battery
        # Rounding can leave the energy slightly beyond a limit. The bound is then zero,
        # so that the battery idles instead of being pushed back.
        available = max(0.0, energy_kwh - spec.min_kwh)
        free = max(0.0, spec.max_kwh - energy_kwh)
        lower = max(-spec.max_kw, -available * spec.eta_discharge / step_hours)
        upper = min(spec.max_kw, free / (spec.eta_charge * step_hours))
        return lower, upper

    def step(
        self, energy_kwh: float, requested_kw: float, *, net_load_kw: float, step_hours: float
    ) -> PlantStep:
        """Limit the requested power, execute it and return the new state.

        Args:
            energy_kwh: Stored energy at the start of the step.
            requested_kw: Battery power requested by the strategy.
            net_load_kw: Load minus photovoltaic power, without the battery.
            step_hours: Length of the step.

        Raises:
            ValueError: If an input is not finite or the state is invalid.
            EnergyBalanceError: If the new energy violates the limits. It is never clipped.
        """
        if not (isfinite(requested_kw) and isfinite(net_load_kw)):
            raise ValueError("requested power and net load must be finite")
        lower, upper = self.power_bounds(energy_kwh, step_hours)
        # Adding zero turns a negative zero into zero, so that records stay uniform.
        executed = min(upper, max(lower, requested_kw)) + 0.0
        stored = self.battery.eta_charge * max(executed, 0)
        drawn = max(-executed, 0) / self.battery.eta_discharge
        energy_after = energy_kwh + step_hours * (stored - drawn)
        if not self.battery.contains(energy_after):
            raise EnergyBalanceError(f"stored energy of {energy_after} kWh violates the limits")
        return PlantStep(
            energy_before_kwh=energy_kwh,
            energy_after_kwh=energy_after,
            requested_kw=requested_kw,
            executed_kw=executed,
            grid_kw=net_load_kw + executed,
        )
