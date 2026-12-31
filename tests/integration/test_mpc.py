"""Tests for the strategy that solves a planning problem at every step."""

import unittest
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from itertools import product
from random import Random

from contracts.controllers import MemoryLog, contract_problems

from digitaltwinrl.adapters.highs import MpcController
from digitaltwinrl.adapters.synthetic import SyntheticForecast
from digitaltwinrl.application import compare_costs, run_case, with_forecasts
from digitaltwinrl.bootstrap import load_controllers
from digitaltwinrl.domain.constraints import (
    Conditions,
    ConstraintSet,
    ConstraintSpec,
    InfeasibleStepError,
)
from digitaltwinrl.domain.controller import IdleController, ReturnController, Setting
from digitaltwinrl.domain.episode import (
    MEASUREMENTS,
    EpisodeSpec,
    Measurement,
    Observation,
    Scenario,
    TerminalRule,
    TickData,
)
from digitaltwinrl.domain.plant import BatterySpec, Plant
from digitaltwinrl.domain.tariff import (
    UNITS,
    CostSpec,
    ForecastSeries,
    ForecastVintage,
    PeakCharge,
    Price,
    step_cost,
)

START = datetime(2026, 6, 2, tzinfo=UTC)
HOURS = 0.5
WEIGHT = 0.3
# Load, photovoltaic power, import price and payment for the feed-in of one step.
Row = tuple[float, float, float, float]


def setting(  # noqa: PLR0913
    *, import_kw: float = 20.0, export_kw: float = 20.0, ramp: float | None = None,
    peak: PeakCharge | None = None, wear: float = 0.02, eta: float = 0.9,
) -> Setting:  # fmt: skip
    plant = Plant(BatterySpec(1.0, 9.0, 4.0, eta, eta))
    limits = ConstraintSet(plant, ConstraintSpec(import_kw, export_kw, ramp))
    return Setting(limits, CostSpec(wear, 0.2, 10.0, peak), HOURS)


def vintage(rows: Sequence[Row | None]) -> ForecastVintage:
    return ForecastVintage(
        issued_at=START,
        available_at=START,
        step_hours=HOURS,
        targets=tuple(
            ForecastSeries(name, unit, tuple(row and row[number] for row in rows))
            for number, (name, unit) in enumerate(UNITS.items())
        ),
        model_hash="0" * 64,
    )


def seen(rows: Sequence[Row | None], *, energy: float = 5.0, **changes) -> Observation:
    """Return an observation whose measured values agree with the first predicted step."""
    first = rows[0] or (None,) * 4
    start = Observation(
        tick=0,
        time_utc=START,
        energy_kwh=energy,
        measurements={
            name: Measurement(value, value is not None)
            for name, value in zip(MEASUREMENTS, first, strict=True)
        },
        previous_kw=None,
        battery_available=True,
        grid_available=True,
        remaining_hours=None,
        forecast=vintage(rows),
        peak_kw=None,
    )
    return replace(start, **changes)


def mpc(given: Setting, *, target: float = 5.0, weight: float = WEIGHT) -> MpcController:
    return MpcController(given, target_kwh=target, terminal_eur_kwh=weight)


def simulated(
    given: Setting, observation: Observation, rows: Sequence[Row], powers: Sequence[float]
) -> float | None:
    """Return the objective as the simulator bills it, or None if a limit changes a power."""
    energy, previous, total = observation.energy_kwh, observation.previous_kw, 0.0
    peak = observation.peak_kw
    for tick, ((load, pv, buy, sell), power) in enumerate(zip(rows, powers, strict=True)):
        conditions = Conditions(
            tick=tick, energy_kwh=energy, net_load_kw=load - pv, step_hours=HOURS,
            previous_kw=previous,
        )  # fmt: skip
        try:
            allowed = given.limits.project(power, conditions).power_kw
        except InfeasibleStepError:
            return None
        if abs(allowed - power) > 1e-5:
            return None
        step = given.limits.plant.step(energy, allowed, net_load_kw=load - pv, step_hours=HOURS)
        total += step_cost(
            step, Price(buy, sell), given.costs, step_hours=HOURS, intervention_kw=0.0, peak_kw=peak
        ).total_eur
        energy, previous = step.energy_after_kwh, step.executed_kw
        peak = None if peak is None else max(peak, step.grid_kw)
    return total + WEIGHT * abs(energy - 5.0)


