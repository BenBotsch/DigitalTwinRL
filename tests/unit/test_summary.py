"""Tests for the values that are calculated from the records of one episode."""

import json
import re
import tempfile
import unittest
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from digitaltwinrl.adapters.jsonl import JsonlEpisodeLog
from digitaltwinrl.application import run_case
from digitaltwinrl.bootstrap import load_scenario
from digitaltwinrl.domain.constraints import ConstraintEvent, Limit
from digitaltwinrl.domain.episode import Observation, StepRecord, WorstWeek, summarise
from digitaltwinrl.domain.tariff import StepCost

from .scenarios import FIXTURE, ROOT, RandomController

START = datetime(2026, 3, 2, tzinfo=UTC)
METRICS = ROOT / "protocols/twin.battery/v1/metrics.yaml"


def steps(
    grid_kw: Sequence[float], *, energy_eur: Sequence[float] | None = None, step_hours: float = 1.0
) -> list[StepRecord]:
    """Return the records of a complete episode with an idle battery."""
    costs = energy_eur or [0.0] * len(grid_kw)
    return [
        StepRecord(
            episode="constructed/idle@1/s1/p1",
            scenario_sha256="a" * 64,
            tick=tick,
            step_hours=step_hours,
            observation=Observation(
                tick=tick,
                time_utc=START + timedelta(hours=tick * step_hours),
                energy_kwh=5.0,
                measurements={},
                previous_kw=0.0 if tick else None,
                battery_available=True,
                grid_available=True,
                remaining_hours=(len(grid_kw) - tick) * step_hours,
                forecast=None,
                peak_kw=None,
            ),
            requested_kw=0.0,
            executed_kw=0.0,
            grid_kw=power,
            energy_before_kwh=5.0,
            energy_after_kwh=5.0,
            cost=StepCost(cost, 0.0, 0.0, 0.0),
            reward_eur=-cost,
            event=None,
        )
        for tick, (power, cost) in enumerate(zip(grid_kw, costs, strict=True))
    ]


def event(tick: int, *, solvable: bool) -> ConstraintEvent:
    return ConstraintEvent(
        tick=tick,
        requested_kw=0.0,
        projected_kw=-1.0 if solvable else None,
        bound_kw=-1.0,
        cause=Limit("import_limit"),
        conflict=None if solvable else Limit("energy_limit"),
        violation_kw=0.0 if solvable else 5.0,
    )


def failed(records: list[StepRecord]) -> list[StepRecord]:
    """Return the episode with a last step that has no solution."""
    last = records[-1]
    lost = replace(
        last, executed_kw=None, grid_kw=None, energy_after_kwh=None, cost=None, reward_eur=-10.0,
        event=event(last.tick, solvable=False),
    )  # fmt: skip
    return [*records[:-1], lost]


