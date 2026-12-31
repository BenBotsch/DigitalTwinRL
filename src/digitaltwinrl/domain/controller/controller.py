from dataclasses import dataclass
from typing import Protocol, Self

from ..constraints import ConstraintSet
from ..episode import Observation, Scenario
from ..tariff import CostSpec

ORACLE = "oracle@"
"""Start of the ID of every oracle. It separates the optimistic bound from the strategies."""


def is_oracle(controller_id: str) -> bool:
    """Return whether an ID belongs to an oracle, also inside a shell such as the return."""
    return controller_id.startswith(ORACLE)


@dataclass(frozen=True, slots=True)
class Setting:
    """Everything that a strategy knows before an episode starts.

    Attributes:
        limits: Limits of battery and grid.
        costs: Cost parameters.
        step_hours: Length of every step.
    """

    limits: ConstraintSet
    costs: CostSpec
    step_hours: float

    @classmethod
    def of(cls, scenario: Scenario) -> Self:
        """Return the part of a scenario that contains no data of its steps."""
        return cls(scenario.limits, scenario.costs, scenario.spec.step_hours)


class Controller(Protocol):
    """Strategy that decides once per step. Every episode gets a new object."""

    @property
    def id(self) -> str:
        """Name and version such as `idle@1`.

        A strategy with fitted parameters adds them after an underscore. Two objects with the
        same ID must decide in the same way, because the ID names the episode in the log.
        """
        ...

    def act(self, observation: Observation, *, seed: int) -> float:
        """Return the requested battery power in kW, which is positive for charging.

        The result depends on the setting, the observation and the seed only. A memory of
        earlier calls is not permitted, because a restart does not repeat them.
        """
        ...


class IdleController:
    """Strategy D0, which never asks for battery power."""

    id = "idle@1"

    def __init__(self, setting: Setting) -> None:
        """Accept the setting like every other strategy, although it is not needed."""

    def act(self, observation: Observation, *, seed: int) -> float:
        """Request zero."""
        return 0.0
