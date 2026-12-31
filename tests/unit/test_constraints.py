"""Tests for the intersection of battery, grid, ramp and outage limits."""

import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# The reference function of the guide is not part of the package.
sys.path.insert(0, str(ROOT / "examples"))

from coupled_step import coupled  # noqa: E402

from digitaltwinrl.domain.constraints import (  # noqa: E402
    Conditions,
    ConstraintSet,
    ConstraintSpec,
    InfeasibleStepError,
    Limit,
    Projection,
)
from digitaltwinrl.domain.plant import BatterySpec, Plant  # noqa: E402

PLANT = Plant(BatterySpec(min_kwh=1, max_kwh=9, max_kw=4, eta_charge=0.95, eta_discharge=0.95))
NAN, INF = float("nan"), float("inf")


def limits(max_import: float = 8, max_export: float = 8, ramp: float | None = None):
    return ConstraintSet(PLANT, ConstraintSpec(max_import, max_export, ramp))


def conditions(energy: float = 5, net: float = 0, **changes) -> Conditions:
    values = {"tick": 7, "step_hours": 0.25, "previous_kw": None, **changes}
    return Conditions(energy_kwh=energy, net_load_kw=net, **values)


class ProjectTest(unittest.TestCase):
    def test_no_export_limits_discharge(self) -> None:
        result = limits(max_export=0).project(-5, conditions(net=3.2))
        self.assertEqual(result.power_kw, -3.2)
        self.assertEqual(result.event.cause, Limit.EXPORT)
        self.assertEqual(result.event.bound_kw, -3.2)
        self.assertAlmostEqual(result.event.intervention_kw, 1.8)

    def test_permitted_request_has_no_event(self) -> None:
        self.assertEqual(limits().project(2.5, conditions(net=1)), Projection(2.5, None))

    def test_cause_is_the_binding_limit(self) -> None:
        for cause, constraints, request, situation, expected in (
            (Limit.POWER, limits(), -5, conditions(), -4),
            (Limit.ENERGY, limits(), -4, conditions(energy=1), 0),
            (Limit.ENERGY, limits(), 4, conditions(energy=9), 0),
            (Limit.IMPORT, limits(max_import=5), 4, conditions(net=3), 2),
            (Limit.EXPORT, limits(max_export=1), -4, conditions(net=1), -2),
            (Limit.RAMP, limits(ramp=4), 4, conditions(previous_kw=1), 2),
            (Limit.BATTERY_OUTAGE, limits(), 3, conditions(battery_available=False), 0),
            (Limit.GRID_OUTAGE, limits(), 0, conditions(net=2, grid_available=False), -2),
        ):
            with self.subTest(cause=cause, request=request):
                result = constraints.project(request, situation)
                self.assertAlmostEqual(result.power_kw, expected)
                self.assertEqual(result.event.cause, cause)
                self.assertFalse(result.event.infeasible)
                self.assertEqual(result.event.violation_kw, 0)

    def test_matches_the_reference_function(self) -> None:
        for energy in (1, 1.2, 5, 8.7, 9):
            for request in (-6, -3, 0, 3, 6):
                for net in (-7, -3.2, 0, 3.2, 7):
                    with self.subTest(energy=energy, request=request, net=net):
                        try:
                            expected = coupled(energy, request, net, 5, 2)[1]
                        except ValueError:
                            with self.assertRaises(InfeasibleStepError):
                                limits(5, 2).project(request, conditions(energy, net))
                            continue
                        result = limits(5, 2).project(request, conditions(energy, net))
                        self.assertEqual(result.power_kw, expected)


class InfeasibleTest(unittest.TestCase):
    def fail_step(self, constraints: ConstraintSet, situation: Conditions, request: float = 0):
        with self.assertRaises(InfeasibleStepError) as caught:
            constraints.project(request, situation)
        event = caught.exception.event
        self.assertTrue(event.infeasible)
        self.assertIsNone(event.projected_kw)
        return caught.exception, event

    def test_infeasible_grid(self) -> None:
        error, event = self.fail_step(limits(max_import=5), conditions(energy=1, net=10), -3)
        self.assertEqual((event.cause, event.conflict), (Limit.IMPORT, Limit.ENERGY))
        self.assertEqual((event.tick, event.requested_kw), (7, -3))
        self.assertAlmostEqual(event.violation_kw, 5)
        for part in ("tick 7", "import_limit", "energy_limit"):
            self.assertIn(part, str(error))

    def test_empty_intersection(self) -> None:
        for name, constraints, situation, cause, conflict in (
            ("import", limits(5), conditions(net=10), Limit.IMPORT, Limit.POWER),
            ("export", limits(5, 0), conditions(9, -2), Limit.EXPORT, Limit.ENERGY),
            (
                "battery outage",
                limits(5),
                conditions(net=6, battery_available=False),
                Limit.IMPORT,
                Limit.BATTERY_OUTAGE,
            ),
            (
                "grid outage",
                limits(),
                conditions(net=5, grid_available=False),
                Limit.GRID_OUTAGE,
                Limit.POWER,
            ),
            (
                "ramp",
                limits(5, ramp=4),
                conditions(net=8, previous_kw=0),
                Limit.IMPORT,
                Limit.RAMP,
            ),
        ):
            with self.subTest(name):
                _, event = self.fail_step(constraints, situation)
                self.assertEqual((event.cause, event.conflict), (cause, conflict))
                self.assertGreater(event.violation_kw, 0)

    def test_violation_is_not_an_intervention(self) -> None:
        _, event = self.fail_step(limits(max_import=5), conditions(energy=1, net=10), -3)
        self.assertEqual(event.intervention_kw, 0)
        event = limits().project(-5, conditions()).event
        self.assertEqual((event.intervention_kw, event.violation_kw), (1, 0))

    def test_unsolvable_step_books_no_power_balance(self) -> None:
        """The battery covers the load above the import limit until it is empty."""
        constraints, energy, previous, booked = limits(max_import=5), 2, None, []
        with self.assertRaises(InfeasibleStepError) as caught:
            for tick in range(10):
                situation = conditions(energy, 7, tick=tick, previous_kw=previous)
                power = constraints.project(0, situation).power_kw
                step = PLANT.step(energy, power, net_load_kw=7, step_hours=0.25)
                booked.append(step)
                energy, previous = step.energy_after_kwh, step.executed_kw
        self.assertEqual([step.grid_kw for step in booked], [5])
        event = caught.exception.event
        self.assertEqual((event.tick, event.cause), (1, Limit.IMPORT))
        self.assertEqual(event.conflict, Limit.ENERGY)


