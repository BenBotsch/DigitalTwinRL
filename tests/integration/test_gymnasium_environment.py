"""Tests for the environment through the interface of Gymnasium."""

import math
import random
import unittest
import warnings
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import numpy as np
from gymnasium.utils.env_checker import check_env
from gymnasium.wrappers import TimeLimit

from digitaltwinrl.adapters.gymnasium import MEASUREMENT_ORDER, BatteryEnv
from digitaltwinrl.domain.constraints import ConstraintSet, ConstraintSpec
from digitaltwinrl.domain.episode import EpisodeSpec, TickData
from digitaltwinrl.domain.plant import BatterySpec, Plant
from digitaltwinrl.domain.tariff import (
    UNITS,
    CostSpec,
    ForecastSeries,
    ForecastVintage,
    PeakCharge,
)

BATTERY = BatterySpec(1, 9, 4, 0.95, 0.9)
COSTS = CostSpec(wear_eur_kwh=0.05, intervention_eur_kwh=0.2, failure_eur=10.0)
TICK = TickData(load_kw=3.2, pv_kw=0.0, buy_eur_kwh=0.31, sell_eur_kwh=0.08)
LOAD = MEASUREMENT_ORDER.index("load_kw")
HOURS = 0.25


def environment(
    *ticks: TickData,
    following: TickData | None = None,
    initial_kwh: float = 5.0,
    limits: ConstraintSpec | None = None,
    costs: CostSpec = COSTS,
) -> BatteryEnv:
    return BatteryEnv(
        ConstraintSet(Plant(BATTERY), limits or ConstraintSpec(20, 20)),
        costs,
        EpisodeSpec(
            start_utc=datetime(2026, 1, 5, 6, tzinfo=UTC),
            step_hours=HOURS,
            initial_kwh=initial_kwh,
            ticks=ticks,
            following=following,
        ),
    )


def action(value: float) -> np.ndarray:
    return np.array([value], dtype=np.float32)


def bootstrap_target(reward: float, terminated: bool, next_value: float) -> float:
    """Target of the Gymnasium documentation. It ignores `truncated`."""
    return reward + 0.99 * (not terminated) * next_value


def forecast_environment(following: TickData | None = None) -> BatteryEnv:
    """Three steps. The second one has no forecast, and the third one has an older vintage."""
    env = environment(TICK, TICK, TICK, following=following)
    spec = env._spec

    def vintage(tick: int, first: float) -> ForecastVintage:
        return ForecastVintage(
            issued_at=spec.time_of(tick),
            available_at=spec.time_of(tick) + timedelta(minutes=1),
            step_hours=HOURS,
            targets=tuple(
                ForecastSeries(name, unit, (first + row, None, first + row + 0.5))
                for row, (name, unit) in enumerate(UNITS.items())
            ),
            model_hash="a" * 64,
        )

    current = replace(vintage(0, 10.0), available_at=spec.start_utc)
    forecasts = (current, None, vintage(1, 20.0), *([None] if following else []))
    return BatteryEnv(env._limits, COSTS, replace(spec, forecasts=forecasts))


class ForecastTest(unittest.TestCase):
    def test_interface_passes_the_check_of_gymnasium(self) -> None:
        for following in (None, TICK):
            with self.subTest(following=following), warnings.catch_warnings():
                warnings.simplefilter("error")
                warnings.filterwarnings("ignore", message=".*infinity.*")
                check_env(forecast_environment(following), skip_render_check=True)

    def test_missing_forecast_marked(self) -> None:
        env = forecast_environment()
        seen = [env.reset()[0], *(env.step(action(0.0))[0] for _ in range(3))]
        rows = np.arange(4.0)[:, None]
        # Column 0 is always the step of the decision, also for the older vintage at tick 2.
        for tick, values, mask in (
            (0, rows + np.array([10.0, 0.0, 10.5]), [1, 0, 1]),
            (1, np.zeros((4, 3)), [0, 0, 0]),
            (2, np.where([False, True, False], rows + 20.5, 0.0), [0, 1, 0]),
            (3, np.zeros((4, 3)), [0, 0, 0]),
        ):
            with self.subTest(tick=tick):
                expected = np.where(mask, values, 0.0)
                np.testing.assert_array_equal(seen[tick]["forecast"], expected)
                np.testing.assert_array_equal(seen[tick]["forecast_mask"], [mask] * 4)

    def test_observation_without_forecasts_has_no_entry(self) -> None:
        env = environment(TICK)
        self.assertNotIn("forecast", env.reset()[0])
        self.assertNotIn("forecast_mask", env.observation_space.spaces)


