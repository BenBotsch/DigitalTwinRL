"""Ports for the training of a learned strategy."""

from collections.abc import Sequence
from typing import Protocol

from ..domain.controller import Controller, Setting
from ..domain.episode import Scenario
from ..domain.training import Scaling


class TrainedPolicy(Protocol):
    """Result of one training. It does not learn after the training."""

    @property
    def training_steps(self) -> int:
        """Number of updates of the parameters."""
        ...

    @property
    def simulation_steps(self) -> int:
        """Number of simulated steps from which the policy learned."""
        ...

    def state_sha256(self) -> str:
        """Return the digest of everything that learning changes.

        It covers the parameters, the normaliser and, if there is one, the replay buffer.
        """
        ...

    def create(self, setting: Setting) -> Controller:
        """Return a strategy for one episode.

        Its ID ends with an underscore and the first twelve digits of `state_sha256`.
        """
        ...


class Trainer(Protocol):
    """Learning method with fixed settings."""

    def train(self, scenarios: Sequence[Scenario], scaling: Scaling, *, seed: int) -> TrainedPolicy:
        """Train a new policy on nothing but the given scenarios."""
        ...