class RampAndOutageTest(unittest.TestCase):
    def test_ramp_depends_on_the_step_length(self) -> None:
        for hours, expected in ((0.25, 1), (0.5, 2)):
            with self.subTest(hours=hours):
                situation = conditions(previous_kw=0, step_hours=hours)
                self.assertEqual(limits(ramp=4).project(4, situation).power_kw, expected)

    def test_first_step_has_no_ramp(self) -> None:
        self.assertEqual(limits(ramp=4).project(4, conditions()), Projection(4, None))

    def test_power_may_always_return_to_zero(self) -> None:
        constraints = limits(ramp=4)
        self.assertEqual(constraints.project(0, conditions(previous_kw=-4)).power_kw, 0)
        # From -4 kW the ramp of 1 kW per step does not reach beyond zero.
        self.assertEqual(constraints.project(3, conditions(previous_kw=-4)).power_kw, 0)
        empty = constraints.project(-4, conditions(energy=1, previous_kw=-4))
        self.assertEqual((empty.power_kw, empty.event.cause), (0, Limit.ENERGY))
        outage = conditions(previous_kw=4, battery_available=False)
        self.assertEqual(constraints.project(4, outage).power_kw, 0)

    def test_grid_outage_is_covered_by_the_battery(self) -> None:
        for net in (3, -3):
            with self.subTest(net=net):
                situation = conditions(net=net, grid_available=False)
                self.assertEqual(limits().project(0, situation).power_kw, -net)


class RoundingTest(unittest.TestCase):
    def test_rounding_does_not_make_a_step_unsolvable(self) -> None:
        net = 0.3 - (0.1 + 0.2)
        self.assertLess(net, 0)
        result = limits(max_export=0).project(0, conditions(energy=9, net=net))
        self.assertEqual(result, Projection(0, None))

    def test_projected_power_is_executed_unchanged(self) -> None:
        rng = random.Random(17)
        solved = failed = 0
        for _ in range(5000):
            spec = ConstraintSpec(rng.uniform(0, 6), rng.uniform(0, 6), rng.uniform(1, 40))
            situation = conditions(
                rng.choice((1, 9, rng.uniform(1, 9))),
                rng.uniform(-8, 8),
                previous_kw=rng.uniform(-4, 4),
                battery_available=rng.random() > 0.1,
                grid_available=rng.random() > 0.1,
            )
            try:
                result = ConstraintSet(PLANT, spec).project(rng.uniform(-6, 6), situation)
            except InfeasibleStepError:
                failed += 1
                continue
            solved += 1
            step = PLANT.step(
                situation.energy_kwh,
                result.power_kw,
                net_load_kw=situation.net_load_kw,
                step_hours=situation.step_hours,
            )
            self.assertEqual(step.executed_kw, result.power_kw)
            on_grid = situation.grid_available
            self.assertLessEqual(step.grid_kw, spec.max_import_kw * on_grid + 1e-9)
            self.assertGreaterEqual(step.grid_kw, -spec.max_export_kw * on_grid - 1e-9)
        self.assertGreater(min(solved, failed), 500)


class InvalidInputTest(unittest.TestCase):
    def test_invalid_specification(self) -> None:
        for values in ((-1, 0), (0, -1), (NAN, 0), (0, INF), (1, 1, 0), (1, 1, -1), (1, 1, NAN)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                ConstraintSpec(*values)

    def test_invalid_conditions(self) -> None:
        for change in (
            {"energy": 0.5},
            {"energy": NAN},
            {"net": INF},
            {"step_hours": 0},
            {"previous_kw": NAN},
            {"tick": -1},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                limits(ramp=4).project(0, conditions(**change))

    def test_request_must_be_finite(self) -> None:
        for request in (NAN, INF, -INF):
            with self.subTest(request=request), self.assertRaises(ValueError):
                limits().project(request, conditions())

    def test_unsolvable_step_is_no_invalid_input(self) -> None:
        self.assertFalse(issubclass(InfeasibleStepError, ValueError))


if __name__ == "__main__":
    unittest.main()
