"""Tests for the course of one episode, without any library for learning."""

import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone

from digitaltwinrl.domain.constraints import ConstraintSet, ConstraintSpec, InfeasibleStepError
from digitaltwinrl.domain.episode import Episode, EpisodeSpec, Measurement, TickData
from digitaltwinrl.domain.plant import BatterySpec, Plant
from digitaltwinrl.domain.tariff import CostSpec

START = datetime(2026, 1, 5, tzinfo=UTC)
COSTS = CostSpec(wear_eur_kwh=0.05, intervention_eur_kwh=0.2, failure_eur=10.0)
TICK = TickData(load_kw=3.2, pv_kw=0.0, buy_eur_kwh=0.31, sell_eur_kwh=0.08)


def episode(*ticks: TickData, following: TickData | None = None, **values: float) -> Episode:
    limits = ConstraintSet(
        Plant(BatterySpec(1, 9, 4, 0.95, 0.95)), ConstraintSpec(values.pop("max_import_kw", 8), 5)
    )
    spec = EpisodeSpec(
        start_utc=START,
        step_hours=0.25,
        initial_kwh=values.pop("initial_kwh", 5.0),
        ticks=ticks,
        following=following,
    )
    return Episode(limits, COSTS, spec)


class EpisodeTest(unittest.TestCase):
    def test_worked_step_keeps_the_original_request(self) -> None:
        current = episode(TICK)
        result = current.advance(-5.0)
        self.assertEqual((result.requested_kw, result.step.executed_kw), (-5.0, -4.0))
        self.assertAlmostEqual(result.step.energy_after_kwh, 3.94737, 5)
        self.assertAlmostEqual(result.cost.energy_eur, -0.016)
        self.assertAlmostEqual(result.cost.intervention_eur, 0.05)
        self.assertEqual(current.energy_kwh, result.step.energy_after_kwh)

    def test_missing_measurement_is_marked_and_the_last_one_is_kept(self) -> None:
        gap = replace(TICK, load_kw=6.0, missing=frozenset({"load_kw"}))
        current = episode(TICK, gap, replace(TICK, load_kw=1.0))
        self.assertEqual(current.observe().measurements["load_kw"], Measurement(3.2, True))
        current.advance(0.0)
        seen = current.observe().measurements
        self.assertEqual(seen["load_kw"], Measurement(3.2, False))
        self.assertEqual(seen["pv_kw"], Measurement(0.0, True))
        # The simulated system continues with the true load.
        self.assertEqual(current.advance(0.0).step.grid_kw, 6.0)
        self.assertEqual(current.observe().measurements["load_kw"], Measurement(1.0, True))

    def test_measurement_that_never_existed_has_no_value(self) -> None:
        current = episode(replace(TICK, missing=frozenset({"buy_eur_kwh"})))
        self.assertEqual(current.observe().measurements["buy_eur_kwh"], Measurement(None, False))

    def test_remaining_time_exists_only_for_a_finite_horizon(self) -> None:
        finite, continuing = episode(TICK, TICK), episode(TICK, TICK, following=TICK)
        self.assertEqual(finite.observe().remaining_hours, 0.5)
        finite.advance(0.0)
        self.assertEqual(finite.observe().remaining_hours, 0.25)
        self.assertIsNone(continuing.observe().remaining_hours)

    def test_observation_after_the_last_step(self) -> None:
        for following, expected in (
            (None, Measurement(3.2, False)),
            (replace(TICK, load_kw=2.0), Measurement(2.0, True)),
        ):
            with self.subTest(following=following):
                current = episode(TICK, following=following)
                current.advance(0.0)
                self.assertTrue(current.ended)
                self.assertEqual(current.observe().measurements["load_kw"], expected)

    def test_time_advances_by_the_step(self) -> None:
        current = episode(TICK, TICK)
        current.advance(0.0)
        self.assertEqual(current.observe().time_utc, START + timedelta(minutes=15))

    def test_infeasible_step_fails_episode(self) -> None:
        current = episode(TICK, replace(TICK, load_kw=10.0), TICK, initial_kwh=1, max_import_kw=5)
        current.advance(0.0)
        with self.assertRaises(InfeasibleStepError):
            current.advance(1.0)
        assert current.failure is not None
        self.assertEqual(current.failure.time_utc, START + timedelta(minutes=15))
        self.assertEqual(current.failure.event.tick, 1)
        self.assertEqual(current.failure.event.cause, "import_limit")
        self.assertTrue(current.ended)
        self.assertEqual((current.tick, current.energy_kwh), (1, 1))

    def test_no_step_after_the_end(self) -> None:
        current = episode(TICK)
        current.advance(0.0)
        with self.assertRaisesRegex(RuntimeError, "ended"):
            current.advance(0.0)

    def test_invalid_request_changes_nothing(self) -> None:
        current = episode(TICK)
        with self.assertRaises(ValueError):
            current.advance(float("nan"))
        self.assertEqual((current.tick, current.energy_kwh, current.ended), (0, 5.0, False))

    def test_ramp_limit_uses_the_executed_power(self) -> None:
        plant = Plant(BatterySpec(1, 9, 4, 0.95, 0.95))
        limits = ConstraintSet(plant, ConstraintSpec(20, 20, max_ramp_kw_per_h=4))
        spec = EpisodeSpec(start_utc=START, step_hours=0.25, initial_kwh=5.0, ticks=(TICK,) * 3)
        current = Episode(limits, COSTS, spec)
        self.assertEqual(current.advance(0.5).step.executed_kw, 0.5)
        self.assertEqual(current.advance(4.0).step.executed_kw, 1.5)
        # The previous request of 4 kW would permit 4 kW here.
        self.assertEqual(current.advance(4.0).step.executed_kw, 2.5)

    def test_observation_contains_the_state_behind_the_limits(self) -> None:
        current = episode(TICK, replace(TICK, battery_available=False, grid_available=False))
        first = current.observe()
        self.assertEqual(
            (first.previous_kw, first.battery_available, first.grid_available), (None, True, True)
        )
        current.advance(-5.0)
        second = current.observe()
        self.assertEqual(
            (second.previous_kw, second.battery_available, second.grid_available),
            (-4.0, False, False),
        )

    def test_outages_reach_the_limits(self) -> None:
        current = episode(
            replace(TICK, battery_available=False), replace(TICK, grid_available=False)
        )
        first, second = current.advance(2.0), current.advance(2.0)
        assert first.event is not None and second.event is not None
        self.assertEqual((first.step.executed_kw, first.event.cause), (0.0, "battery_outage"))
        self.assertEqual((second.step.executed_kw, second.event.cause), (-3.2, "grid_outage"))
        self.assertEqual(second.step.grid_kw, 0.0)


class ValidationTest(unittest.TestCase):
    def test_invalid_tick_data_is_rejected(self) -> None:
        for change in (
            {"load_kw": float("nan")},
            {"load_kw": -1.0},
            {"pv_kw": -1.0},
            {"buy_eur_kwh": float("inf")},
            {"missing": frozenset({"load"})},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(TICK, **change)

    def test_invalid_episode_is_rejected(self) -> None:
        spec = EpisodeSpec(start_utc=START, step_hours=0.25, initial_kwh=5.0, ticks=(TICK,))
        for change in (
            {"start_utc": datetime(2026, 1, 5)},
            {"start_utc": START.astimezone(timezone(timedelta(hours=1)))},
            {"step_hours": 0.0},
            {"step_hours": float("nan")},
            {"ticks": ()},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(spec, **change)

    def test_initial_energy_outside_the_battery_is_rejected(self) -> None:
        for energy in (0.5, 9.5, float("nan")):
            with self.subTest(energy=energy), self.assertRaises(ValueError):
                episode(TICK, initial_kwh=energy)


if __name__ == "__main__":
    unittest.main()