def scenario(rows: Sequence[Row], given: Setting, *, following: bool = False) -> Scenario:
    ticks = [
        TickData(load_kw=load, pv_kw=pv, buy_eur_kwh=buy, sell_eur_kwh=sell)
        for load, pv, buy, sell in rows
    ]
    return Scenario(
        id="constructed",
        sha256="0" * 64,
        limits=given.limits,
        costs=given.costs,
        spec=EpisodeSpec(
            start_utc=START, step_hours=HOURS, initial_kwh=5.0, ticks=tuple(ticks),
            following=ticks[-1] if following else None,
        ),
        scenario_seed=1,
        policy_seed=1,
    )  # fmt: skip


def random_rows(random: Random, steps: int, *, low: float = 0.1) -> list[Row]:
    return [
        (random.uniform(0, 5), random.choice([0.0, random.uniform(0, 6)]),
         random.uniform(low, 0.5), random.uniform(low, 0.2))
        for _ in range(steps)
    ]  # fmt: skip


class PlanTest(unittest.TestCase):
    def test_no_simultaneous_modes(self) -> None:
        # Under these prices a battery that charges and discharges at once would earn money by
        # burning energy. Its stored energy would then not follow from its power.
        cases = {
            "negative": [(1.0, 0.0, -0.5, -0.5)] * 6,
            "negative feed-in": [(0.0, 5.0, 0.3, -0.4)] * 6,
            "feed-in above import": [(1.0, 0.0, 0.1, 0.4), (1.0, 0.0, -0.4, 0.2)] * 3,
        }
        for name, rows in cases.items():
            for energy, target in product((5.0, 9.0), (5.0, 1.0)):
                with self.subTest(name, energy=energy, target=target):
                    given = setting(wear=0.0)
                    plan = mpc(given, target=target).plan(seen(rows, energy=energy))
                    assert plan is not None
                    self.assertEqual(len(plan.battery_kw), 6)
                    stored = energy
                    for (load, pv, _, _), power, expected, grid in zip(
                        rows, plan.battery_kw, plan.energy_kwh, plan.grid_kw, strict=True
                    ):
                        step = given.limits.plant.step(
                            stored, power, net_load_kw=load - pv, step_hours=HOURS
                        )
                        stored = step.energy_after_kwh
                        self.assertAlmostEqual(stored, expected, places=5)
                        self.assertAlmostEqual(step.grid_kw, grid, places=5)

    def test_no_other_schedule_is_cheaper(self) -> None:
        # The simulator bills the plan and every schedule of a grid, so an error in the
        # formulation cannot hide behind the solver.
        levels = [power / 2 for power in range(-8, 9)]
        random = Random(5)
        compared = 0
        for number in range(24):
            peak = PeakCharge(random.uniform(0.1, 2), 0.0) if number % 2 else None
            given = setting(
                import_kw=random.choice([20.0, 5.0]),
                export_kw=random.choice([20.0, 1.0]),
                ramp=random.choice([None, 3.0]),
                peak=peak,
            )
            rows = random_rows(random, 3, low=random.choice([-0.4, 0.05]))
            observation = seen(
                rows,
                energy=random.uniform(1.5, 8.5),
                previous_kw=random.choice([None, -3.0, 2.0]),
                peak_kw=random.uniform(0, 5) if peak else None,
            )
            with self.subTest(number):
                costs = [
                    cost
                    for powers in product(levels, repeat=3)
                    if (cost := simulated(given, observation, rows, powers)) is not None
                ]
                if not costs:
                    continue  # The load leaves no schedule of the grid within the limits.
                compared += 1
                plan = mpc(given).plan(observation)
                assert plan is not None
                own = simulated(given, observation, rows, plan.battery_kw)
                self.assertIsNotNone(own, "the plan breaks a limit")
                assert own is not None
                self.assertAlmostEqual(own, plan.cost_eur, places=4)
                self.assertLessEqual(own, min(costs) + 1e-4)
        self.assertGreaterEqual(compared, 20)

    def test_peak_increase_only(self) -> None:
        rows = [(1.0, 0.0, 0.3, 0.05), (6.0, 0.0, 0.3, 0.05), (1.0, 0.0, 0.3, 0.05)]
        plain = mpc(setting()).plan(seen(rows))
        assert plain is not None
        charge = setting(peak=PeakCharge(10.0, 0.0))
        highest = {}
        for before in (0.0, 4.0, 9.0):
            plan = mpc(charge).plan(seen(rows, peak_kw=before))
            assert plan is not None
            highest[before] = max(plan.grid_kw)
            energy_and_rest = simulated(setting(), seen(rows), rows, plan.battery_kw)
            assert energy_and_rest is not None
            increase = max(0.0, highest[before] - before)
            self.assertAlmostEqual(plan.cost_eur, energy_and_rest + 10.0 * increase, places=4)
        self.assertLess(highest[0.0], 3.0)
        self.assertAlmostEqual(highest[4.0], 4.0, places=5)
        # Below the previous peak the charge changes nothing.
        self.assertAlmostEqual(highest[9.0], max(plain.grid_kw), places=5)
        self.assertAlmostEqual(max(plain.grid_kw), 6.0, places=5)

    def test_peak_term_needs_a_peak_charge(self) -> None:
        # A peak in the observation alone has no price, so nothing may be planned for it.
        rows = [(6.0, 0.0, 0.3, 0.05), (1.0, 0.0, 0.3, 0.05)]
        plans = [mpc(setting()).plan(seen(rows, peak_kw=peak)) for peak in (None, 0.0)]
        self.assertEqual(plans[0], plans[1])
        with self.assertRaisesRegex(ValueError, "peak"):
            mpc(setting(peak=PeakCharge(1.0, 0.0))).plan(seen(rows))

    def test_terminal_term_is_symmetric(self) -> None:
        rows = [(0.0, 0.0, 0.2, 0.0)] * 6
        for energy in (3.0, 7.0):
            with self.subTest(energy):
                plan = mpc(setting(), weight=5.0).plan(seen(rows, energy=energy))
                assert plan is not None
                self.assertAlmostEqual(plan.energy_kwh[-1], 5.0, places=5)
        plan = mpc(setting(), weight=0.0).plan(seen([(4.0, 0.0, 0.3, 0.05)] * 6))
        assert plan is not None
        self.assertAlmostEqual(plan.energy_kwh[-1], 1.0, places=5)

    def test_grid_limit_that_cannot_be_met(self) -> None:
        # The third step is hopeless. The plan has to stay close to the limit and still exist.
        rows = [(1.0, 0.0, 0.3, 0.05), (1.0, 0.0, 0.3, 0.05), (12.0, 0.0, 0.3, 0.05)]
        plan = mpc(setting(import_kw=5.0)).plan(seen(rows))
        assert plan is not None
        self.assertAlmostEqual(plan.battery_kw[2], -4.0, places=5)
        self.assertAlmostEqual(plan.grid_kw[2], 8.0, places=5)

    def test_plan_ends_with_the_forecast_or_the_episode(self) -> None:
        rows = [(1.0, 0.0, 0.3, 0.05)] * 6
        controller = mpc(setting())
        for observation, steps in (
            (seen(rows), 6),
            (seen(rows, remaining_hours=2 * HOURS), 2),
            (seen(rows, remaining_hours=20 * HOURS), 6),
            (seen([*rows[:3], None, *rows[:2]]), 3),
        ):
            with self.subTest(steps):
                plan = controller.plan(observation)
                assert plan is not None
                self.assertEqual(len(plan.battery_kw), steps)

    def test_invalid_parameters_are_rejected(self) -> None:
        for target, weight in ((0.5, 0.3), (9.5, 0.3), (float("nan"), 0.3), (5.0, -0.1),
                               (5.0, float("nan")), (5.0, float("inf"))):  # fmt: skip
            with self.subTest(target=target, weight=weight), self.assertRaises(ValueError):
                mpc(setting(), target=target, weight=weight)

    def test_id_contains_the_parameters(self) -> None:
        self.assertEqual(mpc(setting()).id, "mpc@1_target_5.0_weight_0.3")


