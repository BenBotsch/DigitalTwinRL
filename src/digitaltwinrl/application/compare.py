"""Comparison of two strategies that is blocked if their energy at the end differs."""

from collections.abc import Sequence
from dataclasses import dataclass

from ..domain.controller import is_oracle
from ..domain.episode import EpisodeSummary, StepRecord, TerminalRule, summarise
from ..domain.tariff import POWERS


class InvalidComparisonError(ValueError):
    """The episodes do not permit a statement about the difference in cost."""


@dataclass(frozen=True, slots=True)
class CostPair:
    """Total cost of both strategies in the same scenario, in EUR."""

    scenario_sha256: str
    baseline_eur: float
    candidate_eur: float

    @property
    def difference_eur(self) -> float:
        """Candidate minus baseline. A negative value means that the candidate is cheaper."""
        return self.candidate_eur - self.baseline_eur


def compare_costs(
    rule: TerminalRule,
    baseline: Sequence[Sequence[StepRecord]],
    candidate: Sequence[Sequence[StepRecord]],
) -> tuple[CostPair, ...]:
    """Return the costs of all pairs, or none at all.

    One rule holds for both sides. It is checked against the stored energy in the records, so
    a target that a strategy only plans has no effect. An invalid episode blocks the whole
    comparison, because leaving it out would favour the strategy that caused it.

    Args:
        rule: Energy at the start and at the end, fixed before the first run.
        baseline: Records of each episode of the reference strategy.
        candidate: Records of the other strategy for the same scenarios in the same order.

    Raises:
        InvalidComparisonError: If an episode misses the target, failed or has no real end, or
            if the two sides do not belong together, got different forecasts or know the
            future. The oracle belongs to `calculate_regrets`.
        ValueError: If the records are not one complete episode.
    """
    if len(baseline) != len(candidate):
        raise InvalidComparisonError(
            f"the sides have {len(baseline)} and {len(candidate)} episodes"
        )
    if not baseline:
        raise InvalidComparisonError("there is no episode to compare")
    sides = [_side("baseline", rule, baseline), _side("candidate", rule, candidate)]
    pairs = []
    for (first, first_eur), (second, second_eur), *episodes in zip(
        *sides, baseline, candidate, strict=True
    ):
        if first.scenario_sha256 != second.scenario_sha256:
            raise InvalidComparisonError(
                f"{first.episode} and {second.episode} have different scenarios"
            )
        given = [[row.observation.forecast for row in rows] for rows in episodes]
        if given[0] != given[1]:
            raise InvalidComparisonError(
                f"{first.episode} and {second.episode} got different forecasts"
            )
        pairs.append(CostPair(first.scenario_sha256, first_eur, second_eur))
    return tuple(pairs)


def _side(
    name: str, rule: TerminalRule, episodes: Sequence[Sequence[StepRecord]]
) -> list[tuple[EpisodeSummary, float]]:
    """Return summary and total cost of each episode after all checks of one side."""
    checked = [check_episode(name, rule, records) for records in episodes]
    names = [summary.episode for summary, _ in checked]
    if len(set(names)) != len(names):
        raise InvalidComparisonError(f"the {name} contains an episode twice")
    strategies = set(map(strategy_of, names))
    if any(map(is_oracle, strategies)):
        raise InvalidComparisonError(f"the {name} is an oracle, which is no competitor")
    if len(strategies) != 1:
        raise InvalidComparisonError(
            f"the {name} contains several strategies: {sorted(strategies)}"
        )
    return checked


def strategy_of(episode: str) -> str:
    """Return the ID of the strategy, which `run_case` writes into the name of the episode."""
    return episode.split("/")[1]


def check_episode(
    name: str, rule: TerminalRule, records: Sequence[StepRecord]
) -> tuple[EpisodeSummary, float]:
    """Return summary and total cost of an episode whose cost can be compared.

    Raises:
        InvalidComparisonError: If the episode misses the target, failed, has no real end or
            got a perfect forecast.
        ValueError: If the records are not one complete episode.
    """
    summary = summarise(records)
    prefix = f"{name} {summary.episode}"
    if summary.failure is not None:
        raise InvalidComparisonError(f"{prefix} failed at tick {summary.failure.tick}")
    if records[-1].observation.remaining_hours is None:
        raise InvalidComparisonError(f"{prefix} has no finite horizon and therefore no real end")
    start_kwh, end_kwh = records[0].energy_before_kwh, summary.terminal_kwh
    if not rule.met_by(start_kwh):
        raise InvalidComparisonError(
            f"{prefix} starts with {start_kwh} kWh instead of {rule.target_kwh} kWh"
        )
    # Every executed episode has both values. The check for None only satisfies the types.
    if end_kwh is None or summary.cost_eur is None or not rule.met_by(end_kwh):
        raise InvalidComparisonError(
            f"{prefix} ends with {end_kwh} kWh instead of {rule.target_kwh} kWh"
        )
    if _knows_the_future(records):
        raise InvalidComparisonError(f"{prefix} knows the future, because its forecast is perfect")
    return summary, summary.cost_eur


def _knows_the_future(records: Sequence[StepRecord]) -> bool:
    """Return whether the forecast predicted every later load and generation exactly.

    A price is not checked, because it can be published in advance. A power of zero is no
    evidence, because there is no generation at night.
    """
    evidence = False
    for tick, record in enumerate(records):
        observation = record.observation
        if observation.forecast is None:
            continue
        window = observation.forecast.window(observation.time_utc)
        for name in POWERS:
            for predicted, later in zip(window[name][1:], records[tick + 1 :], strict=False):
                seen = later.observation.measurements[name]
                if predicted is None or not seen.current:
                    continue
                if predicted != seen.value:
                    return False
                evidence = evidence or predicted != 0
    return evidence
