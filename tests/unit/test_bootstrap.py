"""Tests for the composition root."""

import unittest

from digitaltwinrl.bootstrap import create_plant
from digitaltwinrl.domain.plant import BatterySpec

BATTERY = {"min_kwh": 1, "max_kwh": 9, "max_kw": 4, "eta_charge": 0.95, "eta_discharge": 0.9}


class CreatePlantTest(unittest.TestCase):
    def test_values_reach_the_battery(self) -> None:
        self.assertEqual(create_plant(BATTERY).battery, BatterySpec(1, 9, 4, 0.95, 0.9))

    def test_incomplete_or_unknown_fields_are_rejected(self) -> None:
        missing = {name: value for name, value in BATTERY.items() if name != "max_kw"}
        for battery, name in ((missing, "max_kw"), ({**BATTERY, "max_kwh2": 1}, "max_kwh2")):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                create_plant(battery)

    def test_invalid_values_are_rejected(self) -> None:
        for value in ("4", None, True, float("nan"), -1):
            with self.subTest(value=value), self.assertRaises(ValueError):
                create_plant({**BATTERY, "max_kw": value})


if __name__ == "__main__":
    unittest.main()
