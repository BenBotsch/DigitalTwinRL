"""Tests for a charge on the highest import of a billing period."""

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from typing import Any

from digitaltwinrl.adapters.jsonl import JsonlEpisodeLog
from digitaltwinrl.application import compare_costs, run_case
from digitaltwinrl.bootstrap import load_scenario
from digitaltwinrl.domain.constraints import InfeasibleStepError
from digitaltwinrl.domain.controller import IdleController
from digitaltwinrl.domain.episode import Episode, Scenario, StepRecord, TerminalRule, summarise
from digitaltwinrl.domain.plant import PlantStep
from digitaltwinrl.domain.tariff import CostSpec, PeakCharge, Price, step_cost

from .scenarios import CONTENT, RandomController, content

CHARGE = {"eur_kw": 2.5, "previous_kw": 3.0}


def charged(**changes: Any) -> dict[str, Any]:
    """Return the fixture in the format with a peak charge."""
    costs = {**CONTENT["costs"], "peak_charge": {**CHARGE, **changes}}
    return content(schema_rev="scenario@2", costs=costs)


class PeakCostTest(unittest.TestCase):
    def bill(self, grid_kw: float, peak_kw: float | None, charge: PeakCharge | None) -> float:
        return step_cost(
            PlantStep(5.0, 5.0, 0.0, 0.0, grid_kw), Price(0.3, 0.1),
            CostSpec(0.05, 0.2, 10.0, charge), step_hours=0.25, intervention_kw=0.0,
            peak_kw=peak_kw,
        ).peak_eur  # fmt: skip

    def test_only_the_increase_is_billed(self) -> None:
        charge = PeakCharge(eur_kw=2.0, previous_kw=4.0)
        for grid, expected in ((3.0, 0.0), (4.0, 0.0), (5.5, 3.0), (-9.0, 0.0)):
            with self.subTest(grid):
                self.assertEqual(self.bill(grid, 4.0, charge), expected)
        # A feed-in is no negative import.
        self.assertEqual(self.bill(-1.0, 0.0, charge), 0.0)

    def test_tariff_without_a_charge_bills_nothing(self) -> None:
        self.assertEqual(self.bill(9.0, None, None), 0.0)

    def test_charge_needs_the_previous_peak(self) -> None:
        with self.assertRaisesRegex(ValueError, "peak"):
            self.bill(9.0, None, PeakCharge(2.0, 0.0))

    def test_invalid_charge_is_rejected(self) -> None:
        for values in ((-1.0, 0.0), (1.0, -1.0), (float("nan"), 0.0), (1.0, float("inf"))):
            with self.subTest(values), self.assertRaises(ValueError):
                PeakCharge(*values)


class PeakCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def load(self, value: dict[str, Any]) -> Scenario:
        path = self.folder / "scenario.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return load_scenario(path)


class PeakEpisodeTest(PeakCase):
    def run_random(self, scenario: Scenario) -> tuple[StepRecord, ...]:
        return run_case(scenario, RandomController(), JsonlEpisodeLog(self.folder / "log.jsonl"))

    def test_sum_of_the_increases_is_the_change_of_the_peak(self) -> None:
        scenario = self.load(charged(previous_kw=1.0))
        records = self.run_random(scenario)
        highest = 1.0
        for record in records:
            assert record.cost is not None and record.grid_kw is not None
            self.assertEqual(record.observation.peak_kw, highest)
            highest = max(highest, record.grid_kw)
        self.assertGreater(highest, 1.0)
        summary = summarise(records)
        assert summary.peak_cost_eur is not None and summary.cost_eur is not None
        self.assertAlmostEqual(summary.peak_cost_eur, 2.5 * (highest - 1.0))
        parts = [
            cost.energy_eur + cost.wear_eur + cost.intervention_eur
            for record in records
            if (cost := record.cost)
        ]
        self.assertAlmostEqual(summary.cost_eur, sum(parts) + summary.peak_cost_eur)
        self.assertAlmostEqual(sum(record.reward_eur for record in records), -summary.cost_eur)

    def test_scenario_without_a_charge_is_unchanged(self) -> None:
        plain = self.run_random(self.load(content()))
        self.assertTrue(all(record.observation.peak_kw is None for record in plain))
        summary = summarise(plain)
        self.assertIsNone(summary.peak_cost_eur)
        self.assertIn("total_cost_eur@1", summary.metrics())

    def test_old_metrics_do_not_cover_a_peak_charge(self) -> None:
        # `total_cost_eur@1` is frozen as energy, wear and interventions.
        summary = summarise(self.run_random(self.load(charged())))
        with self.assertRaisesRegex(ValueError, "peak charge"):
            summary.metrics()

    def test_log_keeps_peak_and_cost(self) -> None:
        records = self.run_random(self.load(charged(previous_kw=0.0)))
        log = JsonlEpisodeLog(self.folder / "log.jsonl")
        self.assertEqual(log.read(records[0].episode), records)
        self.assertTrue(any(record.cost and record.cost.peak_eur for record in records))

    def test_comparison_contains_the_peak_cost(self) -> None:
        scenario = self.load({**charged(previous_kw=0.0), "following": None})
        records = run_case(scenario, IdleController, JsonlEpisodeLog(self.folder / "idle.jsonl"))
        (pair,) = compare_costs(TerminalRule(5.0, 1e-6), [records], [records])
        self.assertEqual(pair.baseline_eur, summarise(records).cost_eur)

    def test_failed_step_leaves_the_peak(self) -> None:
        scenario = self.load(charged())
        ticks = (replace(scenario.spec.ticks[0], load_kw=500.0),)
        episode = Episode(scenario.limits, scenario.costs, replace(scenario.spec, ticks=ticks))
        with self.assertRaises(InfeasibleStepError):
            episode.advance(0.0)
        self.assertEqual(episode.observe().peak_kw, 3.0)


class PeakFormatTest(PeakCase):
    def test_format_with_and_without_a_charge(self) -> None:
        self.assertEqual(self.load(charged()).costs.peak_charge, PeakCharge(2.5, 3.0))
        self.assertIsNone(self.load(content()).costs.peak_charge)

    def test_charge_belongs_to_the_second_format_only(self) -> None:
        wrong = {
            "first format": {**charged(), "schema_rev": "scenario@1"},
            "without a charge": content(schema_rev="scenario@2"),
            "no object": content(
                schema_rev="scenario@2", costs={**CONTENT["costs"], "peak_charge": None}
            ),
            "unknown field": charged(period="month"),
            "text": charged(eur_kw="2.5"),
            "negative": charged(previous_kw=-1),
            "unknown format": {**charged(), "schema_rev": "scenario@3"},
        }
        for name, value in wrong.items():
            with self.subTest(name), self.assertRaises(ValueError):
                self.load(value)


if __name__ == "__main__":
    unittest.main()
