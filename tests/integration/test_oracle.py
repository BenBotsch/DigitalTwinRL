"""Tests for the oracle, its regret and its separation from the other strategies."""

import unittest
from collections.abc import Callable, Sequence
from dataclasses import fields, is_dataclass, replace
from itertools import product
from pathlib import Path
from random import Random

from contracts.controllers import MemoryLog

from digitaltwinrl.adapters.highs import InfeasiblePlanError, MpcController, Oracle
from digitaltwinrl.adapters.synthetic import SyntheticForecast
from digitaltwinrl.application import (
    InvalidComparisonError,
    calculate_regrets,
    compare_costs,
    run_case,
    with_forecasts,
)
from digitaltwinrl.bootstrap import load_controllers, load_scenario
from digitaltwinrl.domain.constraints import ConstraintSet, ConstraintSpec, InfeasibleStepError
from digitaltwinrl.domain.controller import (
    Controller,
    IdleController,
    PriceRule,
    ReturnController,
    Setting,
    fit_thresholds,
)
from digitaltwinrl.domain.episode import (
    Episode,
    EpisodeSpec,
    Observation,
    Scenario,
    StepRecord,
    TerminalRule,
    TickData,
    summarise,
)
from digitaltwinrl.domain.tariff import PeakCharge

DAYS = Path(__file__).resolve().parents[2] / "data/fixtures/reference-days"
RULE = TerminalRule(target_kwh=5.0, tolerance_kwh=1e-6)
PLAIN = load_scenario(DAYS / "test.json")
THRESHOLDS = fit_thresholds([load_scenario(DAYS / "train.json")], low_share=0.25, high_share=0.75)

type Create = Callable[[Setting], Controller]


def forecasted(scenario: Scenario, *, error: float = 0.2, steps: int = 8) -> Scenario:
    port = SyntheticForecast(scenario, error=error, horizon_steps=steps)
    return with_forecasts(scenario, port)


DAY = forecasted(PLAIN)


def changed(scenario: Scenario = DAY, **limits: float | None) -> Scenario:
    """Return the scenario with other limits of the grid or the ramp."""
    spec = replace(scenario.limits.spec, **limits)
    return replace(scenario, limits=ConstraintSet(scenario.limits.plant, spec))


def with_ticks(ticks: Sequence[TickData], base: Scenario = PLAIN, **spec) -> Scenario:
    return replace(base, spec=replace(base.spec, ticks=tuple(ticks), **spec))


def with_exact(*names: str) -> Scenario:
    """Return the day with a forecast that is perfect for the named values only."""
    mixed = []
    exact = forecasted(PLAIN, error=0.0)
    for rough, sure in zip(DAY.spec.forecasts, exact.spec.forecasts, strict=True):
        assert rough is not None and sure is not None
        series = [
            true if true.name in names else noisy
            for noisy, true in zip(rough.targets, sure.targets, strict=True)
        ]
        mixed.append(replace(rough, targets=tuple(series)))
    return replace(DAY, spec=replace(DAY.spec, forecasts=tuple(mixed)))


def price_rule(setting: Setting) -> Controller:
    return PriceRule(setting, THRESHOLDS)


def mpc(setting: Setting) -> Controller:
    return MpcController(setting, target_kwh=5.0, terminal_eur_kwh=0.3)


def returning(create: Create) -> Create:
    return lambda setting: ReturnController(create(setting), setting, 5.0)


STRATEGIES = {name: returning(c) for name, c in
              {"idle": IdleController, "rule": price_rule, "mpc": mpc}.items()}  # fmt: skip


def run(create: Create, scenario: Scenario = DAY) -> tuple[StepRecord, ...]:
    return run_case(scenario, create, MemoryLog())


def run_oracle(scenario: Scenario = DAY, *, target: float = 5.0) -> tuple[StepRecord, ...]:
    return run(lambda setting: Oracle(setting, scenario, target_kwh=target), scenario)


def cost(records: Sequence[StepRecord]) -> float:
    value = summarise(records).cost_eur
    assert value is not None
    return value


