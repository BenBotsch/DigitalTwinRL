"""Record of one step, from which an episode can be replayed."""

from dataclasses import dataclass

from ..constraints import ConstraintEvent
from ..tariff import StepCost
from .episode import Observation


@dataclass(frozen=True, slots=True, kw_only=True)
class StepRecord:
    """Decision and result of one tick.

    An unsolvable step has a record as well, because it ends the episode. It was not executed,
    so its power, energy after the step and cost are None.

    Attributes:
        episode: Name of the episode.
        scenario_sha256: Digest of the scenario file.
        tick: Number of the step within the episode.
        step_hours: Length of the step.
        observation: What the strategy knew before its decision.
        requested_kw: Battery power requested by the strategy.
        executed_kw: Battery power after the projection.
        grid_kw: Grid power, positive for import.
        energy_before_kwh: Stored energy before the step.
        energy_after_kwh: Stored energy after the step.
        cost: Parts of the cost of the executed power.
        reward_eur: Negative total cost, or the negative penalty of a failed episode.
        event: Record of the intervention or of the unsolvable step, otherwise None.
    """

    episode: str
    scenario_sha256: str
    tick: int
    step_hours: float
    observation: Observation
    requested_kw: float
    executed_kw: float | None
    grid_kw: float | None
    energy_before_kwh: float
    energy_after_kwh: float | None
    cost: StepCost | None
    reward_eur: float
    event: ConstraintEvent | None
