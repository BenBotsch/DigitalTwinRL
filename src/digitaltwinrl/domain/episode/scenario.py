"""One simulated case with its limits, cost parameters and seeds."""

from dataclasses import dataclass

from ..constraints import ConstraintSet
from ..tariff import CostSpec
from .episode import EpisodeSpec


@dataclass(frozen=True, slots=True, kw_only=True)
class Scenario:
    """Everything that defines an episode apart from the strategy.

    Attributes:
        id: Name of the scenario.
        sha256: Digest of the file, so that a record belongs to exactly one content.
        limits: Limits that every strategy obeys.
        costs: Cost parameters.
        spec: Start and data of the episode.
        scenario_seed: Seed from which the data was drawn. The data is already part of the
            scenario, so the simulation itself draws nothing.
        policy_seed: Seed for the random decisions of a strategy.
    """

    id: str
    sha256: str
    limits: ConstraintSet
    costs: CostSpec
    spec: EpisodeSpec
    scenario_seed: int
    policy_seed: int
