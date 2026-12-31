"""Training, evaluation and scores that keep the partitions of a plan apart."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from time import perf_counter

from ..domain.controller import Controller, Setting
from ..domain.episode import Scenario, StepRecord
from ..domain.training import LeakageError, TrainingPlan, fit_scaling
from ..ports import CaseScore, EpisodeLog, TrainedPolicy, Trainer
from .compare import CostPair
from .run_case import run_case


@dataclass(frozen=True, slots=True, kw_only=True)
class Effort:
    """Effort of one training. The three quantities have no common unit and no total.

    Attributes:
        training_steps: Number of updates of the parameters.
        simulation_steps: Number of simulated steps from which the policy learned.
        offline_seconds: Elapsed time of scaling and training. It depends on the machine.
        seed: Seed of the training.
        training: Digests of the training scenarios.
    """

    training_steps: int
    simulation_steps: int
    offline_seconds: float
    seed: int
    training: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class TrainingRun:
    """Trained policy with its effort and the digest of its state after the training."""

    policy: TrainedPolicy
    effort: Effort
    state_sha256: str


def train(
    plan: TrainingPlan, scenarios: Sequence[Scenario], trainer: Trainer, *, seed: int
) -> TrainingRun:
    """Train a policy on scenarios of the training partition.

    Raises:
        LeakageError: If a scenario does not belong to the training partition.
        ValueError: If the plan does not contain the seed or a number of steps is invalid.
    """
    if seed not in plan.seeds:
        raise ValueError(f"the seed {seed} is none of {plan.seeds}")
    started = perf_counter()
    scaling = fit_scaling(plan, scenarios)
    policy = trainer.train(tuple(scenarios), scaling, seed=seed)
    seconds = perf_counter() - started
    for name in ("training_steps", "simulation_steps"):
        value = getattr(policy, name)
        if type(value) is not int or value < 0:
            raise ValueError(f"{name} must be a whole number that is not negative")
    effort = Effort(
        training_steps=policy.training_steps,
        simulation_steps=policy.simulation_steps,
        offline_seconds=seconds,
        seed=seed,
        training=scaling.training,
    )
    return TrainingRun(policy, effort, policy.state_sha256())


def evaluate(
    plan: TrainingPlan,
    run: TrainingRun,
    scenarios: Sequence[Scenario],
    log: EpisodeLog,
    *,
    partition: str = "test",
) -> tuple[tuple[StepRecord, ...], ...]:
    """Run a trained policy on scenarios of one partition and return their records.

    The seed of the training is also the one for random decisions. The records of an episode
    are stored after its end, when the state of the policy is checked.

    Args:
        plan: Plan of the training.
        run: Result of the training.
        scenarios: Scenarios of the partition.
        log: Place of the records.
        partition: `test`, or `validation` for the choice of settings.

    Raises:
        LeakageError: If a scenario does not belong to the partition, or if the policy changed
            after its training. Nothing of the current episode is stored then.
        ValueError: If the partition is the one of the training or if the ID of the strategy
            does not contain its state.
    """
    if partition not in {"validation", "test"}:
        raise ValueError(f"{partition} is no partition for an evaluation")
    plan.select(partition, scenarios)

    def create(setting: Setting) -> Controller:
        controller = run.policy.create(setting)
        if not controller.id.endswith(f"_{run.state_sha256[:12]}"):
            raise ValueError(f"the ID {controller.id} does not contain the state of the policy")
        return controller

    episodes = []
    for scenario in scenarios:
        _check_state(run)
        held = _HeldLog(log)
        records = run_case(replace(scenario, policy_seed=run.effort.seed), create, held)
        _check_state(run)
        held.store()
        episodes.append(records)
    return tuple(episodes)


def cost_scores(
    plan: TrainingPlan, pairs: Sequence[CostPair]
) -> tuple[tuple[CaseScore, ...], tuple[CaseScore, ...]]:
    """Return the total costs of baseline and candidate for the paired evaluation.

    There is one score per episode, and its group is the block. A single step never becomes a
    case. Several seeds need one call each.

    Raises:
        ValueError: If the pairs are not exactly the cases of the test partition. A failed
            episode has no cost, so it blocks the result instead of disappearing from it.
    """
    costs = {pair.scenario_sha256: pair for pair in pairs}
    if len(costs) != len(pairs):
        raise ValueError("a scenario appears twice")
    cases = plan.cases_of("test")
    if wrong := sorted(costs.keys() ^ {case.sha256 for case in cases}):
        raise ValueError(f"scenarios are missing or do not belong to the test: {wrong}")
    return (
        tuple(CaseScore(case.id, case.block, costs[case.sha256].baseline_eur) for case in cases),
        tuple(CaseScore(case.id, case.block, costs[case.sha256].candidate_eur) for case in cases),
    )


def _check_state(run: TrainingRun) -> None:
    if run.policy.state_sha256() != run.state_sha256:
        raise LeakageError("the policy changed after its training")


class _HeldLog:
    """Keep new records until the episode was checked.

    A stored episode is not decided again, so a restart would accept a policy that learned in it.
    """

    def __init__(self, log: EpisodeLog) -> None:
        self._log = log
        self._new: list[StepRecord] = []

    def read(self, episode: str) -> tuple[StepRecord, ...]:
        return self._log.read(episode)

    def append(self, record: StepRecord) -> None:
        self._new.append(record)

    def store(self) -> None:
        for record in self._new:
            self._log.append(record)
