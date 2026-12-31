"""Training and test periods must not share anything."""

import json
import unittest
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any
from unittest.mock import patch

from digitaltwinrl.application import CostPair, cost_scores, evaluate, train
from digitaltwinrl.bootstrap import parse_scenario
from digitaltwinrl.domain.controller import Controller, Setting
from digitaltwinrl.domain.episode import Observation, Scenario, StepRecord
from digitaltwinrl.domain.training import (
    LeakageError,
    Scaling,
    ScenarioCase,
    TrainingPlan,
    chronological_split,
    fit_scaling,
)

from .scenarios import CONTENT, content

START = datetime(2025, 3, 3, tzinfo=UTC)
QUARTER, HOUR, DAY = timedelta(minutes=15), timedelta(hours=1), timedelta(days=1)
STEPS = 4
SIZES = {"train": 3, "validation": 1, "test": 2}


def scenario(name: str, day: int, load_kw: float, price: float = 0.3) -> Scenario:
    """Return an episode of one hour that starts at midnight."""
    start = START + day * DAY
    tick = {**CONTENT["ticks"][0], "load_kw": load_kw, "pv_kw": 0.0, "buy_eur_kwh": price}
    ticks = [{**tick, "time": (start + n * QUARTER).isoformat()} for n in range(STEPS)]
    clock = start.isoformat().replace("+00:00", "Z")
    raw = content(scenario_id=name, clock_utc=clock, step_hours=0.25, ticks=ticks, following=None)
    return parse_scenario(json.dumps(raw).encode())


def case(given: Scenario, building: str) -> ScenarioCase:
    start = given.spec.start_utc
    return ScenarioCase(
        id=given.id,
        block=f"day-{(start - START).days}",
        building=building,
        weather=f"weather-{(start - START).days}",
        start_utc=start,
        end_utc=start + STEPS * QUARTER,
        sha256=given.sha256,
    )


SCENARIOS = tuple(scenario(f"day-{day}", day, 1.0 + day) for day in range(6))
CASES = tuple(case(given, building) for given, building in zip(SCENARIOS, "aaabcd", strict=True))
TRAIN, VALIDATION, TEST = SCENARIOS[:3], SCENARIOS[3:4], SCENARIOS[4:]


def plan(cases: Sequence[ScenarioCase] = CASES, **changes: Any) -> TrainingPlan:
    partitions, exclusions = changes.get("partitions"), changes.get("exclusions", {})
    if partitions is None:
        partitions, made = chronological_split(cases, SIZES, largest_window=HOUR)
        exclusions = exclusions or made
    fields = {
        "cases": tuple(cases),
        "partitions": partitions,
        "exclusions": exclusions,
        "largest_window": HOUR,
        "seeds": (17, 29, 43),
    }
    return TrainingPlan(**{**fields, **changes})


class Policy:
    """Learned strategy with weights, a normaliser and a replay buffer."""

    training_steps = 7
    simulation_steps = 12

    def __init__(self, learns_in: str | None = None) -> None:
        self.state: dict[str, list[float]] = {"weights": [0.5], "normaliser": [], "buffer": []}
        self.learns_in = learns_in
        self.name: str | None = None
        self.seeds: list[int] = []

    def state_sha256(self) -> str:
        return sha256(json.dumps(self.state).encode()).hexdigest()

    def create(self, setting: Setting) -> Controller:
        policy, name = self, self.name or f"learned@1_{self.state_sha256()[:12]}"

        class Learned:
            id = name

            def act(self, observation: Observation, *, seed: int) -> float:
                policy.seeds.append(seed)
                if policy.learns_in:
                    policy.state[policy.learns_in].append(observation.energy_kwh)
                return 0.0

        return Learned()


class Trainer:
    def __init__(self, policy: Policy | None = None) -> None:
        self.policy = policy or Policy()
        self.calls: list[tuple[tuple[Scenario, ...], Scaling, int]] = []

    def train(self, scenarios: Sequence[Scenario], scaling: Scaling, *, seed: int) -> Policy:
        self.calls.append((tuple(scenarios), scaling, seed))
        return self.policy


class MemoryLog:
    def __init__(self) -> None:
        self.records: list[StepRecord] = []

    def read(self, episode: str) -> tuple[StepRecord, ...]:
        return tuple(record for record in self.records if record.episode == episode)

    def append(self, record: StepRecord) -> None:
        self.records.append(record)


