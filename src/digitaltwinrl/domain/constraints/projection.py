"""Projection of a requested battery power onto the intersection of all limits.

Energy is in kWh, power in kW and time in hours. Positive battery power means
charging at the AC connection. Positive grid power means import.
"""

from dataclasses import dataclass
from enum import StrEnum
from math import isfinite

from ..plant import Plant

TOLERANCE_KW = 1e-9
"""Power below which a difference counts as rounding and not as a contradiction."""


class Limit(StrEnum):
    """Limit that changed a request or made a step unsolvable."""

    POWER = "power_limit"
    ENERGY = "energy_limit"
    RAMP = "ramp_limit"
    BATTERY_OUTAGE = "battery_outage"
    IMPORT = "import_limit"
    EXPORT = "export_limit"
    GRID_OUTAGE = "grid_outage"


@dataclass(frozen=True, slots=True)
class ConstraintSpec:
    """Validated limits outside the battery.

    Attributes:
        max_import_kw: Highest grid import as a positive amount.
        max_export_kw: Highest feed-in as a positive amount. Zero prohibits the export.
        max_ramp_kw_per_h: Highest increase of the battery power per hour, or None without
            a ramp limit. A decrease to zero is always permitted.
    """

    max_import_kw: float
    max_export_kw: float
    max_ramp_kw_per_h: float | None = None

    def __post_init__(self) -> None:
        for limit in (self.max_import_kw, self.max_export_kw):
            if not (isfinite(limit) and limit >= 0):
                raise ValueError("grid limits must be finite and not negative")
        ramp = self.max_ramp_kw_per_h
        if ramp is not None and not (isfinite(ramp) and ramp > 0):
            raise ValueError("the ramp limit must be finite and positive")


@dataclass(frozen=True, slots=True, kw_only=True)
class Conditions:
    """State of the simulated system at the start of one step.

    Attributes:
        tick: Number of the step within the episode.
        energy_kwh: Stored energy.
        net_load_kw: Load minus photovoltaic power, without the battery.
        step_hours: Length of the step.
        previous_kw: Executed battery power of the previous step, or None in the first step.
        battery_available: False during an outage of the battery.
        grid_available: False during an outage of the grid.
    """

    tick: int
    energy_kwh: float
    net_load_kw: float
    step_hours: float
    previous_kw: float | None
    battery_available: bool = True
    grid_available: bool = True

    def __post_init__(self) -> None:
        if self.tick < 0:
            raise ValueError("the tick must not be negative")
        if not isfinite(self.net_load_kw):
            raise ValueError("the net load must be finite")
        if self.previous_kw is not None and not isfinite(self.previous_kw):
            raise ValueError("the previous power must be finite")


@dataclass(frozen=True, slots=True)
class ConstraintEvent:
    """Record of a changed request or of an unsolvable step.

    An intervention changes a request, and the step stays permitted. A violation is the
    power by which a grid limit cannot be met. One event never contains both.

    Attributes:
        tick: Number of the step within the episode.
        requested_kw: Battery power requested by the strategy.
        projected_kw: Permitted battery power, or None if the step is unsolvable.
        bound_kw: Battery power at the limit that caused the event.
        cause: Limit that caused the event. For an unsolvable step it is the grid limit.
        conflict: Limit of the battery that contradicts the cause, only if unsolvable.
        violation_kw: Power that is missing to meet the grid limit, only if unsolvable.
    """

    tick: int
    requested_kw: float
    projected_kw: float | None
    bound_kw: float
    cause: Limit
    conflict: Limit | None = None
    violation_kw: float = 0.0

    @property
    def infeasible(self) -> bool:
        """Whether no battery power met all limits."""
        return self.projected_kw is None

    @property
    def intervention_kw(self) -> float:
        """Change of the request, or zero for an unsolvable step."""
        return 0.0 if self.projected_kw is None else self.projected_kw - self.requested_kw


@dataclass(frozen=True, slots=True)
class Projection:
    """Permitted battery power, with an event if it differs from the request."""

    power_kw: float
    event: ConstraintEvent | None


