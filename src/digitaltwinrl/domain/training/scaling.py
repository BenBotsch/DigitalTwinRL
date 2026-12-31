from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import fsum, sqrt

from ..episode import MEASUREMENTS, Scenario
from .plan import TrainingPlan


@dataclass(frozen=True, slots=True)
class Scaling:
    """Normaliser of the measured values. It has no method that changes it.

    Attributes:
        means: Mean of each measured value in its unit.
        spreads: Standard deviation in the same unit, or 1 for a constant value.
        training: Digests of the training scenarios.
    """

    means: Mapping[str, float]
    spreads: Mapping[str, float]
    training: tuple[str, ...]

    def apply(self, name: str, value: float) -> float:
        """Return the value without its unit. The mean of the training becomes zero."""
        return (value - self.means[name]) / self.spreads[name]


def fit_scaling(plan: TrainingPlan, scenarios: Sequence[Scenario]) -> Scaling:
    """Determine mean and spread of each measured value in the training data.

    Every step counts once. Values that a strategy would not have received are left out.

    Raises:
        LeakageError: If a scenario does not belong to the training partition.
        ValueError: If a scenario appears twice or a measured value never arrives.
    """
    plan.select("train", scenarios)
    means, spreads = {}, {}
    for name in MEASUREMENTS:
        values: list[float] = [
            getattr(tick, name)
            for scenario in scenarios
            for tick in scenario.spec.ticks
            if name not in tick.missing
        ]
        if not values:
            raise ValueError(f"the training data contains no {name}")
        if min(values) == max(values):
            means[name], spreads[name] = values[0], 1.0
            continue
        mean = fsum(values) / len(values)
        means[name] = mean
        spreads[name] = sqrt(fsum((value - mean) ** 2 for value in values) / len(values))
    return Scaling(means, spreads, tuple(scenario.sha256 for scenario in scenarios))
