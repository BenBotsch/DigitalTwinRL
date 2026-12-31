"""Tests for the cost balance of one step."""

import unittest

from digitaltwinrl.domain.plant import PlantStep
from digitaltwinrl.domain.tariff import CostSpec, Price, step_cost

COSTS = CostSpec(wear_eur_kwh=0.05, intervention_eur_kwh=0.2, failure_eur=10.0)


def plant_step(executed_kw: float, grid_kw: float) -> PlantStep:
    # The request differs on purpose, because it must never be billed.
    return PlantStep(5.0, 5.0, executed_kw - 1.0, executed_kw, grid_kw)


class StepCostTest(unittest.TestCase):
    def cost(self, step: PlantStep, price: Price, intervention_kw: float = 0.0):
        return step_cost(
            step,
            price,
            COSTS,
            step_hours=0.25,
            intervention_kw=intervention_kw,
            peak_kw=None,
        )

    def test_worked_step(self) -> None:
        # 0.2 kWh of feed-in at 0.08 EUR and 1 kWh of throughput at 0.05 EUR.
        cost = self.cost(plant_step(-4.0, -0.8), Price(0.31, 0.08), intervention_kw=1.0)
        self.assertAlmostEqual(cost.energy_eur, -0.016)
        self.assertAlmostEqual(cost.wear_eur, 0.05)
        self.assertAlmostEqual(cost.intervention_eur, 0.05)
        self.assertAlmostEqual(cost.operating_eur, 0.034)
        self.assertAlmostEqual(cost.total_eur, 0.084)

    def test_negative_price(self) -> None:
        price = Price(buy_eur_kwh=-0.1, sell_eur_kwh=-0.04)
        self.assertAlmostEqual(self.cost(plant_step(0.0, 2.0), price).energy_eur, -0.05)
        self.assertAlmostEqual(self.cost(plant_step(0.0, -2.0), price).energy_eur, 0.02)

    def test_direction_of_an_intervention_does_not_matter(self) -> None:
        step, price = plant_step(0.0, 0.0), Price(0.3, 0.1)
        self.assertEqual(self.cost(step, price, 1.0), self.cost(step, price, -1.0))

    def test_invalid_values_are_rejected(self) -> None:
        for value in (float("nan"), float("inf"), -0.1):
            with self.subTest(value=value), self.assertRaises(ValueError):
                CostSpec(value, 0.0, 0.0)
        with self.assertRaises(ValueError):
            Price(float("nan"), 0.1)


if __name__ == "__main__":
    unittest.main()