class SplitTest(unittest.TestCase):
    def test_blocks_follow_each_other(self) -> None:
        made = plan()
        self.assertEqual(
            made.partitions,
            {"train": ("day-0", "day-1", "day-2"), "validation": ("day-3",),
             "test": ("day-4", "day-5")},
        )  # fmt: skip
        self.assertEqual(plan(CASES[::-1]).partitions, made.partitions)

    def test_gap_between_blocks(self) -> None:
        # Between two days with one hour each lie 23 hours.
        for window, gaps in ((23 * HOUR, []), (23 * HOUR + QUARTER, ["day-3", "day-5"])):
            days = [scenario(f"day-{day}", day, 1.0) for day in range(6 + len(gaps))]
            cases = [case(given, f"b{given.id}") for given in days]
            partitions, exclusions = chronological_split(cases, SIZES, largest_window=window)
            with self.subTest(window=window):
                self.assertEqual(sorted(exclusions), gaps)
                plan(cases, partitions=partitions, exclusions=exclusions, largest_window=window)
        with self.assertRaisesRegex(ValueError, "gap"):
            plan(largest_window=23 * HOUR + QUARTER)

    def test_partitions_have_the_order_of_time(self) -> None:
        partitions = plan().partitions
        swapped = {**partitions, "train": partitions["test"], "test": partitions["train"]}
        with self.assertRaisesRegex(ValueError, "gap"):
            plan(partitions=swapped)

    def test_partitions_do_not_interleave(self) -> None:
        partitions = plan().partitions
        for changed in (
            {**partitions, "train": ("day-0", "day-1", "day-3"), "validation": ("day-2",)},
            {**partitions, "train": ("day-1", "day-2"), "validation": ("day-0", "day-3")},
        ):
            with self.subTest(changed), self.assertRaisesRegex(ValueError, "gap"):
                plan(partitions=changed)

    def test_wrong_number_of_blocks_is_rejected(self) -> None:
        for cases in (CASES[:5], (*CASES, case(scenario("day-6", 6, 1.0), "d"))):
            with self.subTest(len(cases)), self.assertRaises(ValueError):
                chronological_split(cases, SIZES, largest_window=HOUR)
        for sizes in ({"train": 3, "test": 3}, {**SIZES, "validation": 0}, {**SIZES, "more": 1}):
            with self.subTest(sizes), self.assertRaises(ValueError):
                chronological_split(CASES, sizes, largest_window=HOUR)

    def test_no_group_overlap(self) -> None:
        made = plan()
        for partition in ("validation", "test"):
            both = {**made.partitions, partition: (*made.partitions[partition], "day-0")}
            with self.subTest(partition), self.assertRaisesRegex(ValueError, "day-0"):
                plan(partitions=both)
        with self.assertRaisesRegex(ValueError, "day-0"):
            plan(exclusions={"day-0": "gap"})
        last = CASES[-1]
        for change, message in (
            ({"building": "a"}, "building"),
            ({"weather": "weather-0"}, "weather"),
            ({"sha256": CASES[0].sha256}, "twice"),
            ({"id": CASES[0].id}, "twice"),
            ({"start_utc": CASES[-2].start_utc + QUARTER}, "overlap"),
        ):
            changed = (*CASES[:-1], replace(last, **change))
            with self.subTest(change), self.assertRaisesRegex(ValueError, message):
                plan(changed, partitions=made.partitions, exclusions={})

    def test_block_has_one_weather_and_one_period(self) -> None:
        twin = replace(CASES[0], id="twin", sha256="0" * 64)
        self.assertEqual(len(plan((*CASES, twin)).cases), 7)
        for change in ({"weather": "other"}, {"end_utc": CASES[0].end_utc + QUARTER}):
            with self.subTest(change), self.assertRaisesRegex(ValueError, "day-0"):
                plan((*CASES, replace(twin, **change)))

    def test_every_block_is_assigned(self) -> None:
        partitions = plan().partitions
        for changed in (
            {**partitions, "train": ("day-0", "day-1")},
            {**partitions, "train": (*partitions["train"], "day-9")},
            {name: blocks for name, blocks in partitions.items() if name != "validation"},
            {**partitions, "validation": ()},
        ):
            with self.subTest(changed), self.assertRaises(ValueError):
                plan(partitions=changed)

    def test_invalid_plan_is_rejected(self) -> None:
        for changes in (
            {"seeds": ()},
            {"seeds": (17, 17)},
            {"seeds": (-1,)},
            {"largest_window": timedelta(0)},
        ):
            with self.subTest(changes), self.assertRaises(ValueError):
                plan(**changes)

    def test_invalid_period_is_rejected(self) -> None:
        start = CASES[0].start_utc
        for change in ({"start_utc": start.replace(tzinfo=None)}, {"end_utc": start}):
            with self.subTest(change), self.assertRaises(ValueError):
                replace(CASES[0], **change)

    def test_one_test_block_is_not_enough(self) -> None:
        with self.assertRaisesRegex(ValueError, "two test blocks"):
            chronological_split(CASES[:5], {**SIZES, "test": 1}, largest_window=HOUR)