def random_case(random: Random, steps: int, *, initial: float = 5.0) -> Scenario:
    """Return a short episode with random limits, outages and signs of the prices."""
    low = random.choice([-0.4, 0.05])
    ticks = [
        TickData(
            load_kw=random.uniform(0, 5),
            pv_kw=random.choice([0.0, random.uniform(0, 6)]),
            buy_eur_kwh=random.uniform(low, 0.5),
            sell_eur_kwh=random.uniform(low, 0.3),
            battery_available=random.random() > 0.15,
        )
        for _ in range(steps)
    ]
    if random.random() < 0.3:
        # The battery alone has to carry the load of this step.
        number = random.randrange(steps)
        ticks[number] = replace(
            ticks[number], load_kw=2.0, pv_kw=0.0, battery_available=True, grid_available=False
        )
    limits = ConstraintSet(
        PLAIN.limits.plant,
        ConstraintSpec(random.choice([20.0, 5.0]), random.choice([20.0, 1.0]),
                       random.choice([None, 3.0])),
    )  # fmt: skip
    peak = (
        PeakCharge(random.uniform(0.1, 2), random.uniform(0, 4))
        if random.random() < 0.5
        else (None)
    )
    return replace(
        PLAIN,
        limits=limits,
        costs=replace(PLAIN.costs, peak_charge=peak),
        spec=replace(PLAIN.spec, initial_kwh=initial, ticks=tuple(ticks)),
    )


class ScheduleTest(unittest.TestCase):
    def test_no_other_schedule_is_cheaper(self) -> None:
        # Every schedule of a grid runs through the simulator. The last step returns to the
        # target, so the grid contains only schedules with the same energy at the end.
        levels = [float(power) for power in range(-4, 5)]
        random = Random(11)
        compared = 0
        for number in range(30):
            scenario = random_case(random, 4)
            cheapest = None
            for powers in product(levels, repeat=3):
                episode = Episode(scenario.limits, scenario.costs, scenario.spec)
                total = 0.0
                try:
                    for power in powers:
                        total += episode.advance(power).cost.total_eur
                    missing = 5.0 - episode.energy_kwh
                    last = missing / 0.95 if missing > 0 else missing * 0.95
                    total += episode.advance(last).cost.total_eur
                except InfeasibleStepError:
                    continue
                if RULE.met_by(episode.energy_kwh) and (cheapest is None or total < cheapest):
                    cheapest = total
            if cheapest is None:
                continue  # No schedule of the grid is permitted.
            compared += 1
            with self.subTest(number):
                records = run_oracle(scenario)
                self.assertTrue(RULE.met_by(records[-1].energy_after_kwh))
                self.assertLessEqual(cost(records), cheapest + 1e-5)
        self.assertGreaterEqual(compared, 15)

    def test_execution_costs_what_the_plan_promises(self) -> None:
        random = Random(12)
        solved = 0
        for number in range(30):
            scenario = random_case(random, 12)
            try:
                oracle = Oracle(Setting.of(scenario), scenario, target_kwh=5.0)
            except InfeasiblePlanError:
                continue
            solved += 1
            records = run_oracle(scenario)
            with self.subTest(number):
                self.assertAlmostEqual(cost(records), oracle.plan.cost_eur, places=4)
                self.assertEqual([row.event for row in records if row.event], [])
                self.assertAlmostEqual(records[-1].energy_after_kwh, 5.0, delta=1e-9)
        self.assertGreaterEqual(solved, 10)

    def test_schedule_starts_with_the_energy_of_the_episode(self) -> None:
        scenario = with_ticks(PLAIN.spec.ticks, initial_kwh=2.0)
        oracle = Oracle(Setting.of(scenario), scenario, target_kwh=5.0)
        records = run_oracle(scenario)
        self.assertAlmostEqual(cost(records), oracle.plan.cost_eur, places=4)
        self.assertAlmostEqual(records[-1].energy_after_kwh, 5.0)

    def test_later_outage_is_planned(self) -> None:
        ticks = [TickData(load_kw=3.0, pv_kw=0.0, buy_eur_kwh=price, sell_eur_kwh=0.0)
                 for price in (0.5, 0.5, 0.5, 0.1)]  # fmt: skip
        blackout = [*ticks[:2], replace(ticks[2], grid_available=False), ticks[3]]
        scenario = with_ticks(blackout, initial_kwh=5.0)
        records = run_oracle(scenario)
        # The energy for the blackout is not sold before, although the price would favour it.
        self.assertAlmostEqual(records[2].grid_kw, 0.0, places=6)
        self.assertGreater(records[2].energy_before_kwh, 1.0 + 3.0 / 0.95 - 1e-6)
        self.assertAlmostEqual(records[-1].energy_after_kwh, 5.0)
        failing = [ticks[0], replace(ticks[1], battery_available=False), ticks[2], ticks[3]]
        records = run_oracle(with_ticks(failing))
        self.assertEqual(records[1].executed_kw, 0.0)
        self.assertIsNone(records[1].event)

    def test_scenario_without_a_schedule_is_an_error(self) -> None:
        lost = replace(PLAIN.spec.ticks[3], load_kw=9.0, pv_kw=0.0, grid_available=False)
        scenario = with_ticks([*PLAIN.spec.ticks[:3], lost, *PLAIN.spec.ticks[4:]])
        with self.assertRaises(InfeasiblePlanError):
            run_oracle(scenario)

    def test_open_end_and_invalid_target_are_rejected(self) -> None:
        cut = with_ticks(PLAIN.spec.ticks, following=PLAIN.spec.ticks[0])
        with self.assertRaisesRegex(ValueError, "finite horizon"):
            run_oracle(cut)
        for target in (0.5, 9.5, float("nan")):
            with self.subTest(target), self.assertRaisesRegex(ValueError, "target"):
                run_oracle(target=target)

    def test_restart_continues_the_schedule(self) -> None:
        whole = run_oracle()
        log = MemoryLog()
        log.records = list(whole[:7])
        again = run_case(DAY, lambda given: Oracle(given, DAY, target_kwh=5.0), log)
        self.assertEqual(again, whole)

    def test_id_is_the_separate_label(self) -> None:
        oracle = Oracle(Setting.of(DAY), DAY, target_kwh=5.0)
        self.assertEqual(oracle.id, "oracle@1_target_5.0")