class SummaryTest(unittest.TestCase):
    def test_summary_rebuilt_from_steps(self) -> None:
        scenario = load_scenario(FIXTURE / "scenario.json")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "episodes.jsonl"
            records = run_case(scenario, RandomController(), JsonlEpisodeLog(path))
            stored = JsonlEpisodeLog(path).read(records[0].episode)
        summary = summarise(stored)
        self.assertEqual(summary, summarise(records))
        # The expected values come from the text of the stored rows and not from the package.
        text = (FIXTURE / "episodes.jsonl").read_text(encoding="utf-8")
        rows = [json.loads(line) for line in text.splitlines()]
        parts = [{name: float(value) for name, value in row["cost"].items()} for row in rows]
        self.assertEqual(summary.steps, 8)
        self.assertEqual(summary.terminal_kwh, rows[-1]["energy_after_kwh"])
        self.assertAlmostEqual(summary.cost_eur, -sum(float(row["reward_eur"]) for row in rows))
        self.assertAlmostEqual(summary.energy_cost_eur, sum(part["energy_eur"] for part in parts))
        imports = [max(0.0, row["grid_kw"]) for row in rows]
        self.assertAlmostEqual(summary.imports_kwh, sum(imports) / 4)
        self.assertEqual(summary.max_kw, max(imports))
        self.assertAlmostEqual(
            summary.throughput_kwh, sum(abs(row["executed_kw"]) for row in rows) / 4
        )
        self.assertEqual(summary.interventions, 5)
        self.assertEqual(summary.violations, 0)
        self.assertIsNone(summary.failure)

    def test_worked_grid_metrics(self) -> None:
        summary = summarise(steps([2.0, -3.0, 4.0, 1.0], step_hours=0.5))
        self.assertEqual(summary.imports_kwh, 3.5)
        self.assertEqual(summary.max_kw, 4.0)
        self.assertEqual(summary.load_factor, 7.0 / 16.0)
        # The feed-in counts as no import, so the changes are 2, 4 and 3.
        self.assertEqual(summary.ramp_kw, 3.0)

    def test_constant_import_has_the_load_factor_one(self) -> None:
        self.assertEqual(summarise(steps([0.1] * 7)).load_factor, 1.0)

    def test_load_factor_undefined_without_import(self) -> None:
        for name, power in {"feed_in": -1.0, "island": 0.0, "rounding": 2.0e-16}.items():
            with self.subTest(name):
                summary = summarise(steps([power, power, -0.5]))
                self.assertIsNone(summary.load_factor)
                self.assertAlmostEqual(summary.max_kw, 0.0)

    def test_ramp_requires_fixed_interval(self) -> None:
        records = steps([1.0, 2.0, 3.0])
        mixed = [*records[:2], replace(records[2], step_hours=0.25)]
        with self.assertRaisesRegex(ValueError, "tick 2: the interval"):
            summarise(mixed)
        gap = replace(records[2].observation, time_utc=START + timedelta(hours=3))
        with self.assertRaisesRegex(ValueError, "tick 2: the interval"):
            summarise([*records[:2], replace(records[2], observation=gap)])
        self.assertIsNone(summarise(steps([1.0])).ramp_kw)
        self.assertEqual(summarise(steps([1.0, 3.0])).ramp_kw, 2.0)

    def test_interventions_and_violations_are_separate(self) -> None:
        records = steps([1.0, 2.0, 3.0])
        limited = [replace(records[0], event=event(0, solvable=True)), *records[1:]]
        self.assertEqual((summarise(limited).interventions, summarise(limited).violations), (1, 0))
        summary = summarise(failed(limited))
        self.assertEqual((summary.interventions, summary.violations), (1, 1))
        self.assertEqual((summarise(failed(records)).interventions), 0)

    def test_failed_episode_has_no_totals(self) -> None:
        summary = summarise(failed(steps([1.0] * 200, energy_eur=[-1.0] * 200)))
        self.assertEqual(summary.steps, 199)
        self.assertEqual(summary.failure, event(199, solvable=False))
        for name in (
            "terminal_kwh", "cost_eur", "energy_cost_eur", "imports_kwh", "max_kw",
            "throughput_kwh", "load_factor", "ramp_kw",
        ):  # fmt: skip
            self.assertIsNone(getattr(summary, name), name)
        self.assertEqual(set(summary.worst_week.values()), {None})
        defined = {name for name, value in summary.metrics().items() if value is not None}
        self.assertEqual(defined, {"violations@1"})

    def test_failure_before_the_planned_end(self) -> None:
        records = steps([1.0] * 5)
        for executed in range(5):
            with self.subTest(executed=executed):
                summary = summarise(failed(records[: executed + 1]))
                self.assertEqual((summary.steps, summary.violations), (executed, 1))


class WorstWeekTest(unittest.TestCase):
    def test_worst_week_reported(self) -> None:
        # The expensive hours lie across the border between two blocks of seven days.
        power = [1.0] * 504
        cost = [0.1] * 504
        power[100:110] = [5.0] * 10
        cost[160:180] = [2.0] * 20
        summary = summarise(steps(power, energy_eur=cost))
        worst = summary.worst_week["total_cost_eur"]
        assert worst is not None
        self.assertEqual(worst.first_tick, 12)
        self.assertAlmostEqual(worst.value, 148 * 0.1 + 20 * 2.0)
        self.assertEqual(summary.worst_week["energy_cost_eur"], worst)
        self.assertEqual(summary.worst_week["import_kwh"], WorstWeek(0, 158 + 50))
        self.assertEqual(summary.worst_week["throughput_kwh"], WorstWeek(0, 0))
        self.assertEqual(summary.worst_week["interventions"], WorstWeek(0, 0))

    def test_income_is_not_the_worst_week(self) -> None:
        cost = [-1.0] * 336
        cost[200] = -0.5
        summary = summarise(steps([0.0] * 336, energy_eur=cost))
        self.assertEqual(summary.worst_week["total_cost_eur"], WorstWeek(33, -167.5))

    def test_week_needs_seven_days(self) -> None:
        self.assertEqual(set(summarise(steps([1.0] * 167)).worst_week.values()), {None})
        self.assertEqual(
            summarise(steps([1.0] * 168)).worst_week["import_kwh"], WorstWeek(0, 168.0)
        )
        quarters = summarise(steps([1.0] * 673, step_hours=0.25))
        self.assertEqual(quarters.worst_week["import_kwh"], WorstWeek(0, 168.0))

    def test_step_that_does_not_divide_a_week(self) -> None:
        summary = summarise(steps([1.0] * 60, step_hours=5.0))
        self.assertEqual(set(summary.worst_week.values()), {None})
        self.assertEqual(summary.imports_kwh, 300.0)


