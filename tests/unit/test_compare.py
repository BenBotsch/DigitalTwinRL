"""Tests for the equal terminal energy and the comparison that depends on it."""

import re
import unittest
from collections.abc import Callable
from dataclasses import replace
from math import inf, nan
from pathlib import Path
from random import Random

from contracts.controllers import MemoryLog, contract_problems

from digitaltwinrl.application import InvalidComparisonError, compare_costs, run_case
from digitaltwinrl.bootstrap import load_scenario
from digitaltwinrl.domain.constraints import ConstraintSet, ConstraintSpec
from digitaltwinrl.domain.controller import (
    Controller,
    IdleController,
    PriceRule,
    ReturnController,
    Setting,
    fit_thresholds,
)
from digitaltwinrl.domain.episode import Episode, Observation, Scenario, StepRecord, TerminalRule
from digitaltwinrl.domain.plant import BatterySpec, Plant

ROOT = Path(__file__).resolve().parents[2]
DAYS = ROOT / "data/fixtures/reference-days"
PROTOCOL = ROOT / "protocols/twin.battery/v1/protocol.yaml"
RULE = TerminalRule(target_kwh=5.0, tolerance_kwh=1e-6)
TEST = load_scenario(DAYS / "test.json")
THRESHOLDS = fit_thresholds([load_scenario(DAYS / "train.json")], low_share=0.25, high_share=0.75)

type Create = Callable[[Setting], Controller]


class Requests:
    """Strategy with one fixed request per tick. The last one is repeated."""

    def __init__(self, *requests: float, name: str = "requests@1") -> None:
        self.requests = requests
        self.id = name

    def act(self, observation: Observation, *, seed: int) -> float:
        return self.requests[min(observation.tick, len(self.requests) - 1)]


class SoftTerm:
    """Strategy that plans the last steps with a soft penalty for the distance to 5 kWh.

    Every step it takes the power with the lowest step cost plus penalty. The penalty is weaker
    than the price, so that the plan accepts a distance.
    """

    id = "soft@1"
    terminal_kwh = 5.0

    def __init__(self, setting: Setting, penalty_eur_kwh: float = 0.05) -> None:
        self.penalty = penalty_eur_kwh

    def act(self, observation: Observation, *, seed: int) -> float:
        price = observation.measurements["buy_eur_kwh"].value or 0.0

        def objective(power: float) -> float:
            stored = 0.95 * power if power > 0 else power / 0.95
            distance = abs(observation.energy_kwh + stored - self.terminal_kwh)
            return price * power + self.penalty * distance

        return min((-1.0, -0.5, 0.0, 0.5, 1.0), key=objective)


def price_rule(setting: Setting) -> Controller:
    return PriceRule(setting, THRESHOLDS)


def returning(create: Create) -> Create:
    return lambda setting: ReturnController(create(setting), setting, 5.0)


def run(create: Create, scenario: Scenario = TEST) -> tuple[StepRecord, ...]:
    return run_case(scenario, create, MemoryLog())


def always(*requests: float) -> Create:
    return lambda setting: Requests(*requests)


def changed(*, ramp: float | None = None, **spec) -> Scenario:
    """Return the test day with other limits or other data."""
    limits = ConstraintSet(
        TEST.limits.plant, ConstraintSpec(spec.pop("max_import", 20.0), 20.0, ramp)
    )
    ticks = spec.pop("ticks", TEST.spec.ticks)
    return replace(TEST, limits=limits, spec=replace(TEST.spec, ticks=ticks, **spec))


IDLE = run(IdleController)