class AccessTest(unittest.TestCase):
    def test_future_access_denied(self) -> None:
        # The catalogue of the strategies does not offer the oracle.
        self.assertNotIn("oracle@1", load_controllers())
        with self.assertRaisesRegex(ValueError, "unknown strategies"):
            load_controllers("oracle@1")
        # No object that a strategy receives leads to the data of the scenario.
        received: list[object] = []

        class Spy(IdleController):
            def __init__(self, setting: Setting) -> None:
                received.append(setting)

            def act(self, observation: Observation, *, seed: int) -> float:
                received.append(observation)
                return 0.0

        run(Spy)
        self.assertEqual(len(received), len(DAY.spec.ticks) + 1)
        for number, given in enumerate(received):
            with self.subTest(number):
                self.assertEqual(reachable(given) & {Scenario, EpisodeSpec, TickData}, set())
        self.assertIn(TickData, reachable(DAY), "the search has to find nested objects")

    def test_only_the_oracle_reacts_to_an_unannounced_future(self) -> None:
        ticks = DAY.spec.ticks
        later = [replace(tick, buy_eur_kwh=tick.buy_eur_kwh + 2.0) for tick in ticks[12:16]]
        other = with_ticks([*ticks[:12], *later, *ticks[16:]], DAY)
        for name, create in STRATEGIES.items():
            with self.subTest(name):
                self.assertEqual(
                    [row.requested_kw for row in run(create)[:12]],
                    [row.requested_kw for row in run(create, other)[:12]],
                )
        self.assertNotEqual(
            [row.requested_kw for row in run_oracle()[:12]],
            [row.requested_kw for row in run_oracle(other)[:12]],
        )

    def test_perfect_forecast_is_no_ordinary_comparison(self) -> None:
        perfect = forecasted(PLAIN, error=0.0)
        runs = {name: run(create, perfect) for name, create in STRATEGIES.items()}
        with self.assertRaisesRegex(InvalidComparisonError, "knows the future"):
            compare_costs(RULE, [runs["idle"]], [runs["mpc"]])
        with self.assertRaisesRegex(InvalidComparisonError, "knows the future"):
            calculate_regrets(perfect, RULE, run_oracle(perfect), [runs["mpc"]])
        # Knowing the current step only is no knowledge of the future.
        current = forecasted(PLAIN, error=0.0, steps=1)
        runs = {name: run(create, current) for name, create in STRATEGIES.items()}
        self.assertEqual(len(compare_costs(RULE, [runs["idle"]], [runs["mpc"]])), 1)

    def test_exact_price_or_dark_hours_are_no_perfect_forecast(self) -> None:
        # Prices can be published a day ahead, and there is no generation at night.
        idle = run(STRATEGIES["idle"])
        self.assertEqual(len(compare_costs(RULE, [idle], [idle])), 1)
        idle = run(STRATEGIES["idle"], with_exact("buy_eur_kwh", "sell_eur_kwh"))
        self.assertEqual(len(compare_costs(RULE, [idle], [idle])), 1)
        dark = with_ticks([replace(tick, load_kw=0.0, pv_kw=0.0) for tick in PLAIN.spec.ticks])
        idle = run(STRATEGIES["idle"], forecasted(dark))
        self.assertEqual(len(compare_costs(RULE, [idle], [idle])), 1)

    def test_only_load_and_generation_together_are_the_future(self) -> None:
        idle = run(STRATEGIES["idle"], with_exact("load_kw"))
        self.assertEqual(len(compare_costs(RULE, [idle], [idle])), 1)
        idle = run(STRATEGIES["idle"], with_exact("load_kw", "pv_kw"))
        with self.assertRaisesRegex(InvalidComparisonError, "knows the future"):
            compare_costs(RULE, [idle], [idle])

    def test_missing_measurement_hides_nothing(self) -> None:
        ticks = list(PLAIN.spec.ticks)
        ticks[5] = replace(ticks[5], missing=frozenset({"load_kw"}))
        scenario = forecasted(with_ticks(ticks), error=0.0)
        # The oracle knows the value that the sensor does not deliver.
        self.assertEqual(cost(run_oracle(scenario)), cost(run_oracle()))
        idle = run(STRATEGIES["idle"], scenario)
        with self.assertRaisesRegex(InvalidComparisonError, "knows the future"):
            compare_costs(RULE, [idle], [idle])

    def test_oracle_of_another_case_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "limits"):
            run(lambda given: Oracle(given, changed(max_import_kw=9.0), target_kwh=5.0))
        first, *rest = DAY.spec.ticks
        other = with_ticks([first, replace(rest[0], load_kw=3.0), *rest[1:]], DAY)
        with self.assertRaisesRegex(ValueError, "tick 1"):
            run(lambda given: Oracle(given, other, target_kwh=5.0))


