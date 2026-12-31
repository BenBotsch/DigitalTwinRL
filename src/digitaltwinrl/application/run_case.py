"""Run, continue and replay one scenario."""

import re
from collections.abc import Callable, Sequence
from hashlib import sha256

from ..domain.constraints import InfeasibleStepError
from ..domain.episode import Episode, Observation, Scenario, StepRecord
from ..ports import EpisodeLog

type Policy = Callable[[Observation, int], float]
"""Returns the requested battery power in kW from an observation and a seed.

The seed belongs to the policy seed and the tick. The answer must depend on nothing else,
because a restart does not ask again for the recorded ticks.
"""

STRATEGY = re.compile(r"[a-z0-9][a-z0-9._@-]*")


class ReplayError(RuntimeError):
    """The records do not belong to the scenario, or the simulation gives another result."""


def run_case(
    scenario: Scenario, policy: Policy, log: EpisodeLog, *, strategy: str
) -> tuple[StepRecord, ...]:
    """Run an episode to its end and return all of its records.

    An episode that the log already contains is replayed and continues with the first tick
    without a record. The policy decides once for each new tick.

    Args:
        scenario: Case that is simulated.
        policy: Decision of the strategy.
        log: Place of the records.
        strategy: Name and version of the strategy, such as `rule@1`.

    Raises:
        ValueError: If the name is invalid, the policy returns no finite number or the log
            is damaged.
        ReplayError: If the stored records do not fit the scenario.
    """
    if not STRATEGY.fullmatch(strategy):
        raise ValueError(f"invalid name of a strategy: {strategy!r}")
    name = f"{scenario.id}/{strategy}/s{scenario.scenario_seed}/p{scenario.policy_seed}"
    records = list(log.read(name))
    episode = replay(scenario, records)
    while not episode.ended:
        requested_kw = policy(episode.observe(), _tick_seed(scenario.policy_seed, episode.tick))
        record = _execute(scenario, episode, name, float(requested_kw))
        log.append(record)
        records.append(record)
    return tuple(records)


def replay(scenario: Scenario, records: Sequence[StepRecord]) -> Episode:
    """Calculate the recorded requests again and return the episode after the last one.

    Raises:
        ReplayError: If a result differs from its record in any value.
    """
    episode = Episode(scenario.limits, scenario.costs, scenario.spec)
    for number, record in enumerate(records):
        if episode.ended:
            raise ReplayError(f"tick {number}: the episode has already ended")
        again = _execute(scenario, episode, records[0].episode, record.requested_kw)
        if again != record:
            raise ReplayError(f"tick {number}: the record does not fit the scenario")
    return episode


def _execute(scenario: Scenario, episode: Episode, name: str, requested_kw: float) -> StepRecord:
    """Execute one step and describe it, also if it is unsolvable."""
    observation, energy_kwh = episode.observe(), episode.energy_kwh
    try:
        done = episode.advance(requested_kw)
    except InfeasibleStepError as error:
        return StepRecord(
            episode=name,
            scenario_sha256=scenario.sha256,
            tick=observation.tick,
            step_hours=scenario.spec.step_hours,
            observation=observation,
            requested_kw=requested_kw,
            executed_kw=None,
            grid_kw=None,
            energy_before_kwh=energy_kwh,
            energy_after_kwh=None,
            cost=None,
            reward_eur=-scenario.costs.failure_eur,
            event=error.event,
        )
    return StepRecord(
        episode=name,
        scenario_sha256=scenario.sha256,
        tick=done.tick,
        step_hours=scenario.spec.step_hours,
        observation=observation,
        requested_kw=requested_kw,
        executed_kw=done.step.executed_kw,
        grid_kw=done.step.grid_kw,
        energy_before_kwh=done.step.energy_before_kwh,
        energy_after_kwh=done.step.energy_after_kwh,
        cost=done.cost,
        reward_eur=-done.cost.total_eur,
        event=done.event,
    )


def _tick_seed(policy_seed: int, tick: int) -> int:
    """Return a seed that needs no state of a generator, so that a restart gives the same one."""
    digest = sha256(f"{policy_seed}:{tick}".encode()).digest()
    return int.from_bytes(digest[:4])  # NumPy and PyTorch accept 32 bits.