class CompareTest(unittest.TestCase):
    def blocked(self, text: str, baseline, candidate, rule: TerminalRule = RULE) -> None:
        with self.assertRaisesRegex(InvalidComparisonError, text):
            compare_costs(rule, baseline, candidate)

    def test_unequal_terminal_blocked(self) -> None:
        emptied = run(price_rule)
        self.assertNotAlmostEqual(emptied[-1].energy_after_kwh, 5.0, places=3)
        self.blocked("candidate.*ends with", [IDLE], [emptied])
        self.blocked("baseline.*ends with", [emptied], [IDLE])
        # Equal to each other is not enough, because the target was agreed in advance.
        self.blocked("baseline.*ends with", [emptied], [emptied])

    def test_one_missed_target_blocks_all_pairs(self) -> None:
        second = replace(TEST, scenario_seed=18)
        bad = replace(IDLE[-1], energy_after_kwh=4.0)
        other = run(IdleController, second)
        self.assertEqual(len(compare_costs(RULE, [IDLE, other], [IDLE, other])), 2)
        self.blocked("ends with 4.0", [IDLE, other], [(*IDLE[:-1], bad), other])
        bad = replace(other[-1], energy_after_kwh=4.0)
        self.blocked("ends with 4.0", [IDLE, other], [IDLE, (*other[:-1], bad)])

    def test_soft_term_is_not_terminal_condition(self) -> None:
        planned = run(SoftTerm)
        self.assertEqual(SoftTerm.terminal_kwh, RULE.target_kwh)
        self.assertLess(planned[-1].energy_after_kwh, 4.9)
        self.blocked("ends with", [IDLE], [planned])
        pair = compare_costs(RULE, [IDLE], [run(returning(SoftTerm))])
        self.assertEqual(len(pair), 1)

    def test_costs_of_a_valid_pair(self) -> None:
        candidate = run(returning(price_rule))
        (pair,) = compare_costs(RULE, [IDLE], [candidate])
        self.assertEqual(pair.scenario_sha256, TEST.sha256)
        self.assertAlmostEqual(pair.baseline_eur, sum(row.cost.total_eur for row in IDLE))
        self.assertAlmostEqual(pair.candidate_eur, sum(row.cost.total_eur for row in candidate))
        self.assertAlmostEqual(pair.difference_eur, pair.candidate_eur - pair.baseline_eur)

    def test_tolerance_is_the_limit_on_both_sides(self) -> None:
        for sign in (1, -1):
            for factor, valid in ((0.9, True), (1.1, False)):
                end = 5.0 + sign * factor * RULE.tolerance_kwh
                near = (*IDLE[:-1], replace(IDLE[-1], energy_after_kwh=end))
                with self.subTest(end=end):
                    if valid:
                        self.assertEqual(len(compare_costs(RULE, [IDLE], [near])), 1)
                    else:
                        self.blocked("ends with", [IDLE], [near])

    def test_other_initial_energy_is_blocked(self) -> None:
        start = run(returning(always(0.0)), changed(initial_kwh=6.0))
        self.assertAlmostEqual(start[-1].energy_after_kwh, 5.0)
        self.blocked("starts with", [start], [start])

    def test_failed_episode_is_blocked_and_not_dropped(self) -> None:
        outage = replace(TEST.spec.ticks[1], load_kw=9.0, grid_available=False)
        failed = run(IdleController, changed(ticks=(TEST.spec.ticks[0], outage)))
        self.assertIsNotNone(failed[-1].event)
        self.blocked("failed at tick 1", [IDLE, failed], [IDLE, failed])

    def test_episode_without_a_real_end_is_blocked(self) -> None:
        cut = run(IdleController, changed(following=TEST.spec.ticks[0]))
        self.blocked("finite horizon", [cut], [cut])

    def test_interrupted_episode_is_blocked(self) -> None:
        with self.assertRaisesRegex(ValueError, "has not ended"):
            compare_costs(RULE, [IDLE], [IDLE[:-2]])

    def test_pairs_need_the_same_scenarios(self) -> None:
        other = tuple(replace(row, scenario_sha256="b" * 64) for row in IDLE)
        self.blocked("different scenarios", [IDLE], [other])
        self.blocked("1 and 2 episodes", [IDLE], [IDLE, IDLE])
        self.blocked("no episode", [], [])
        self.blocked("twice", [IDLE, IDLE], [IDLE, IDLE])

    def test_one_side_is_one_strategy(self) -> None:
        # The name of the episode contains the strategy. Mixed strategies hide the weak one.
        second = replace(TEST, scenario_seed=18)
        baseline = [IDLE, run(IdleController, second)]
        mixed = [run(returning(price_rule)), run(returning(always(0.0)), second)]
        self.blocked("candidate.*several strategies", baseline, mixed)

    def test_invalid_rule_is_rejected(self) -> None:
        for target, tolerance in ((nan, 1e-6), (-1.0, 1e-6), (5.0, -1e-6), (5.0, inf), (5, nan)):
            with self.subTest(target=target, tolerance=tolerance), self.assertRaises(ValueError):
                TerminalRule(target, tolerance)