class RegretTest(unittest.TestCase):
    def test_oracle_not_ranked(self) -> None:
        idle, oracle = run(STRATEGIES["idle"]), run_oracle()
        for sides in ((idle, oracle), (oracle, idle), (oracle, oracle)):
            with self.assertRaisesRegex(InvalidComparisonError, "oracle"):
                compare_costs(RULE, [sides[0]], [sides[1]])
        # A shell around the oracle keeps its label.
        shell = run(returning(lambda given: Oracle(given, DAY, target_kwh=5.0)))
        with self.assertRaisesRegex(InvalidComparisonError, "oracle"):
            compare_costs(RULE, [idle], [shell])
        with self.assertRaisesRegex(InvalidComparisonError, "oracle"):
            calculate_regrets(DAY, RULE, oracle, [shell])

    def test_regret_of_every_strategy(self) -> None:
        oracle = run_oracle()
        runs = [run(create) for create in STRATEGIES.values()]
        regrets = calculate_regrets(DAY, RULE, oracle, runs)
        self.assertEqual(
            [entry.strategy.split("@")[0] for entry in regrets], ["idle", "rule", "mpc"]
        )
        for entry, records in zip(regrets, runs, strict=True):
            self.assertEqual(entry.scenario_sha256, DAY.sha256)
            self.assertEqual(entry.oracle_eur, cost(oracle))
            self.assertEqual(entry.cost_eur, cost(records))
            self.assertEqual(entry.regret_eur, entry.cost_eur - entry.oracle_eur)
            self.assertGreater(entry.regret_eur, 0.0)

    def test_oracle_uses_identical_limits(self) -> None:
        tight = changed(max_import_kw=3.0)
        strategy = run(STRATEGIES["idle"], tight)
        self.assertEqual(len(calculate_regrets(tight, RULE, run_oracle(tight), [strategy])), 1)
        wide, narrow = run_oracle(DAY), run_oracle(tight)
        self.assertLess(cost(wide), cost(narrow) - 1e-3)
        # The digest of the scenario is the same, so only the replay notices the other limits.
        self.assertEqual(wide[0].scenario_sha256, narrow[0].scenario_sha256)
        with self.assertRaisesRegex(InvalidComparisonError, "oracle@1.*does not fit"):
            calculate_regrets(tight, RULE, wide, [strategy])
        with self.assertRaisesRegex(InvalidComparisonError, "mpc@1.*does not fit"):
            calculate_regrets(tight, RULE, narrow, [run(STRATEGIES["mpc"])])
        cheap = replace(tight, costs=replace(tight.costs, wear_eur_kwh=0.0))
        with self.assertRaisesRegex(InvalidComparisonError, "does not fit"):
            calculate_regrets(tight, RULE, run_oracle(cheap), [strategy])

    def test_regret_needs_the_same_terminal_energy(self) -> None:
        oracle = run_oracle()
        with self.assertRaisesRegex(InvalidComparisonError, "ends with"):
            calculate_regrets(DAY, RULE, oracle, [run(price_rule)])
        with self.assertRaisesRegex(InvalidComparisonError, "ends with"):
            calculate_regrets(DAY, RULE, run_oracle(target=4.0), [run(STRATEGIES["idle"])])

    def test_wrong_sides_are_rejected(self) -> None:
        idle, oracle = run(STRATEGIES["idle"]), run_oracle()
        for text, bound, runs in (
            ("no oracle", idle, [idle]),
            ("no strategy", oracle, []),
            ("twice", oracle, [idle, idle]),
        ):
            with self.subTest(text), self.assertRaisesRegex(InvalidComparisonError, text):
                calculate_regrets(DAY, RULE, bound, runs)

    def test_strategy_below_the_bound_is_an_error(self) -> None:
        # A bad schedule under the label of the oracle is no bound.
        class Lazy(IdleController):
            id = "oracle@1_lazy"

        with self.assertRaisesRegex(InvalidComparisonError, "cheaper than the oracle"):
            calculate_regrets(DAY, RULE, run(returning(Lazy)), [run(STRATEGIES["mpc"])])

    def test_oracle_is_a_bound_in_random_cases(self) -> None:
        random = Random(13)
        counted = 0
        thresholds = replace(THRESHOLDS, low_eur_kwh=0.1, high_eur_kwh=0.3)
        creates = (IdleController, lambda given: PriceRule(given, thresholds), mpc)
        for number in range(25):
            scenario = forecasted(random_case(random, 10), steps=6)
            runs = [run(returning(create), scenario) for create in creates]
            valid = [
                rows
                for rows in runs
                if rows[-1].energy_after_kwh is not None and RULE.met_by(rows[-1].energy_after_kwh)
            ]
            if not valid:
                continue
            with self.subTest(number):
                regrets = calculate_regrets(scenario, RULE, run_oracle(scenario), valid)
                counted += len(regrets)
                for entry in regrets:
                    self.assertGreaterEqual(entry.regret_eur, -1e-5)
        self.assertGreaterEqual(counted, 20)


def reachable(start: object) -> set[type]:
    """Return the types of all objects that are reachable through attributes and containers."""
    found: set[type] = set()
    known: set[int] = set()
    open_objects = [start]
    while open_objects:
        current = open_objects.pop()
        if id(current) in known:
            continue
        known.add(id(current))
        found.add(type(current))
        if is_dataclass(current) and not isinstance(current, type):
            open_objects += [getattr(current, field.name) for field in fields(current)]
        elif isinstance(current, dict):
            open_objects += [*current.keys(), *current.values()]
        elif isinstance(current, (tuple, list, set, frozenset)):
            open_objects += current
        elif hasattr(current, "__dict__") and type(current).__module__.startswith("digitaltwinrl"):
            open_objects += vars(current).values()
    return found


if __name__ == "__main__":
    unittest.main()