class InfeasibleStepError(RuntimeError):
    """No battery power meets all limits, so the step must not be executed."""

    def __init__(self, event: ConstraintEvent) -> None:
        super().__init__(
            f"tick {event.tick}: {event.cause} cannot be met because of {event.conflict}, "
            f"{event.violation_kw:.6g} kW are missing"
        )
        self.event = event


@dataclass(frozen=True, slots=True)
class _Interval:
    """Permitted battery power with the limit behind each end."""

    low: float
    low_cause: Limit
    high: float
    high_cause: Limit


class ConstraintSet:
    """Intersection of the battery limits with ramp, outage and grid limits."""

    def __init__(self, plant: Plant, spec: ConstraintSpec) -> None:
        self.plant = plant
        self.spec = spec

    def project(self, requested_kw: float, conditions: Conditions) -> Projection:
        """Return the permitted battery power that is closest to the request.

        Raises:
            ValueError: If the request is not finite or the state of the battery is invalid.
            InfeasibleStepError: If no battery power meets all limits. The caller must not
                execute the step.
        """
        if not isfinite(requested_kw):
            raise ValueError("requested power must be finite")
        battery, grid = self._battery(conditions), self._grid(conditions)
        low, low_cause = battery.low, battery.low_cause
        if grid.low > low:
            low, low_cause = grid.low, grid.low_cause
        high, high_cause = battery.high, battery.high_cause
        if grid.high < high:
            high, high_cause = grid.high, grid.high_cause

        if low - high > TOLERANCE_KW:
            # Each side alone has a solution, so exactly one end comes from the grid.
            above = grid.low > battery.low
            raise InfeasibleStepError(
                ConstraintEvent(
                    tick=conditions.tick,
                    requested_kw=requested_kw,
                    projected_kw=None,
                    bound_kw=low if above else high,
                    cause=low_cause if above else high_cause,
                    conflict=high_cause if above else low_cause,
                    violation_kw=low - high,
                )
            )
        if low > high:
            # The ends differ by rounding only. The battery limit is the one that is kept.
            low = high = min(battery.high, max(battery.low, high))
        # Adding zero turns a negative zero into zero, so that records stay uniform.
        power = min(high, max(low, requested_kw)) + 0.0
        if abs(power - requested_kw) <= TOLERANCE_KW:
            return Projection(power, None)
        cause = low_cause if power > requested_kw else high_cause
        return Projection(
            power, ConstraintEvent(conditions.tick, requested_kw, power, power, cause)
        )

    def _battery(self, conditions: Conditions) -> _Interval:
        """Return the limits of the battery. The interval always contains zero."""
        low, high = self.plant.power_bounds(conditions.energy_kwh, conditions.step_hours)
        if not conditions.battery_available:
            return _Interval(0.0, Limit.BATTERY_OUTAGE, 0.0, Limit.BATTERY_OUTAGE)
        max_kw = self.plant.battery.max_kw
        low_cause = Limit.POWER if low == -max_kw else Limit.ENERGY
        high_cause = Limit.POWER if high == max_kw else Limit.ENERGY
        ramp, previous = self.spec.max_ramp_kw_per_h, conditions.previous_kw
        if ramp is not None and previous is not None:
            change = ramp * conditions.step_hours
            # The way to zero is always open. Otherwise a battery that runs empty or fails
            # during a discharge would contradict its own ramp limit.
            slowest, fastest = min(0.0, previous - change), max(0.0, previous + change)
            if slowest > low:
                low, low_cause = slowest, Limit.RAMP
            if fastest < high:
                high, high_cause = fastest, Limit.RAMP
        return _Interval(low, low_cause, high, high_cause)

    def _grid(self, conditions: Conditions) -> _Interval:
        """Return the battery power that keeps the grid power within its limits."""
        net = conditions.net_load_kw
        if not conditions.grid_available:
            return _Interval(-net, Limit.GRID_OUTAGE, -net, Limit.GRID_OUTAGE)
        return _Interval(
            -self.spec.max_export_kw - net,
            Limit.EXPORT,
            self.spec.max_import_kw - net,
            Limit.IMPORT,
        )
