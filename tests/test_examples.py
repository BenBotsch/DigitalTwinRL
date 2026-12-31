"""Checks for the reference functions and the example scenario."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "examples"))

from battery_step import battery_step  # noqa: E402
from coupled_step import coupled  # noqa: E402


class BatteryStepTest(unittest.TestCase):
    def test_scenario_matches_the_worked_step(self) -> None:
        scenario = json.loads((ROOT / "examples/scenario.json").read_text(encoding="utf-8"))
        battery, seen, action = scenario["battery"], scenario["observation"], scenario["action"]
        energy, power = battery_step(
            battery["initial_kwh"],
            action["requested_kw"],
            scenario["step_hours"],
            battery["min_kwh"],
            battery["max_kwh"],
            battery["max_kw"],
            battery["eta_charge"],
            battery["eta_discharge"],
        )
        self.assertEqual(power, action["executed_kw"])
        self.assertAlmostEqual(energy, 3.94737, places=5)
        self.assertAlmostEqual(seen["load_kw"] - seen["pv_kw"] + power, -0.8)

    def test_full_and_empty_battery(self) -> None:
        self.assertEqual(battery_step(9, 3), (9, 0))
        self.assertEqual(battery_step(1, -3), (1, 0))

    def test_invalid_input_is_rejected(self) -> None:
        for arguments in ({"e": float("nan")}, {"e": 0.5}, {"e": 5, "eta_c": 0}, {"e": 5, "dt": 0}):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                battery_step(request=1, **arguments)


class CoupledStepTest(unittest.TestCase):
    def test_prohibited_export_limits_the_discharge(self) -> None:
        energy, power, grid = coupled(5, -5, 3.2, 8, 0)
        self.assertEqual((power, grid), (-3.2, 0.0))
        self.assertAlmostEqual(energy, 5 - 0.25 * 3.2 / 0.95)

    def test_import_limit_reduces_the_charging_power(self) -> None:
        _, power, grid = coupled(5, 4, 3.2, 5, 0)
        self.assertAlmostEqual(power, 1.8)
        self.assertAlmostEqual(grid, 5)

    def test_unsolvable_step_is_reported(self) -> None:
        with self.assertRaisesRegex(ValueError, "infeasible"):
            coupled(1, -3, 10, 5, 0)

    def test_invalid_grid_input_is_rejected(self) -> None:
        for net, max_import in ((float("nan"), 8), (3.2, -1)):
            with self.subTest(net=net, max_import=max_import), self.assertRaises(ValueError):
                coupled(5, 0, net, max_import, 0)


if __name__ == "__main__":
    unittest.main()