class DecisionTest(unittest.TestCase):
    def test_forecast_scope(self) -> None:
        random = Random(3)
        rows = random_rows(random, 12)
        given = setting()
        base = scenario(rows, given)
        port = SyntheticForecast(base, error=0.3, horizon_steps=5)
        known = with_forecasts(base, port)
        first = run_case(known, mpc, MemoryLog())
        # The true values change after tick 6, and the forecasts stay the same.
        ticks = known.spec.ticks
        later = [replace(tick, load_kw=0.0, buy_eur_kwh=5.0) for tick in ticks[6:]]
        other = replace(known, spec=replace(known.spec, ticks=(*ticks[:6], *later)))
        second = run_case(other, mpc, MemoryLog())
        self.assertEqual(
            [row.requested_kw for row in first[:6]], [row.requested_kw for row in second[:6]]
        )
        self.assertNotEqual(first[6].requested_kw, second[6].requested_kw)

    def test_released_forecast_changes_the_decision(self) -> None:
        cheap_now = [(1.0, 0.0, 0.1, 0.05), (4.0, 0.0, 0.6, 0.05), (4.0, 0.0, 0.6, 0.05)]
        cheap_later = [cheap_now[0], (4.0, 0.0, 0.01, 0.05), (4.0, 0.0, 0.01, 0.05)]
        controller = mpc(setting())
        self.assertGreater(controller.act(seen(cheap_now), seed=1), 1.0)
        self.assertLessEqual(controller.act(seen(cheap_later), seed=1), 0.0)

    def test_measured_value_replaces_the_forecast_of_the_current_step(self) -> None:
        rows = [(2.0, 0.0, 0.3, 0.05)] * 3
        observation = seen(rows)
        measured = {**observation.measurements, "load_kw": Measurement(3.0, True)}
        plan = mpc(setting()).plan(replace(observation, measurements=measured))
        assert plan is not None
        self.assertAlmostEqual(plan.grid_kw[0] - plan.battery_kw[0], 3.0, places=5)
        # An old value is no measurement of this step, so the forecast is used.
        old = {**observation.measurements, "load_kw": Measurement(3.0, False)}
        plan = mpc(setting()).plan(replace(observation, measurements=old))
        assert plan is not None
        self.assertAlmostEqual(plan.grid_kw[0] - plan.battery_kw[0], 2.0, places=5)

    def test_older_vintage_is_moved_to_the_decision(self) -> None:
        rows = [(float(number), 0.0, 0.3, 0.05) for number in range(4)]
        now = seen(rows, time_utc=START + timedelta(hours=HOURS))
        measured = {**now.measurements, "load_kw": Measurement(1.0, True)}
        plan = mpc(setting()).plan(replace(now, measurements=measured))
        assert plan is not None
        loads = [grid - power for grid, power in zip(plan.grid_kw, plan.battery_kw, strict=True)]
        for load, expected in zip(loads, (1.0, 2.0, 3.0), strict=True):
            self.assertAlmostEqual(load, expected, places=5)

    def test_without_a_forecast_the_battery_idles(self) -> None:
        rows = [(1.0, 0.0, -0.3, 0.05)] * 3
        controller = mpc(setting())
        for observation in (seen(rows, forecast=None), seen([None, *rows])):
            self.assertIsNone(controller.plan(observation))
            self.assertEqual(controller.act(observation, seed=1), 0.0)

    def test_only_first_action_executed(self) -> None:
        base = scenario(random_rows(Random(8), 10), setting())
        known = with_forecasts(base, SyntheticForecast(base, error=0.4, horizon_steps=6))
        records = run_case(known, mpc, MemoryLog())
        self.assertEqual(len(records), 10)
        plans = [mpc(Setting.of(known)).plan(record.observation) for record in records]
        abandoned = 0
        for number, (record, plan) in enumerate(zip(records, plans, strict=True)):
            assert plan is not None and record.executed_kw is not None
            self.assertAlmostEqual(record.executed_kw, plan.battery_kw[0], places=5)
            self.assertIsNone(record.event)
            before = plans[number - 1] if number else None
            if before and len(before.battery_kw) > 1:
                abandoned += abs(before.battery_kw[1] - record.executed_kw) > 1e-3
        # The new measurements change the second step of an old plan.
        self.assertGreater(abandoned, 0)

    def test_request_respects_an_outage(self) -> None:
        rows = [(2.0, 0.0, 0.3, 0.05), (2.0, 0.0, 0.6, 0.05)]
        controller = mpc(setting())
        self.assertEqual(controller.act(seen(rows, battery_available=False), seed=1), 0.0)
        self.assertAlmostEqual(controller.act(seen(rows, grid_available=False), seed=1), -2.0)
        # The load exceeds the battery power, so the step is lost. The request is still finite.
        lost = seen([(9.0, 0.0, 0.3, 0.05), rows[1]], grid_available=False)
        self.assertAlmostEqual(controller.act(lost, seed=1), -4.0, places=5)

    def test_plan_starts_with_a_permitted_step(self) -> None:
        # More charging now would allow more charging later under the ramp limit. It would break
        # the import limit of this step for sure to avoid a predicted excess in two others.
        given = setting(import_kw=3.0, export_kw=0.5, ramp=3.0)
        rows = [(2.5, 0.0, 0.3, 0.05), (0.0, 4.5, 0.3, 0.05), (0.0, 4.5, 0.3, 0.05)]
        plan = mpc(given).plan(seen(rows, energy=1.0, previous_kw=0.0))
        assert plan is not None
        self.assertAlmostEqual(plan.battery_kw[0], 0.5, places=5)
        self.assertAlmostEqual(plan.grid_kw[0], 3.0, places=5)

    def test_rounding_of_the_solver_is_no_intervention(self) -> None:
        random = Random(4)
        for number in range(12):
            given = setting(import_kw=3.0, export_kw=0.5, ramp=random.choice([None, 3.0]))
            base = scenario(random_rows(random, 8), given)
            known = with_forecasts(base, SyntheticForecast(base, error=0.0, horizon_steps=6))
            for record in run_case(known, mpc, MemoryLog()):
                if record.executed_kw is not None:
                    with self.subTest(number, tick=record.tick):
                        self.assertIsNone(record.event)

    def test_plan_counts_only_the_current_outage(self) -> None:
        rows = [(2.0, 0.0, 0.3, 0.05), (2.0, 0.0, 0.6, 0.05), (2.0, 0.0, 0.6, 0.05)]
        grid = mpc(setting()).plan(seen(rows, energy=2.2, grid_available=False))
        assert grid is not None
        # The battery covers the load of this step and is almost empty, so the grid follows.
        self.assertAlmostEqual(grid.grid_kw[0], 0.0, places=5)
        self.assertGreater(grid.grid_kw[1], 1.0)
        self.assertLess(grid.cost_eur, 10.0)
        # Without the outage the first price would make the battery discharge or charge.
        for price in (0.9, -0.5):
            with self.subTest(price):
                plan = mpc(setting()).plan(
                    seen([(2.0, 0.0, price, price), *rows[1:]], battery_available=False)
                )
                assert plan is not None
                self.assertEqual(plan.battery_kw[0], 0.0)
                self.assertAlmostEqual(plan.energy_kwh[0], 5.0, places=5)
                self.assertLess(plan.battery_kw[1], -1.0)

    def test_unsolved_problem_is_an_error(self) -> None:
        rows = [(1.0, 0.0, 0.3, 0.05)] * 3
        with self.assertRaisesRegex(ValueError, "outside"):
            mpc(setting()).plan(seen(rows, energy=12.0))

    def test_rounding_of_the_stored_energy_is_no_error(self) -> None:
        # For a large battery the tolerance of the energy is wider than that of the solver.
        plant = Plant(BatterySpec(0.0, 1e5, 4.0, 1.0, 1.0))
        given = Setting(
            ConstraintSet(plant, ConstraintSpec(20.0, 20.0, None)), CostSpec(0, 0, 0), HOURS
        )
        rows = [(0.0, 0.0, -0.3, -0.3)] * 2
        for energy in (1e5 * (1 + 5e-11), -1e5 * 5e-11):
            # Without the battery the energy cannot move back within the limits.
            now = seen(rows, energy=energy, battery_available=False)
            self.assertIsNotNone(mpc(given).plan(now))

    def test_comparison_with_equal_terminal_energy(self) -> None:
        base = scenario(random_rows(Random(2), 16), setting())
        known = with_forecasts(base, SyntheticForecast(base, error=0.0, horizon_steps=16))
        runs = [
            run_case(known, lambda s, c=create: ReturnController(c(s), s, 5.0), MemoryLog())
            for create in (IdleController, mpc)
        ]
        (pair,) = compare_costs(TerminalRule(5.0, 1e-6), [runs[0]], [runs[1]])
        # With a perfect forecast over the whole episode the planner cannot lose.
        self.assertLess(pair.difference_eur, 0.0)


class RegistrationTest(unittest.TestCase):
    def test_controller_contract(self) -> None:
        create = load_controllers("mpc@1")["mpc@1"]
        self.assertIs(create, MpcController)
        problems = contract_problems(
            "mpc@1", lambda given: create(given, target_kwh=5.0, terminal_eur_kwh=WEIGHT)
        )
        self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main()
