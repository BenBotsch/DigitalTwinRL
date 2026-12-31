"""Regret of the strategies against the oracle, separate from their comparison."""

from collections.abc import Sequence
from dataclasses import dataclass

from ..domain.controller import is_oracle
from ..domain.episode import Scenario, StepRecord, TerminalRule
from .compare import InvalidComparisonError, check_episode, strategy_of
from .run_case import ReplayError, replay

TOLERANCE_EUR = 1e-4
"""Regret below zero that the gap of the solver and the terminal tolerance can explain."""


@dataclass(frozen=True, slots=True)
class Regret:
    """Additional cost of one strategy compared with the optimistic bound, in EUR."""

    scenario_sha256: str
    strategy: str
    cost_eur: float
    oracle_eur: float

    @property
    def regret_eur(self) -> float:
        """Cost of the strategy minus the cost of the oracle."""
        return self.cost_eur - self.oracle_eur


def calculate_regrets(
    scenario: Scenario,
    rule: TerminalRule,
    oracle: Sequence[StepRecord],
    strategies: Sequence[Sequence[StepRecord]],
) -> tuple[Regret, ...]:
    """Return the regret of each strategy in one scenario, in the given order.

    All records are calculated again with the limits, costs and data of the scenario. A run
    under other limits is therefore noticed, although its records do not contain them.

    Args:
        scenario: Scenario of all runs.
        rule: Energy at the start and at the end, fixed before the first run.
        oracle: Records of the oracle.
        strategies: Records of one complete episode of each strategy.

    Raises:
        InvalidComparisonError: If the oracle is missing or among the strategies, if an
            episode cannot be compared or belongs to other limits, or if a strategy is cheaper
            than the oracle.
        ValueError: If the records are not one complete episode.
    """
    if not strategies:
        raise InvalidComparisonError("there is no strategy to compare with the oracle")
    bound_id, oracle_eur = _checked(scenario, rule, oracle)
    if not is_oracle(bound_id):
        raise InvalidComparisonError(f"{bound_id} is no oracle")
    regrets: list[Regret] = []
    for records in strategies:
        strategy, cost_eur = _checked(scenario, rule, records)
        if is_oracle(strategy):
            raise InvalidComparisonError(f"{strategy} is an oracle and no strategy")
        if strategy in {entry.strategy for entry in regrets}:
            raise InvalidComparisonError(f"{strategy} appears twice")
        entry = Regret(scenario.sha256, strategy, cost_eur, oracle_eur)
        if entry.regret_eur < -TOLERANCE_EUR:
            raise InvalidComparisonError(
                f"{strategy} is cheaper than the oracle, so {bound_id} is no bound"
            )
        regrets.append(entry)
    return tuple(regrets)


def _checked(
    scenario: Scenario, rule: TerminalRule, records: Sequence[StepRecord]
) -> tuple[str, float]:
    """Return strategy and total cost after the replay under the limits of the scenario."""
    summary, cost_eur = check_episode("regret of", rule, records)
    try:
        replay(scenario, records)
    except ReplayError as error:
        raise InvalidComparisonError(f"{summary.episode}: {error}") from error
    return strategy_of(summary.episode), cost_eur