class ReturnControllerTest(unittest.TestCase):
    def test_every_request_ends_at_the_target(self) -> None:
        for ramp in (None, 4.0, 0.7):
            for request in (always(4.0), always(-4.0), always(4.0, -4.0), always(0.0), price_rule):
                with self.subTest(ramp=ramp):
                    records = run(returning(request), changed(ramp=ramp))
                    self.assertAlmostEqual(records[-1].energy_after_kwh, 5.0, delta=1e-9)

    def test_return_starts_as_late_as_possible(self) -> None:
        records = run(returning(always(4.0)), changed())
        # From 9 kWh the battery needs 0.95 h at 4 kW, so only the last step is needed.
        self.assertEqual([row.event is None for row in records[-1:]], [True])
        self.assertAlmostEqual(records[-1].energy_before_kwh, 9.0)
        self.assertAlmostEqual(records[-1].requested_kw, -3.8)

    def test_request_that_leaves_enough_time_is_unchanged(self) -> None:
        records = run(returning(always(0.1)), changed())
        self.assertEqual({row.requested_kw for row in records[:-1]}, {0.1})

    def test_change_is_the_smallest_that_still_reaches_the_target(self) -> None:
        # The plant itself shows how far the battery gets with full power after the decision.
        random = Random(5)
        plant = Plant(BatterySpec(0.0, 1000.0, 4.0, 0.9, 0.8))
        changes = 0
        for number in range(400):
            hours, steps = random.choice((0.25, 1.0, 7 / 60)), random.randint(1, 30)
            ramp = random.choice(
                (None, random.uniform(0.5, 12.0), random.uniform(4.0, 9.0) / hours)
            )
            limits = ConstraintSet(plant, ConstraintSpec(99.0, 99.0, ramp))
            setting = Setting(limits, TEST.costs, hours)
            start = 500.0 + random.uniform(-4.0, 4.0) * hours * steps
            request = random.uniform(-4.0, 4.0)
            spec = replace(
                TEST.spec, step_hours=hours, initial_kwh=start, ticks=TEST.spec.ticks[:1] * steps
            )

            def end(first: float, later: float, spec=spec, limits=limits) -> float:
                episode = Episode(limits, TEST.costs, spec)
                episode.advance(first)
                while not episode.ended:
                    episode.advance(later)
                return episode.energy_kwh

            controller = ReturnController(Requests(request), setting, 500.0)
            answer = controller.act(Episode(limits, TEST.costs, spec).observe(), seed=1)
            with self.subTest(number, hours=hours, steps=steps, ramp=ramp, request=request):
                if end(request, 4.0) < 500.0 - 1e-9:
                    expected = min(end(4.0, 4.0), 500.0)
                    self.assertAlmostEqual(end(answer, 4.0), expected, places=7)
                elif end(request, -4.0) > 500.0 + 1e-9:
                    expected = max(end(-4.0, -4.0), 500.0)
                    self.assertAlmostEqual(end(answer, -4.0), expected, places=7)
                else:
                    self.assertAlmostEqual(answer, request, places=7)
                    continue
                changes += 1
        self.assertGreater(changes, 50)

    def test_request_above_the_battery_power_stays_visible(self) -> None:
        # The episode limits it and records the intervention, as without the shell.
        first = run(returning(always(100.0, 0.0)), changed())[0]
        self.assertEqual((first.requested_kw, first.executed_kw), (100.0, 4.0))
        late = run(returning(always(*[0.0] * 22, 100.0, 0.0)), changed())
        self.assertEqual((late[22].requested_kw, late[22].executed_kw), (100.0, 4.0))
        self.assertAlmostEqual(late[-1].energy_after_kwh, 5.0)

    def test_ramp_is_planned_ahead(self) -> None:
        records = run(returning(always(4.0)), changed(ramp=0.7))
        self.assertEqual([row for row in records[-3:] if row.event is not None], [])
        self.assertLess(records[-3].requested_kw, 0.0)

    def test_return_does_not_exceed_the_reach_after_a_miss(self) -> None:
        # An outage of the battery until the last step leaves too little time.
        ticks = (
            TEST.spec.ticks[0],
            *(replace(tick, battery_available=False) for tick in TEST.spec.ticks[1:4]),
        )
        scenario = changed(ticks=(*ticks, TEST.spec.ticks[4]), initial_kwh=1.0)
        records = run(returning(always(0.0)), scenario)
        self.assertEqual(records[-1].requested_kw, 4.0)
        self.assertAlmostEqual(records[-1].energy_after_kwh, 4.8)
        with self.assertRaisesRegex(InvalidComparisonError, "starts with"):
            compare_costs(RULE, [records], [records])

    def test_grid_limit_has_priority_over_the_target(self) -> None:
        ticks = tuple(replace(tick, load_kw=5.0, pv_kw=0.0) for tick in TEST.spec.ticks[:4])
        records = run(returning(always(-4.0, 0.0)), changed(ticks=ticks, max_import=5.0))
        self.assertLess(records[-1].energy_after_kwh, 4.9)
        self.assertLessEqual(max(row.grid_kw for row in records), 5.0 + 1e-9)
        with self.assertRaisesRegex(InvalidComparisonError, "ends with"):
            compare_costs(RULE, [records], [records])

    def test_id_names_strategy_target_and_version(self) -> None:
        setting = Setting.of(TEST)
        self.assertEqual(
            ReturnController(IdleController(setting), setting, 5.0).id, "idle@1_return@1_5.0"
        )

    def test_unknown_end_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "finite horizon"):
            run(returning(IdleController), changed(following=TEST.spec.ticks[0]))

    def test_unreachable_target_is_rejected(self) -> None:
        setting = Setting.of(TEST)
        for target in (0.5, 9.5, nan):
            with self.subTest(target), self.assertRaisesRegex(ValueError, "target"):
                ReturnController(IdleController(setting), setting, target)

    def test_infinite_request_is_not_hidden(self) -> None:
        for request in (nan, inf):
            with self.subTest(request), self.assertRaisesRegex(ValueError, "finite"):
                run(returning(always(request)))
            with self.subTest(request, tick="last"), self.assertRaisesRegex(ValueError, "finite"):
                run(returning(always(*[4.0] * 23, request)))

    def test_contract(self) -> None:
        for name, create in (("idle@1", IdleController), ("rule@1", price_rule)):
            with self.subTest(name):
                self.assertEqual(contract_problems(name, returning(create)), [])


class ProtocolFileTest(unittest.TestCase):
    def test_file_contains_the_rule(self) -> None:
        text = PROTOCOL.read_text(encoding="utf-8")
        terminal = text.split("\nterminal:\n")[1]
        values = dict(re.findall(r"^  ([a-z_]+): (\S+)$", terminal, flags=re.MULTILINE))
        self.assertEqual(values.pop("treatment"), "fixed_energy")
        self.assertEqual(TerminalRule(**{key: float(v) for key, v in values.items()}), RULE)
        # The digest of ResearchKit covers the task but not the block `terminal`.
        self.assertRegex(text, r'task: ".*starts and ends with 5 kWh.*"')


if __name__ == "__main__":
    unittest.main()