class RecordCheckTest(unittest.TestCase):
    def test_records_that_are_no_complete_episode(self) -> None:
        records = steps([1.0, 2.0, 3.0])
        lost = failed(records[:2])[-1]
        cases = {
            "empty": [],
            "first tick missing": records[1:],
            "tick missing": [records[0], records[2]],
            "wrong order": [records[1], records[0], records[2]],
            "still running": records[:2],
            "two episodes": [*records[:2], replace(records[2], episode="other")],
            "two scenarios": [*records[:2], replace(records[2], scenario_sha256="b" * 64)],
            "energy jumps": [*records[:2], replace(records[2], energy_before_kwh=6.0)],
            "step after a failure": [records[0], lost, records[2]],
            "cost missing": [*records[:2], replace(records[2], cost=None)],
            "failure with a result in between": [
                records[0], replace(records[1], event=event(1, solvable=False)), records[2]
            ],
            "failure with a cost": [
                *records[:2], replace(records[2], event=event(2, solvable=False))
            ],
        }  # fmt: skip
        for name, case in cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                summarise(case)

    def test_episode_that_is_cut_off(self) -> None:
        records = [
            replace(record, observation=replace(record.observation, remaining_hours=None))
            for record in steps([1.0, 2.0])
        ]
        self.assertEqual(summarise(records).imports_kwh, 3.0)


def read_metrics() -> list[dict[str, str]]:
    """Read the flat list in `metrics.yaml` without a YAML library.

    The wheel is tested without other packages. Every other form of a line is an error.
    """
    metrics: list[dict[str, str]] = []
    for line in METRICS.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        match = re.fullmatch(r'(- |  )([a-z_]+): (?:"([^"\\]+)"|([a-z0-9][\w.-]*))', line)
        if match is None:
            raise ValueError(f"unexpected line: {line}")
        if match[1] == "- ":
            metrics.append({})
        metrics[-1][match[2]] = match[3] or match[4]
    return metrics


class MetricFileTest(unittest.TestCase):
    def test_file_defines_every_metric_of_the_summary(self) -> None:
        metrics = read_metrics()
        names = [f"{metric['name']}@{metric['version']}" for metric in metrics]
        self.assertEqual(names, list(summarise(steps([1.0])).metrics()))
        for metric in metrics:
            with self.subTest(metric["name"]):
                self.assertEqual(
                    list(metric),
                    ["name", "version", "unit", "direction", "population", "aggregation",
                     "missing_policy"],
                )  # fmt: skip

    def test_primary_metric_fits_the_study_plan(self) -> None:
        plan = json.loads((ROOT / "examples/study-plan.json").read_text(encoding="utf-8"))
        (primary,) = (m for m in read_metrics() if f"{m['name']}@{m['version']}" == plan["primary"])
        self.assertEqual(primary["direction"], "lower")
        self.assertEqual(primary["missing_policy"], plan["failure_policy"])

    def test_metrics_contain_the_values_of_the_summary(self) -> None:
        summary = summarise(steps([1.0] * 169, energy_eur=[0.5] * 169))
        metrics = summary.metrics()
        self.assertEqual(metrics["total_cost_eur@1"], summary.cost_eur)
        self.assertEqual(metrics["worst_week_total_cost_eur@1"], 84.0)
        self.assertEqual(metrics["peak_import_kw@1"], 1.0)
        self.assertEqual(metrics["import_ramp_kw@1"], 0.0)


if __name__ == "__main__":
    unittest.main()
