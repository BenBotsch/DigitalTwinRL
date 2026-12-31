"""Tests for the idle battery and the price rule."""

import tempfile
import unittest
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from digitaltwinrl.adapters.jsonl import JsonlEpisodeLog
from digitaltwinrl.application import run_case
from digitaltwinrl.bootstrap import load_scenario
from digitaltwinrl.domain.constraints import ConstraintSet
from digitaltwinrl.domain.controller import (
    IdleController,
    PriceRule,
    PriceThresholds,
    Setting,
    fit_thresholds,
)
from digitaltwinrl.domain.episode import (
    MEASUREMENTS,
    Measurement,
    Observation,
    Scenario,
    StepRecord,
)

from .scenarios import ROOT

DAYS = ROOT / "data/fixtures/reference-days"
TRAIN, TEST = load_scenario(DAYS / "train.json"), load_scenario(DAYS / "test.json")
TRAINED_UNTIL = datetime(2026, 6, 2, tzinfo=UTC)


def with_prices(scenario: Scenario, prices: Sequence[float], sha256: str = "0" * 64) -> Scenario:
    """Return the first steps of the scenario with other prices."""
    ticks = tuple(
        replace(tick, buy_eur_kwh=price)
        for tick, price in zip(scenario.spec.ticks, prices, strict=False)
    )
    return replace(scenario, sha256=sha256, spec=replace(scenario.spec, ticks=ticks))


def limits(low: float, high: float) -> PriceThresholds:
    return PriceThresholds(low, high, TRAINED_UNTIL, ("0" * 64,))


def seen(load: float | None, pv: float | None, buy: float | None, **changes) -> Observation:
    values = dict(zip(MEASUREMENTS, (load, pv, buy, 0.08), strict=True))
    start = Observation(
        tick=0,
        time_utc=TRAINED_UNTIL,
        energy_kwh=5.0,
        measurements={name: Measurement(value, True) for name, value in values.items()},
        previous_kw=None,
        battery_available=True,
        grid_available=True,
        remaining_hours=None,
        forecast=None,
        peak_kw=None,
    )
    return replace(start, **changes)