class ScalingTest(unittest.TestCase):
    def test_scaling_train_only(self) -> None:
        scaling = fit_scaling(plan(), TRAIN)
        self.assertEqual(scaling.training, tuple(given.sha256 for given in TRAIN))
        self.assertAlmostEqual(scaling.apply("load_kw", 2.0), 0.0)
        self.assertAlmostEqual(scaling.apply("load_kw", 3.0), 1.5**0.5)
        for other in (*VALIDATION, *TEST):
            with self.subTest(other.id), self.assertRaises(LeakageError):
                fit_scaling(plan(), [*TRAIN, other])

    def test_changed_test_data_does_not_change_the_scaling(self) -> None:
        other = scenario("day-5", 5, 90.0)
        changed = plan((*CASES[:-1], case(other, "d")))
        self.assertEqual(fit_scaling(changed, TRAIN), fit_scaling(plan(), TRAIN))

    def test_constant_value_is_only_shifted(self) -> None:
        scaling = fit_scaling(plan(), TRAIN)
        self.assertAlmostEqual(scaling.apply("buy_eur_kwh", 0.3), 0.0)
        self.assertAlmostEqual(scaling.apply("buy_eur_kwh", 0.5), 0.2)

    def test_missing_values_are_left_out(self) -> None:
        first = TRAIN[0]
        ticks = (replace(first.spec.ticks[0], load_kw=99.0, missing=frozenset({"load_kw"})),
                 *first.spec.ticks[1:])  # fmt: skip
        hidden = replace(first, spec=replace(first.spec, ticks=ticks))
        self.assertAlmostEqual(fit_scaling(plan(), [hidden]).apply("load_kw", 1.0), 0.0)
        ticks = tuple(replace(tick, missing=frozenset({"load_kw"})) for tick in ticks)
        with self.assertRaisesRegex(ValueError, "load_kw"):
            fit_scaling(plan(), [replace(first, spec=replace(first.spec, ticks=ticks))])

    def test_invalid_selection_is_rejected(self) -> None:
        other = scenario("day-0", 0, 50.0)
        longer = replace(TRAIN[0], spec=replace(TRAIN[0].spec, start_utc=TEST[0].spec.start_utc))
        for wrong in ([], [TRAIN[0], TRAIN[0]], [other], [longer]):
            with self.subTest(len(wrong)), self.assertRaises(ValueError):
                fit_scaling(plan(), wrong)


class TrainTest(unittest.TestCase):
    def test_trainer_gets_training_data_only(self) -> None:
        trainer = Trainer()
        run = train(plan(), TRAIN, trainer, seed=29)
        self.assertEqual(trainer.calls, [(TRAIN, fit_scaling(plan(), TRAIN), 29)])
        self.assertEqual(run.effort.training, tuple(given.sha256 for given in TRAIN))
        for other in (*VALIDATION, *TEST):
            with self.subTest(other.id), self.assertRaises(LeakageError):
                train(plan(), [*TRAIN, other], trainer, seed=29)
        self.assertEqual(len(trainer.calls), 1)

    def test_seed_belongs_to_the_plan(self) -> None:
        with self.assertRaisesRegex(ValueError, "18"):
            train(plan(), TRAIN, Trainer(), seed=18)

    def test_effort_has_separate_values(self) -> None:
        with patch("digitaltwinrl.application.training.perf_counter", side_effect=[10.0, 12.5]):
            effort = train(plan(), TRAIN, Trainer(), seed=17).effort
        self.assertEqual(
            (effort.training_steps, effort.simulation_steps, effort.offline_seconds), (7, 12, 2.5)
        )
        self.assertEqual(effort.seed, 17)
        for name in ("training_steps", "simulation_steps"):
            for value in (-1, 1.5, True, None):
                policy = Policy()
                setattr(policy, name, value)
                with self.subTest(name, value=value), self.assertRaisesRegex(ValueError, name):
                    train(plan(), TRAIN, Trainer(policy), seed=17)


