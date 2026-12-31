from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import isfinite

from ..constraints import Conditions, InfeasibleStepError
from ..episode import Observation, Scenario
from .controller import Setting


@dataclass(frozen=True, slots=True)
class PriceThresholds:
    """Price limits together with the data from which they were determined.

    Attributes:
        low_eur_kwh: The rule charges at this price and below.
        high_eur_kwh: The rule discharges at this price and above.
        trained_until_utc: End of the last training step.
        training: Digests of the training scenarios.
    """

    low_eur_kwh: float
    high_eur_kwh: float
    trained_until_utc: datetime
    training: tuple[str, ...]

    def __post_init__(self) -> None:
        low, high = self.low_eur_kwh, self.high_eur_kwh
        if not (isfinite(low) and isfinite(high) and low < high):
            raise ValueError(f"the low limit {low} must be finite and below the high limit {high}")
        if self.trained_until_utc.utcoffset() != timedelta(0):
            raise ValueError("the end of the training must be given in UTC")


def fit_thresholds(
    training: Sequence[Scenario], *, low_share: float, high_share: float
) -> PriceThresholds:
    """Determine the price limits as quantiles of the import prices in the training data.

    Prices that a strategy would not have received are left out. A quantile between two
    prices is interpolated linearly.

    Args:
        training: Scenarios of the training period. Every step counts once.
        low_share: Share of the prices below the low limit, from 0 to 1.
        high_share: Share of the prices below the high limit, from 0 to 1.

    Raises:
        ValueError: If a share is invalid, a scenario appears twice, there is no price or
            both limits are equal, as for a constant tariff.
    """
    if not 0 <= low_share < high_share <= 1:
        raise ValueError("the low share must be below the high share, both from 0 to 1")
    digests = tuple(scenario.sha256 for scenario in training)
    if len(set(digests)) != len(digests):
        raise ValueError("a training scenario appears twice")
    prices = sorted(
        tick.buy_eur_kwh
        for scenario in training
        for tick in scenario.spec.ticks
        if "buy_eur_kwh" not in tick.missing
    )
    if not prices:
        raise ValueError("the training data contains no price")
    return PriceThresholds(
        low_eur_kwh=_quantile(prices, low_share),
        high_eur_kwh=_quantile(prices, high_share),
        trained_until_utc=max(
            scenario.spec.start_utc
            + timedelta(hours=len(scenario.spec.ticks) * scenario.spec.step_hours)
            for scenario in training
        ),
        training=digests,
    )


class PriceRule:
    """Strategy D1 with fixed price limits and a rule for photovoltaic surplus.

    A low price charges with full power. Otherwise a surplus is stored, and a high price
    discharges as much as the building needs. The rule never sells stored energy.
    """

    def __init__(self, setting: Setting, thresholds: PriceThresholds) -> None:
        self.thresholds = thresholds
        self._setting = setting

    @property
    def id(self) -> str:
        """Name and version with both price limits in EUR per kWh."""
        limits = self.thresholds
        return f"rule@1_low_{limits.low_eur_kwh}_high_{limits.high_eur_kwh}"

    def act(self, observation: Observation, *, seed: int) -> float:
        """Decide from the last received values and stay within the limits they imply.

        Raises:
            ValueError: If the step lies in the training period, so that the price limits
                would already contain its price.
        """
        if observation.time_utc < self.thresholds.trained_until_utc:
            raise ValueError("the step lies in the training period of the price limits")
        seen = observation.measurements
        load_kw, pv_kw = seen["load_kw"].value, seen["pv_kw"].value
        if load_kw is None or pv_kw is None:
            return 0.0  # Without the net load, the grid limits are unknown as well.
        net_load_kw = load_kw - pv_kw
        request = self._request(net_load_kw, seen["buy_eur_kwh"].value)
        conditions = Conditions(
            tick=observation.tick,
            energy_kwh=observation.energy_kwh,
            net_load_kw=net_load_kw,
            step_hours=self._setting.step_hours,
            previous_kw=observation.previous_kw,
            battery_available=observation.battery_available,
            grid_available=observation.grid_available,
        )
        try:
            return self._setting.limits.project(request, conditions).power_kw
        except InfeasibleStepError:
            return request  # The episode decides on the true values whether the step fails.

    def _request(self, net_load_kw: float, price: float | None) -> float:
        if price is not None and price <= self.thresholds.low_eur_kwh:
            return self._setting.limits.plant.battery.max_kw
        if net_load_kw < 0 or (price is not None and price >= self.thresholds.high_eur_kwh):
            return -net_load_kw
        return 0.0


def _quantile(ordered: Sequence[float], share: float) -> float:
    position = share * (len(ordered) - 1)
    below = int(position)
    above = min(below + 1, len(ordered) - 1)
    return ordered[below] + (position - below) * (ordered[above] - ordered[below])
