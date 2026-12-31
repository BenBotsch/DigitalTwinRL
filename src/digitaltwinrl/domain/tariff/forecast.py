"""Forecasts of load, photovoltaic power and prices with the time of their release."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from math import isfinite

UNITS = {"load_kw": "kW", "pv_kw": "kW", "buy_eur_kwh": "EUR/kWh", "sell_eur_kwh": "EUR/kWh"}
"""Targets of every forecast in their order. The names are those of the measured values."""

POWERS = ("load_kw", "pv_kw")
"""Targets that are positive amounts. A price may be negative and is never clipped."""

ROUNDING = timedelta(milliseconds=1)


@dataclass(frozen=True, slots=True)
class ForecastSeries:
    """Predicted values of one target.

    Attributes:
        name: Name of the target.
        unit: Unit of the values.
        values: One value per step. None marks a step without a forecast.
    """

    name: str
    unit: str
    values: tuple[float | None, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class ForecastVintage:
    """One release of a forecast. It is never changed, because all strategies share it.

    Attributes:
        issued_at: Start of the first predicted step in UTC. Nothing measured later was used.
        available_at: Time in UTC from which a strategy may use the forecast.
        step_hours: Length of every step.
        targets: One series per target in the order of `UNITS`, all with the same length.
        model_hash: SHA-256 digest of the model with all of its settings.
    """

    issued_at: datetime
    available_at: datetime
    step_hours: float
    targets: tuple[ForecastSeries, ...]
    model_hash: str

    def __post_init__(self) -> None:
        for time in (self.issued_at, self.available_at):
            if time.utcoffset() != timedelta(0):
                raise ValueError("the times of a forecast must be given in UTC")
        if self.available_at < self.issued_at:
            raise ValueError("a forecast cannot be available before it is issued")
        if not (isfinite(self.step_hours) and self.step_hours > 0):
            raise ValueError("step length must be finite and positive")
        if [(series.name, series.unit) for series in self.targets] != list(UNITS.items()):
            raise ValueError(f"a forecast needs these targets and units in this order: {UNITS}")
        if len({len(series.values) for series in self.targets}) != 1 or not self.horizon_steps:
            raise ValueError("all targets need the same number of steps and at least one")
        for series in self.targets:
            known = [value for value in series.values if value is not None]
            if not all(map(isfinite, known)):
                raise ValueError(f"{series.name}: a predicted value must be finite")
            if series.name in POWERS and min(known, default=0.0) < 0:
                raise ValueError(f"{series.name}: a predicted power must not be negative")
        if len(self.model_hash) != 64 or not set(self.model_hash) <= set("0123456789abcdef"):
            raise ValueError("the model hash must be a SHA-256 digest in lower case")

    @property
    def horizon_steps(self) -> int:
        """Number of predicted steps."""
        return len(self.targets[0].values)

    def window(self, time_utc: datetime) -> dict[str, tuple[float | None, ...]]:
        """Return the values by target for the steps that start at `time_utc` or later.

        The length is always the horizon. An older forecast ends earlier, so the steps after
        its end are None.

        Raises:
            ValueError: If no step of the forecast grid starts at this time.
        """
        skipped = round((time_utc - self.issued_at) / timedelta(hours=self.step_hours))
        start = self.issued_at + timedelta(hours=skipped * self.step_hours)
        if skipped < 0 or abs(time_utc - start) > ROUNDING:
            raise ValueError(f"no step of the forecast starts at {time_utc.isoformat()}")
        gap = (None,) * min(skipped, self.horizon_steps)
        return {series.name: series.values[skipped:] + gap for series in self.targets}