class EvaluateTest(unittest.TestCase):
    def test_no_update_on_test_days(self) -> None:
        for part in ("weights", "normaliser", "buffer"):
            policy, log = Policy(learns_in=part), MemoryLog()
            run = train(plan(), TRAIN, Trainer(policy), seed=17)
            with self.subTest(part):
                with self.assertRaisesRegex(LeakageError, "changed"):
                    evaluate(plan(), run, TEST, log)
                # A stored episode would be accepted by the next run without a decision.
                self.assertEqual(log.records, [])
                with self.assertRaisesRegex(LeakageError, "changed"):
                    evaluate(plan(), run, TEST, log)

    def test_update_before_the_test_is_noticed(self) -> None:
        run = train(plan(), TRAIN, Trainer(), seed=17)
        run.policy.state["buffer"].append(1.0)
        with self.assertRaisesRegex(LeakageError, "changed"):
            evaluate(plan(), run, TEST, MemoryLog())

    def test_frozen_policy_is_recorded(self) -> None:
        run, log = train(plan(), TRAIN, Trainer(), seed=17), MemoryLog()
        episodes = evaluate(plan(), run, TEST, log)
        self.assertEqual([len(records) for records in episodes], [STEPS, STEPS])
        self.assertEqual(log.records, [record for records in episodes for record in records])
        self.assertEqual(evaluate(plan(), run, TEST, log), episodes)
        self.assertEqual(len(log.records), 2 * STEPS)

    def test_interrupted_episode_continues(self) -> None:
        run, log = train(plan(), TRAIN, Trainer(), seed=17), MemoryLog()
        episodes = evaluate(plan(), run, TEST, log)
        del log.records[2:]
        self.assertEqual(evaluate(plan(), run, TEST, log), episodes)
        self.assertEqual(len(log.records), 2 * STEPS)

    def test_seed_of_the_policy_is_the_one_of_the_training(self) -> None:
        seeds = {}
        for seed in (17, 29):
            run = train(plan(), TRAIN, Trainer(), seed=seed)
            ((first, *_), _) = evaluate(plan(), run, TEST, MemoryLog())
            self.assertIn(f"/p{seed}", first.episode)
            seeds[seed] = tuple(run.policy.seeds)
        self.assertNotEqual(seeds[17], seeds[29])

    def test_name_must_contain_the_state(self) -> None:
        # Two trained states with the same name would share their records.
        policy = Policy()
        policy.name = "learned@1"
        run = train(plan(), TRAIN, Trainer(policy), seed=17)
        with self.assertRaisesRegex(ValueError, "learned@1"):
            evaluate(plan(), run, TEST, MemoryLog())

    def test_only_the_named_partition_is_evaluated(self) -> None:
        run = train(plan(), TRAIN, Trainer(), seed=17)
        self.assertEqual(
            len(evaluate(plan(), run, VALIDATION, MemoryLog(), partition="validation")), 1
        )
        for wrong in ([*TEST, TRAIN[0]], VALIDATION):
            log = MemoryLog()
            with self.subTest(len(wrong)), self.assertRaises(LeakageError):
                evaluate(plan(), run, wrong, log)
            self.assertEqual(log.records, [])
        with self.assertRaises(ValueError):
            evaluate(plan(), run, TRAIN, MemoryLog(), partition="train")


class ScoreTest(unittest.TestCase):
    PAIRS = tuple(CostPair(given.sha256, 2.0, 1.0 + n) for n, given in enumerate(TEST))

    def test_quarter_hours_are_no_cases(self) -> None:
        baseline, candidate = cost_scores(plan(), self.PAIRS)
        self.assertEqual([(score.case, score.group, score.value) for score in candidate],
                         [("day-4", "day-4", 1.0), ("day-5", "day-5", 2.0)])  # fmt: skip
        self.assertEqual([score.value for score in baseline], [2.0, 2.0])

    def test_buildings_of_one_block_share_a_group(self) -> None:
        second = scenario("day-5-b", 5, 1.0)
        cases = (*CASES, case(second, "e"))
        pairs = (*self.PAIRS, CostPair(second.sha256, 2.0, 1.0))
        for scores in cost_scores(plan(cases), pairs):
            self.assertEqual([score.group for score in scores], ["day-4", "day-5", "day-5"])
            self.assertEqual(len({score.case for score in scores}), 3)

    def test_other_cases_are_rejected(self) -> None:
        train_pair = CostPair(TRAIN[0].sha256, 1.0, 1.0)
        for wrong in ((), self.PAIRS[:1], (*self.PAIRS, self.PAIRS[0]), (*self.PAIRS, train_pair)):
            with self.subTest(len(wrong)), self.assertRaises(ValueError):
                cost_scores(plan(), wrong)


if __name__ == "__main__":
    unittest.main()
