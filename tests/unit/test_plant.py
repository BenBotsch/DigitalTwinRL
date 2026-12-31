"""Tests for the battery model of the plant module."""

import hashlib
import json
import random
import sys
import unittest
from pathlib import Path
from typing import ClassVar

ROOT = Path(__file__).resolve().parents[2]
# The package is not installable before DT-01-05, so the tests read the source folder.
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "examples")]

from battery_step import battery_step  # noqa: E402

from digitaltwinrl.domain.plant import BatterySpec, EnergyBalanceError, Plant  # noqa: E402

SPEC = BatterySpec(min_kwh=1, max_kwh=9, max_kw=4, eta_charge=0.95, eta_discharge=0.95)
NAN, INF = float("nan"), float("inf")


class PlantStepTest(unittest.TestCase):
    def setUp(self) -> None:
        self.plant = Plant(SPEC)

    def test_worked_step(self) -> None:
        scenario = json.loads((ROOT / "examples/scenario.json").read_text(encoding="utf-8"))
        battery, seen = dict(scenario["battery"]), scenario["observation"]
        energy = battery.pop("initial_kwh")
        step = Plant(BatterySpec(**battery)).step(
            energy,
            scenario["action"]["requested_kw"],
            net_load_kw=seen["load_kw"] - seen["pv_kw"],
            step_hours=scenario["step_hours"],
        )
        self.assertEqual(step.requested_kw, -5)
        self.assertEqual(step.executed_kw, -4)
        self.assertEqual(step.energy_before_kwh, 5)
        self.assertAlmostEqual(step.energy_after_kwh, 3.94737, places=5)
        self.assertAlmostEqual(step.grid_kw, -0.8)

    def test_full_battery(self) -> None:
        step = self.plant.step(9, 3, net_load_kw=0, step_hours=0.25)
        self.assertEqual((step.energy_after_kwh, step.executed_kw), (9, 0))

    def test_empty_battery(self) -> None:
        step = self.plant.step(1, -3, net_load_kw=2, step_hours=0.25)
        self.assertEqual((step.energy_after_kwh, step.executed_kw, step.grid_kw), (1, 0, 2))

    def test_idle_keeps_energy(self) -> None:
        for energy in (1, 3.3, 9):
            with self.subTest(energy=energy):
                step = self.plant.step(energy, 0, net_load_kw=1, step_hours=0.25)
                self.assertEqual((step.energy_after_kwh, step.executed_kw), (energy, 0))

    def test_nan_rejected(self) -> None:
        valid = {"energy_kwh": 5, "requested_kw": 1, "net_load_kw": 0, "step_hours": 0.25}
        for name in valid:
            for value in (NAN, INF, -INF):
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    self.plant.step(**{**valid, name: value})

    def test_invalid_state_rejected(self) -> None:
        for energy, hours in ((0.5, 0.25), (9.5, 0.25), (5, 0), (5, -1)):
            with self.subTest(energy=energy, hours=hours), self.assertRaises(ValueError):
                self.plant.step(energy, 0, net_load_kw=0, step_hours=hours)

    def test_limits_hold_over_many_steps(self) -> None:
        """Rounding at a limit must neither accumulate nor reject the next step."""
        rng = random.Random(17)
        for _ in range(200):
            low = rng.uniform(0, 5)
            spec = BatterySpec(
                low,
                low + rng.uniform(0.1, 20),
                rng.uniform(0.1, 9),
                rng.uniform(0.5, 1),
                rng.uniform(0.5, 1),
            )
            plant, energy = Plant(spec), low
            for _ in range(100):
                step = plant.step(
                    energy, rng.uniform(-12, 12), net_load_kw=0, step_hours=rng.uniform(0.05, 1)
                )
                energy = step.energy_after_kwh
                self.assertLessEqual(abs(step.executed_kw), spec.max_kw)
                self.assertGreaterEqual(energy, spec.min_kwh - 1e-9)
                self.assertLessEqual(energy, spec.max_kwh + 1e-9)

    def test_rounding_at_the_limit_keeps_the_next_step_valid(self) -> None:
        emptied = self.plant.step(2.9, -4, net_load_kw=0, step_hours=0.5).energy_after_kwh
        self.assertLess(emptied, 1)
        idle = self.plant.step(emptied, -4, net_load_kw=0, step_hours=0.5)
        self.assertEqual((idle.energy_after_kwh, idle.executed_kw), (emptied, 0))
        self.assertEqual(str(idle.executed_kw), "0.0")

    def test_matches_the_reference_function(self) -> None:
        for energy in (1, 1.2, 5, 8.7, 9):
            for request in (-6, -4, -0.5, 0, 0.5, 4, 6):
                with self.subTest(energy=energy, request=request):
                    step = self.plant.step(energy, request, net_load_kw=0, step_hours=0.25)
                    expected = battery_step(energy, request)
                    self.assertEqual((step.energy_after_kwh, step.executed_kw), expected)

    def test_energy_is_not_corrected_silently(self) -> None:
        class WithoutLimits(Plant):
            def power_bounds(self, energy_kwh: float, step_hours: float) -> tuple[float, float]:
                return -100, 100

        for energy, request in ((9, 4), (1, -4)):
            with self.subTest(energy=energy), self.assertRaises(EnergyBalanceError):
                WithoutLimits(SPEC).step(energy, request, net_load_kw=0, step_hours=0.25)


class FixtureManifestTest(unittest.TestCase):
    def test_digest_matches_the_scenario(self) -> None:
        manifest = json.loads((ROOT / "data/manifests/worked-step.json").read_text("utf-8"))
        content = (ROOT / "examples/scenario.json").read_bytes()
        self.assertEqual(manifest["sha256"], hashlib.sha256(content).hexdigest())


class BatterySpecTest(unittest.TestCase):
    valid: ClassVar = {
        "min_kwh": 1,
        "max_kwh": 9,
        "max_kw": 4,
        "eta_charge": 0.95,
        "eta_discharge": 0.95,
    }

    def test_nan_rejected(self) -> None:
        for name in self.valid:
            with self.subTest(name=name), self.assertRaises(ValueError):
                BatterySpec(**{**self.valid, name: NAN})

    def test_invalid_efficiency(self) -> None:
        for name in ("eta_charge", "eta_discharge"):
            for value in (0, -0.1, 1.01):
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    BatterySpec(**{**self.valid, name: value})

    def test_invalid_limits_rejected(self) -> None:
        for change in ({"min_kwh": -1}, {"min_kwh": 10}, {"max_kw": -1}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                BatterySpec(**{**self.valid, **change})


if __name__ == "__main__":
    unittest.main()
