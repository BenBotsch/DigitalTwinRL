"""Simulated forecast that adds an adjustable error to the true values of a scenario."""

from datetime import datetime, timedelta
from hashlib import sha256
from itertools import accumulate
from math import isfinite, sqrt
from random import Random
from statistics import pstdev

from ...domain.episode import Scenario
from ...domain.tariff import POWERS, UNITS, ForecastSeries, ForecastVintage

VERSION = "synthetic@1"
# Both prices share their error, so that a forecast invents no difference between them.
SOURCES = {"load_kw": "load", "pv_kw": "pv", "buy_eur_kwh": "price", "sell_eur_kwh": "price"}


class SyntheticForecast:
    """Forecast for the simulation. It knows the future and returns it with an error.

    The error is the sum of one random change per step from the decision to the end of the
    predicted step. It therefore grows with the root of the lead time, and a later vintage
    corrects the earlier one. Its standard deviation after 24 hours is `error` times the scale,
    which is the true value for a power and the standard deviation of the price in the episode
    for a price. A power below zero becomes zero, and a price is never clipped.

    An error of zero is perfect foresight. A strategy that uses it counts as an oracle.

    Args:
        scenario: Source of the true values and of the seed. The policy seed has no influence.
        error: Relative error after 24 hours, such as 0.2.
        horizon_steps: Number of predicted steps. Steps without data in the scenario are None.
    """

    def __init__(self, scenario: Scenario, *, error: float, horizon_steps: int) -> None:
        if not (isfinite(error) and error >= 0):
            raise ValueError("the error must be finite and not negative")
        if horizon_steps < 1:
            raise ValueError("the horizon needs at least one step")
        self._spec = spec = scenario.spec
        self._error = float(error)
        self._horizon_steps = horizon_steps
        rows = [*spec.ticks, *([spec.following] if spec.following else [])]
        self._true = {name: [float(getattr(row, name)) for row in rows] for name in UNITS}
        self._scales = {name: pstdev(self._true[name]) for name in UNITS if name not in POWERS}
        root = sqrt(spec.step_hours / 24)
        self._walks = {
            source: _walk(f"{scenario.scenario_seed}:{source}", len(rows), root)
            for source in SOURCES.values()
        }
        setting = f"{VERSION}:{self._error!r}:{horizon_steps}:{scenario.scenario_seed}"
        self._model_hash = sha256(setting.encode()).hexdigest()

    def predict(self, decision_utc: datetime) -> ForecastVintage:
        """Return the vintage that is issued and available at the time of the decision.

        Raises:
            ValueError: If no step of the scenario starts at this time.
        """
        spec = self._spec
        tick = round((decision_utc - spec.start_utc) / timedelta(hours=spec.step_hours))
        if not (0 <= tick < spec.decisions and spec.time_of(tick) == decision_utc):
            raise ValueError(f"no step of the scenario starts at {decision_utc.isoformat()}")
        steps = range(tick, tick + self._horizon_steps)
        return ForecastVintage(
            issued_at=decision_utc,
            available_at=decision_utc,
            step_hours=spec.step_hours,
            targets=tuple(
                ForecastSeries(name, unit, tuple(self._value(name, tick, step) for step in steps))
                for name, unit in UNITS.items()
            ),
            model_hash=self._model_hash,
        )

    def _value(self, name: str, tick: int, step: int) -> float | None:
        true, walk = self._true[name], self._walks[SOURCES[name]]
        if step >= len(true):
            return None
        error = self._error * (walk[step + 1] - walk[tick])
        if name in POWERS:
            return true[step] * max(0.0, 1 + error)
        return true[step] + self._scales[name] * error


def _walk(seed: str, steps: int, scale: float) -> list[float]:
    """Return the sums of random changes with mean zero and the standard deviation `scale`.

    Twelve uniform numbers approximate a normal one. Unlike a logarithm, this gives the same
    digits on every platform, which the exact comparison of a replay needs.
    """
    random = Random(int.from_bytes(sha256(seed.encode()).digest()))
    changes = (scale * (sum(random.random() for _ in range(12)) - 6) for _ in range(steps))
    return list(accumulate(changes, initial=0.0))