class ThresholdTest(unittest.TestCase):
    def test_thresholds_from_train_only(self) -> None:
        def fitted() -> PriceThresholds:
            return fit_thresholds([TRAIN], low_share=0.25, high_share=0.75)

        before = fitted()
        self.assertEqual(before.training, (TRAIN.sha256,))
        self.assertEqual(before.trained_until_utc, TRAINED_UNTIL)
        # Every price of the test day changes, and neither the limits nor the ID follow.
        for factor in (-3.0, 0.0, 10.0):
            test = with_prices(TEST, [factor * tick.buy_eur_kwh for tick in TEST.spec.ticks])
            rule = PriceRule(Setting.of(test), fitted())
            for tick in range(len(test.spec.ticks)):
                price = test.spec.ticks[tick].buy_eur_kwh
                time = test.spec.start_utc + timedelta(hours=tick)
                rule.act(seen(1.0, 0.0, price, time_utc=time), seed=0)
            self.assertEqual(rule.thresholds, before)
            self.assertEqual(rule.id, PriceRule(Setting.of(TEST), before).id)

    def test_worked_limits(self) -> None:
        # Sorted prices are 1 to 5, so the shares hit a price or lie between two of them.
        training = with_prices(TRAIN, [5.0, 1.0, 4.0, 2.0, 3.0])
        for low, high, expected in ((0.25, 0.75, (2.0, 4.0)), (0.125, 0.5, (1.5, 3.0))):
            with self.subTest(low=low):
                result = fit_thresholds([training], low_share=low, high_share=high)
                self.assertEqual((result.low_eur_kwh, result.high_eur_kwh), expected)

    def test_all_training_files_count(self) -> None:
        first = with_prices(TRAIN, [1.0, 2.0], "a" * 64)
        later = with_prices(TRAIN, [3.0, 4.0, 5.0], "b" * 64)
        for files in ([first, later], [later, first]):
            result = fit_thresholds(files, low_share=0.25, high_share=0.75)
            self.assertEqual((result.low_eur_kwh, result.high_eur_kwh), (2.0, 4.0))
            self.assertEqual(set(result.training), {"a" * 64, "b" * 64})
            self.assertEqual(result.trained_until_utc, datetime(2026, 6, 1, 3, tzinfo=UTC))

    def test_end_of_training_with_quarter_hours(self) -> None:
        training = replace(TRAIN, spec=replace(TRAIN.spec, step_hours=0.25))
        result = fit_thresholds([training], low_share=0.25, high_share=0.75)
        self.assertEqual(result.trained_until_utc, datetime(2026, 6, 1, 6, tzinfo=UTC))

    def test_missing_training_price_is_not_used(self) -> None:
        training = with_prices(TRAIN, [1.0, 99.0, 2.0, 3.0])
        ticks = list(training.spec.ticks)
        ticks[1] = replace(ticks[1], missing=frozenset({"buy_eur_kwh"}))
        training = replace(training, spec=replace(training.spec, ticks=tuple(ticks)))
        self.assertEqual(
            fit_thresholds([training], low_share=0.0, high_share=1.0).high_eur_kwh, 3.0
        )

    def test_training_without_a_result_is_rejected(self) -> None:
        flat = with_prices(TRAIN, [0.3] * 24)
        for training, low, high, text in (
            ([], 0.25, 0.75, "training"),
            ([flat], 0.25, 0.75, "below"),
            ([TRAIN, TRAIN], 0.25, 0.75, "twice"),
            ([TRAIN], 0.75, 0.25, "share"),
            ([TRAIN], -0.1, 0.5, "share"),
            ([TRAIN], 0.5, 1.1, "share"),
            ([TRAIN], float("nan"), 0.5, "share"),
        ):
            with self.subTest(low=low, high=high), self.assertRaisesRegex(ValueError, text):
                fit_thresholds(training, low_share=low, high_share=high)

    def test_invalid_limits_are_rejected(self) -> None:
        for low, high in ((0.3, 0.3), (0.4, 0.3), (float("nan"), 0.3), (0.1, float("inf"))):
            with self.subTest(low=low, high=high), self.assertRaises(ValueError):
                limits(low, high)
        with self.assertRaisesRegex(ValueError, "UTC"):
            PriceThresholds(0.1, 0.3, datetime(2026, 6, 2), ("0" * 64,))


class IdleTest(unittest.TestCase):
    def test_idle_requests_nothing(self) -> None:
        idle = IdleController(Setting.of(TEST))
        self.assertEqual(idle.id, "idle@1")
        self.assertEqual(idle.act(seen(3.0, 0.0, -0.1), seed=1), 0.0)


class PriceRuleTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rule = PriceRule(Setting.of(TEST), limits(0.2, 0.3))

    def act(self, load, pv, buy, **changes) -> float:
        return self.rule.act(seen(load, pv, buy, **changes), seed=0)

    def test_decision(self) -> None:
        for name, load, pv, buy, expected in (
            ("cheap", 1.0, 0.0, 0.1, 4.0),
            ("cheap limit", 1.0, 0.0, 0.2, 4.0),
            ("negative price and surplus", 1.0, 3.0, -0.1, 4.0),
            ("surplus", 1.0, 3.0, 0.25, 2.0),
            ("surplus at a high price", 1.0, 3.0, 0.4, 2.0),
            ("between the limits", 1.0, 0.0, 0.25, 0.0),
            ("expensive limit", 1.5, 0.5, 0.3, -1.0),
            ("expensive", 3.5, 0.5, 0.4, -3.0),
        ):
            with self.subTest(name):
                self.assertEqual(self.act(load, pv, buy), expected)

    def test_request_respects_the_known_limits(self) -> None:
        for name, observation, expected in (
            ("power", seen(9.0, 0.0, 0.4, energy_kwh=9.0), -4.0),
            ("energy", seen(9.0, 0.0, 0.4), -3.8),
            ("import", seen(6.0, 0.0, 0.1), 2.0),
            ("full", seen(1.0, 0.0, 0.1, energy_kwh=9.0), 0.0),
            ("empty", seen(1.0, 0.0, 0.4, energy_kwh=1.0), 0.0),
            ("battery outage", seen(1.0, 0.0, 0.1, battery_available=False), 0.0),
            ("grid outage", seen(1.0, 0.0, 0.1, grid_available=False), -1.0),
        ):
            with self.subTest(name):
                self.assertEqual(self.rule.act(observation, seed=0), expected)

    def test_ramp_and_step_length_are_respected(self) -> None:
        plant, spec = TEST.limits.plant, replace(TEST.limits.spec, max_ramp_kw_per_h=1.0)
        for step_hours, expected in ((1.0, 1.5), (0.25, 0.75)):
            episode = replace(TEST.spec, step_hours=step_hours)
            scenario = replace(TEST, limits=ConstraintSet(plant, spec), spec=episode)
            rule = PriceRule(Setting.of(scenario), limits(0.2, 0.3))
            with self.subTest(step_hours=step_hours):
                self.assertEqual(rule.act(seen(1.0, 0.0, 0.1, previous_kw=0.5), seed=0), expected)

    def test_unsolvable_step_still_gets_a_request(self) -> None:
        self.assertEqual(self.act(50.0, 0.0, 0.4), -50.0)

    def test_values_that_never_arrived(self) -> None:
        self.assertEqual(self.act(None, 0.0, 0.1), 0.0)
        self.assertEqual(self.act(1.0, None, 0.4), 0.0)
        self.assertEqual(self.act(1.0, 3.0, None), 2.0)
        self.assertEqual(self.act(1.0, 0.0, None), 0.0)

    def test_last_received_value_is_used(self) -> None:
        observation = seen(3.0, 0.0, 0.4)
        old = {name: replace(value, current=False) for name, value in
               observation.measurements.items()}  # fmt: skip
        self.assertEqual(self.rule.act(replace(observation, measurements=old), seed=0), -3.0)

    def test_training_period_is_rejected(self) -> None:
        early = TRAINED_UNTIL - timedelta(seconds=1)
        with self.assertRaisesRegex(ValueError, "training"):
            self.act(1.0, 0.0, 0.1, time_utc=early)

    def test_different_limits_give_different_episodes(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "episodes.jsonl"
            results: list[tuple[StepRecord, ...]] = []
            for low, high in ((0.2, 0.3), (-0.01, 0.4)):
                results.append(
                    run_case(
                        TEST,
                        lambda setting, low=low, high=high: PriceRule(setting, limits(low, high)),
                        JsonlEpisodeLog(path),
                    )
                )
        self.assertEqual(
            [records[0].episode.split("/")[1] for records in results],
            ["rule@1_low_0.2_high_0.3", "rule@1_low_-0.01_high_0.4"],
        )
        self.assertNotEqual(results[0][-1].energy_after_kwh, results[1][-1].energy_after_kwh)

    def test_complete_information_needs_no_intervention(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            log = JsonlEpisodeLog(Path(folder) / "episodes.jsonl")
            thresholds = fit_thresholds([TRAIN], low_share=0.25, high_share=0.75)
            records = run_case(TEST, lambda setting: PriceRule(setting, thresholds), log)
        self.assertEqual(len(records), 24)
        self.assertTrue(all(record.event is None for record in records))
        self.assertGreater(max(record.requested_kw for record in records), 0)
        self.assertLess(min(record.requested_kw for record in records), 0)


if __name__ == "__main__":
    unittest.main()
