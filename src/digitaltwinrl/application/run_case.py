"""Run, continue and replay one scenario."""

import re
from collections.abc import Callable, Sequence
from hashlib import sha256

from ..domain.constraints import InfeasibleStepError
from ..domain.controller import Controller, Setting
from ..domain.episode import Episode, Scenario, StepRecord
from ..ports import EpisodeLog

CONTROLLER_ID = re.compile(r"[a-z0-9][a-z0-9._@-]*")


class ReplayError(RuntimeError):
    """The records do not belong to the scenario, or the simulation gives another result."""


def run_case(
    scenario: Scenario, create: Callable[[Setting], Controller], log: EpisodeLog
) -> tuple[StepRecord, ...]:
    """Run an episode to its end and return all of its records.

    An episode that the log already contains is replayed and continues with the first tick
    without a record. The strategy decides once for each new tick.

    Args:
        scenario: Case that is simulated.
        create: Returns the strategy. It is called once per run, so that no state of
            another episode remains.
        log: Place of the records.

    Raises:
        ValueError: If the ID is invalid, the strategy returns no finite number or the log
            is damaged.
        ReplayError: If the stored records do not fit the scenario.
    """
    controller = create(Setting.of(scenario))
    if not CONTROLLER_ID.fullmatch(controller.id):
        raise ValueError(f"invalid ID of a strategy: {controller.id!r}")
    name = f"{scenario.id}/{controller.id}/s{scenario.scenario_seed}/p{scenario.policy_seed}"
    if scenario.spec.forecast_model:
        name += f"/f{scenario.spec.forecast_model[:12]}"
    records = list(log.read(name))
    episode = replay(scenario, records)
    while not episode.ended:
        seed = _tick_seed(scenario.policy_seed, episode.tick)
        requested_kw = controller.act(episode.observe(), seed=seed)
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
