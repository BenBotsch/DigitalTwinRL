"""State of one simulated episode between the decisions of a strategy.

Energy is in kWh, power in kW, time in hours and prices in EUR per kWh.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import isfinite

from ..constraints import Conditions, ConstraintEvent, ConstraintSet, InfeasibleStepError
from ..plant import PlantStep
from ..tariff import UNITS, CostSpec, ForecastVintage, Price, StepCost, step_cost

MEASUREMENTS = tuple(UNITS)
"""Names of the measured values in the order of every observation."""


@dataclass(frozen=True, slots=True, kw_only=True)
class TickData:
    """True values of one step. Load and photovoltaic power are constant during the step.

    Attributes:
        load_kw: Consumption of the building as a positive amount.
        pv_kw: Photovoltaic generation as a positive amount.
        buy_eur_kwh: Price for the import.
        sell_eur_kwh: Payment for the feed-in.
        battery_available: False during an outage of the battery.
        grid_available: False during an outage of the grid.
        missing: Names of the values that the strategy does not receive. The simulation
            still uses the true values.
    """

    load_kw: float
    pv_kw: float
    buy_eur_kwh: float
    sell_eur_kwh: float
    battery_available: bool = True
    grid_available: bool = True
    missing: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        for power in (self.load_kw, self.pv_kw):
            if not (isfinite(power) and power >= 0):
                raise ValueError("load and photovoltaic power must be finite and not negative")
        if not (isfinite(self.buy_eur_kwh) and isfinite(self.sell_eur_kwh)):
            raise ValueError("prices must be finite")
        if not self.missing <= set(MEASUREMENTS):
            raise ValueError(f"unknown measurements: {sorted(self.missing - set(MEASUREMENTS))}")


@dataclass(frozen=True, slots=True, kw_only=True)
class EpisodeSpec:
    """Start and data of one episode.

    Attributes:
        start_utc: Start of the first step in UTC.
        step_hours: Length of every step.
        initial_kwh: Stored energy at the start.
        ticks: One entry per executed step.
        following: Values after the last step, if the process continues there and only the
            episode is cut off. None means that the horizon is truly finite.
        forecasts: Vintage that is available at each decision, or None if there is none at that
            time. It is empty if the scenario has no forecast at all.
    """

    start_utc: datetime
    step_hours: float
    initial_kwh: float
    ticks: tuple[TickData, ...]
    following: TickData | None = None
    forecasts: tuple[ForecastVintage | None, ...] = ()

    def __post_init__(self) -> None:
        if self.start_utc.utcoffset() != timedelta(0):
            raise ValueError("the start must be given in UTC")
        if not (isfinite(self.step_hours) and self.step_hours > 0):
            raise ValueError("step length must be finite and positive")
        if not self.ticks:
            raise ValueError("an episode needs at least one step")
        if self.forecasts:
            self._check_forecasts()

    @property
    def decisions(self) -> int:
        """Number of times at which a strategy can decide.

        After a cut-off the process continues, so the state after the last step counts as well.
        """
        return len(self.ticks) + (self.following is not None)

    @property
    def horizon_steps(self) -> int:
        """Number of predicted steps, or 0 without a forecast."""
        return next((vintage.horizon_steps for vintage in self.forecasts if vintage), 0)

    @property
    def forecast_model(self) -> str | None:
        """Digest of the forecast model, or None without a forecast."""
        return next((vintage.model_hash for vintage in self.forecasts if vintage), None)

    @property
    def finite_horizon(self) -> bool:
        """Whether the last step is a real end and not an external time limit."""
        return self.following is None

    def time_of(self, tick: int) -> datetime:
        """Return the start of a step in UTC."""
        return self.start_utc + timedelta(hours=tick * self.step_hours)

    def _check_forecasts(self) -> None:
        if len(self.forecasts) != self.decisions:
            raise ValueError(f"{len(self.forecasts)} forecasts for {self.decisions} decisions")
        if not self.horizon_steps:
            raise ValueError("there is no forecast at any tick")
        for tick, vintage in enumerate(self.forecasts):
            if vintage is None:
                continue
            decision = self.time_of(tick)
            if vintage.available_at > decision:
                raise ValueError(
                    f"tick {tick}: the forecast is available at "
                    f"{vintage.available_at.isoformat()}, after the decision at "
                    f"{decision.isoformat()}"
                )
            if vintage.step_hours != self.step_hours:
                raise ValueError(f"tick {tick}: the forecast has another step length")
            if (vintage.horizon_steps, vintage.model_hash) != (
                self.horizon_steps,
                self.forecast_model,
            ):
                raise ValueError(f"tick {tick}: the forecast has another horizon or model")
            vintage.window(decision)  # Rejects a forecast whose steps start at other times.


@dataclass(frozen=True, slots=True)
class Measurement:
    """Last received value, or None before the first one.

    Attributes:
        value: Last value that the strategy received.
        current: Whether the value was measured at this tick.
    """

    value: float | None
    current: bool


@dataclass(frozen=True, slots=True)
class Observation:
    """Everything that a strategy knows before its decision.

    Attributes:
        tick: Number of the step within the episode.
        time_utc: Start of the step.
        energy_kwh: Stored energy, which is always known.
        measurements: One entry per name in `MEASUREMENTS`.
        previous_kw: Executed battery power of the previous step, or None in the first step.
        battery_available: False during an outage of the battery.
        grid_available: False during an outage of the grid.
        remaining_hours: Time to the end of a finite horizon, otherwise None.
        forecast: Newest forecast that is available now, or None if there is none.
        peak_kw: Highest import of the billing period so far, or None without a peak charge.
    """

    tick: int
    time_utc: datetime
    energy_kwh: float
    measurements: Mapping[str, Measurement]
    previous_kw: float | None
    battery_available: bool
    grid_available: bool
    remaining_hours: float | None
    forecast: ForecastVintage | None
    peak_kw: float | None


@dataclass(frozen=True, slots=True)
class Transition:
    """One executed step.

    Attributes:
        tick: Number of the step within the episode.
        requested_kw: Battery power requested by the strategy, before the projection.
        step: Result of the plant, which received the permitted power.
        cost: Cost of the executed power.
        event: Record of the intervention, or None.
    """

    tick: int
    requested_kw: float
    step: PlantStep
    cost: StepCost
    event: ConstraintEvent | None


@dataclass(frozen=True, slots=True)
class EpisodeFailure:
    """Time and cause of an unsolvable step."""

    time_utc: datetime
    event: ConstraintEvent


class Episode:
    """One run through the data of an episode. A new run needs a new object."""

    def __init__(self, limits: ConstraintSet, costs: CostSpec, spec: EpisodeSpec) -> None:
        if not limits.plant.battery.contains(spec.initial_kwh):
            raise ValueError("the initial energy is outside the battery limits")
        self._limits = limits
        self._costs = costs
        self._spec = spec
        self._tick = 0
        self._energy_kwh = spec.initial_kwh
        self._previous_kw: float | None = None
        charge = costs.peak_charge
        self._peak_kw = None if charge is None else charge.previous_kw
        self._failure: EpisodeFailure | None = None
        self._battery_available = self._grid_available = True
        self._received = dict.fromkeys(MEASUREMENTS, Measurement(None, False))
        self._measure()

    @property
    def tick(self) -> int:
        """Number of the next step, which equals the number of executed steps."""
        return self._tick

    @property
    def energy_kwh(self) -> float:
        """Stored energy after the last executed step."""
        return self._energy_kwh

    @property
    def failure(self) -> EpisodeFailure | None:
        """Time and cause if the episode failed, otherwise None."""
        return self._failure

    @property
    def ended(self) -> bool:
        """Whether no further step is possible."""
        return self._failure is not None or self._tick == len(self._spec.ticks)

    def observe(self) -> Observation:
        """Return what the strategy knows now. After the last step it is the final state."""
        spec = self._spec
        remaining = (len(spec.ticks) - self._tick) * spec.step_hours
        return Observation(
            tick=self._tick,
            time_utc=spec.time_of(self._tick),
            energy_kwh=self._energy_kwh,
            measurements=dict(self._received),
            previous_kw=self._previous_kw,
            battery_available=self._battery_available,
            grid_available=self._grid_available,
            remaining_hours=remaining if spec.finite_horizon else None,
            forecast=spec.forecasts[self._tick] if self._tick < len(spec.forecasts) else None,
            peak_kw=self._peak_kw,
        )

    def advance(self, requested_kw: float) -> Transition:
        """Project the request, execute it and move on to the next tick.

        Raises:
            ValueError: If the request is not finite. The state does not change.
            RuntimeError: If the episode has ended.
            InfeasibleStepError: If no battery power meets all limits. The step is not
                executed, and the episode has failed.
        """
        if self.ended:
            raise RuntimeError("the episode has ended")
        data, step_hours = self._spec.ticks[self._tick], self._spec.step_hours
        net_load_kw = data.load_kw - data.pv_kw
        conditions = Conditions(
            tick=self._tick,
            energy_kwh=self._energy_kwh,
            net_load_kw=net_load_kw,
            step_hours=step_hours,
            previous_kw=self._previous_kw,
            battery_available=data.battery_available,
            grid_available=data.grid_available,
        )
        try:
            projection = self._limits.project(requested_kw, conditions)
        except InfeasibleStepError as error:
            self._failure = EpisodeFailure(self._spec.time_of(self._tick), error.event)
            raise
        event = projection.event
        step = self._limits.plant.step(
            self._energy_kwh, projection.power_kw, net_load_kw=net_load_kw, step_hours=step_hours
        )
        cost = step_cost(
            step,
            Price(data.buy_eur_kwh, data.sell_eur_kwh),
            self._costs,
            step_hours=step_hours,
            intervention_kw=event.intervention_kw if event else 0.0,
            peak_kw=self._peak_kw,
        )
        transition = Transition(self._tick, requested_kw, step, cost, event)
        self._tick += 1
        self._energy_kwh = step.energy_after_kwh
        self._previous_kw = step.executed_kw
        if self._peak_kw is not None:
            self._peak_kw = max(self._peak_kw, step.grid_kw)
        self._measure()
        return transition

    def _measure(self) -> None:
        """Receive the values of the current tick and mark those that did not arrive.

        After a real end nothing follows, so the last availability is kept.
        """
        ticks = self._spec.ticks
        data = ticks[self._tick] if self._tick < len(ticks) else self._spec.following
        if data is not None:
            self._battery_available = data.battery_available
            self._grid_available = data.grid_available
        for name in MEASUREMENTS:
            if data is None or name in data.missing:
                self._received[name] = Measurement(self._received[name].value, False)
            else:
                self._received[name] = Measurement(getattr(data, name), True)