class PeakChargeTest(unittest.TestCase):
    def test_peak_of_the_billing_period_is_visible(self) -> None:
        env = environment(TICK, TICK, costs=replace(COSTS, peak_charge=PeakCharge(2.0, 1.0)))
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            warnings.filterwarnings("ignore", message=".*infinity.*")
            check_env(env, skip_render_check=True)
        observation, _ = env.reset()
        self.assertEqual(observation["peak_kw"].tolist(), [1.0])
        observation, reward, _, _, info = env.step(action(0.0))
        self.assertEqual(observation["peak_kw"].tolist(), [3.2])
        self.assertAlmostEqual(info["peak_eur"], 2.0 * 2.2)
        self.assertAlmostEqual(reward, -(info["energy_eur"] + info["peak_eur"]))

    def test_tariff_without_a_charge_has_no_entry(self) -> None:
        env = environment(TICK)
        self.assertNotIn("peak_kw", env.observation_space.spaces)
        self.assertNotIn("peak_kw", env.reset()[0])


class BatteryEnvTest(unittest.TestCase):
    def test_interface_passes_the_check_of_gymnasium(self) -> None:
        for following in (None, TICK):
            with self.subTest(following=following), warnings.catch_warnings():
                warnings.simplefilter("error")
                # Physical units have no natural bound, so the hint about it is expected.
                warnings.filterwarnings("ignore", message=".*infinity.*")
                check_env(environment(*[TICK] * 50, following=following), skip_render_check=True)

    def test_action_scaling(self) -> None:
        for value, power in ((-1.0, -4.0), (0.0, 0.0), (0.25, 1.0), (1.0, 4.0)):
            with self.subTest(value=value):
                env = environment(TICK)
                env.reset()
                info = env.step(action(value))[4]
                self.assertEqual((info["requested_kw"], info["executed_kw"]), (power, power))

    def test_invalid_action_is_rejected_and_not_clipped(self) -> None:
        env = environment(TICK)
        env.reset()
        for value in (action(1.5), action(math.nan), np.zeros(2, np.float32), np.float32(0.0)):
            with self.subTest(value=value), self.assertRaises(ValueError):
                env.step(value)
        self.assertEqual(env.step(action(0.0))[4]["tick"], 0)

    def test_cost_uses_executed_action(self) -> None:
        env = environment(TICK, limits=ConstraintSpec(20, 0))
        env.reset()
        _, reward, _, _, info = env.step(action(-1.0))
        self.assertAlmostEqual(info["executed_kw"], -3.2)
        self.assertEqual(info["limit"], "export_limit")
        self.assertAlmostEqual(info["energy_eur"], 0.0)
        self.assertAlmostEqual(info["wear_eur"], 0.05 * 3.2 * HOURS)
        self.assertAlmostEqual(info["intervention_eur"], 0.2 * 0.8 * HOURS)
        self.assertAlmostEqual(reward, -(0.04 + 0.04))

    def test_negative_price(self) -> None:
        env = environment(replace(TICK, buy_eur_kwh=-0.1))
        env.reset()
        _, reward, _, _, info = env.step(action(0.0))
        self.assertAlmostEqual(info["energy_eur"], -0.08)
        self.assertAlmostEqual(reward, 0.08)

    def test_truncation_vs_termination(self) -> None:
        after = replace(TICK, load_kw=2.0)
        targets = []
        for following, flags in ((None, (True, False)), (after, (False, True))):
            with self.subTest(following=following):
                env = environment(TICK, TICK, following=following)
                first, _ = env.reset()
                self.assertEqual("remaining_hours" in first, following is None)
                self.assertEqual(env.step(action(0.0))[2:4], (False, False))
                last, reward, terminated, truncated, info = env.step(action(0.0))
                self.assertEqual((terminated, truncated), flags)
                self.assertFalse(info["failed"])
                targets.append(bootstrap_target(reward, terminated, next_value=-5.0) - reward)
                if following is None:
                    self.assertEqual(last["remaining_hours"][0], 0.0)
                else:
                    # The bootstrap needs the state that follows and not the last one again.
                    self.assertEqual(last["measurements"][LOAD], 2.0)
                    self.assertEqual(last["mask"][LOAD], 1)
        self.assertAlmostEqual(targets[0], 0.0)
        self.assertAlmostEqual(targets[1], -4.95)

    def test_external_time_limit_of_gymnasium_truncates(self) -> None:
        env = TimeLimit(environment(*[TICK] * 5), max_episode_steps=2)
        env.reset()
        env.step(action(0.0))
        self.assertEqual(env.step(action(0.0))[2:4], (False, True))

    def test_missing_measurement_mask(self) -> None:
        gap = replace(TICK, load_kw=6.0, missing=frozenset({"load_kw"}))
        env = environment(gap, TICK, gap)
        first, _ = env.reset()
        self.assertEqual((first["measurements"][LOAD], first["mask"][LOAD]), (0.0, 0))
        self.assertEqual(first["mask"].sum(), 3)
        second = env.step(action(0.0))[0]
        self.assertEqual((second["measurements"][LOAD], second["mask"][LOAD]), (3.2, 1))
        third = env.step(action(0.0))[0]
        self.assertEqual((third["measurements"][LOAD], third["mask"][LOAD]), (3.2, 0))

    def test_infeasible_step_fails_episode(self) -> None:
        env = environment(
            TICK, replace(TICK, load_kw=10.0), TICK, initial_kwh=1, limits=ConstraintSpec(5, 5)
        )
        env.reset()
        env.step(action(0.0))
        seen, reward, terminated, truncated, info = env.step(action(0.5))
        self.assertEqual((terminated, truncated), (True, False))
        self.assertEqual(reward, -10.0)
        self.assertTrue(info["failed"])
        self.assertEqual(info["failure_time_utc"], "2026-01-05T06:15:00Z")
        self.assertEqual(
            (info["tick"], info["limit"], info["conflict"]), (1, "import_limit", "energy_limit")
        )
        self.assertAlmostEqual(info["violation_kw"], 5.0)
        # No balance is booked for a step that was not executed.
        self.assertFalse({"executed_kw", "grid_kw", "energy_eur"} & info.keys())
        self.assertEqual(seen["energy_kwh"][0], 1.0)
        with self.assertRaisesRegex(RuntimeError, "ended"):
            env.step(action(0.0))

    def test_state_behind_the_limits_is_visible(self) -> None:
        env = environment(TICK, replace(TICK, battery_available=False), TICK)
        first, _ = env.reset()
        self.assertEqual((first["previous_kw"][0], first["has_previous"][0]), (0.0, 0))
        self.assertEqual(first["available"].tolist(), [1, 1])
        second = env.step(action(-0.5))[0]
        self.assertEqual((second["previous_kw"][0], second["has_previous"][0]), (-2.0, 1))
        self.assertEqual(second["available"].tolist(), [0, 1])

    def test_time_is_sine_and_cosine_of_the_day(self) -> None:
        seen, _ = environment(TICK).reset()
        np.testing.assert_allclose(seen["time"], [1.0, 0.0], atol=1e-12)

    def test_reset_is_required_and_starts_again(self) -> None:
        env = environment(TICK, TICK)
        with self.assertRaisesRegex(RuntimeError, "reset"):
            env.step(action(0.0))
        first, _ = env.reset(seed=1)
        env.step(action(1.0))
        again, _ = env.reset(seed=2)
        for name, value in first.items():
            np.testing.assert_array_equal(value, again[name])
        with self.assertRaisesRegex(ValueError, "options"):
            env.reset(options={"initial_kwh": 9})

    def test_balance_reproduced(self) -> None:
        """Recalculate energy and cost of random episodes from data and actions only."""
        rng = random.Random(17)
        for number in range(50):
            ticks = tuple(
                TickData(
                    load_kw=rng.uniform(0, 6), pv_kw=rng.uniform(0, 8),
                    buy_eur_kwh=rng.uniform(-0.2, 0.5), sell_eur_kwh=rng.uniform(-0.2, 0.2),
                    battery_available=rng.random() > 0.05,
                )
                for _ in range(96)
            )  # fmt: skip
            initial = rng.uniform(1, 9)
            env = environment(
                *ticks, initial_kwh=initial, limits=ConstraintSpec(20, 20, max_ramp_kw_per_h=12)
            )
            env.reset()
            energy, cost, total_reward, final = initial, 0.0, 0.0, {}
            for tick in ticks:
                requested = rng.uniform(-1, 1)
                final, reward, _, _, info = env.step(action(requested))
                power = info["executed_kw"]
                energy += HOURS * (0.95 * power if power > 0 else power / 0.9)
                grid = tick.load_kw - tick.pv_kw + power
                cost += HOURS * grid * (tick.buy_eur_kwh if grid > 0 else tick.sell_eur_kwh)
                cost += HOURS * 0.05 * abs(power)
                cost += HOURS * 0.2 * abs(power - 4 * float(np.float32(requested)))
                total_reward += reward
            with self.subTest(episode=number):
                self.assertAlmostEqual(final["energy_kwh"][0], energy, 9)
                self.assertAlmostEqual(-total_reward, cost, 9)
                self.assertTrue(1 - 1e-9 <= energy <= 9 + 1e-9)


if __name__ == "__main__":
    unittest.main()
