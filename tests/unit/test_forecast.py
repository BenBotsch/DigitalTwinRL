"""Tests for forecast vintages, their way to a strategy and the simulated forecast."""

import tempfile
import unittest
from collections.abc import Callable
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta, timezone
from math import inf, nan
from pathlib import Path
from statistics import fmean, pstdev

from digitaltwinrl.adapters.jsonl import JsonlEpisodeLog
from digitaltwinrl.adapters.synthetic import SyntheticForecast
from digitaltwinrl.application import (
    InvalidComparisonError,
    ReplayError,
    compare_costs,
    replay,
    run_case,
    with_forecasts,
)
from digitaltwinrl.bootstrap import load_scenario
from digitaltwinrl.domain.controller import IdleController
from digitaltwinrl.domain.episode import (
    MEASUREMENTS,
    Episode,
    EpisodeSpec,
    Observation,
    Scenario,
    TerminalRule,
    TickData,
)
from digitaltwinrl.domain.tariff import UNITS, ForecastSeries, ForecastVintage

from .scenarios import ROOT, RandomController

DAY = load_scenario(ROOT / "data/fixtures/reference-days/test.json")
START = datetime(2026, 1, 5, tzinfo=UTC)
HOUR = timedelta(hours=1)
MODEL = "a" * 64


def vintage(
    issued_at: datetime = START,
    available_at: datetime | None = None,
    steps: int = 3,
    **values: object,
) -> ForecastVintage:
    """Return a vintage in which each value is the number of its step, unless it is given."""
    return ForecastVintage(
        issued_at=issued_at,
        available_at=available_at or issued_at,
        step_hours=1.0,
        targets=tuple(
            ForecastSeries(name, unit, values.get(name, tuple(map(float, range(steps)))))  # type: ignore[arg-type]
            for name, unit in UNITS.items()
        ),
        model_hash=MODEL,
    )


def scenario(steps: int = 4, following: bool = False, **changes: object) -> Scenario:
    """Return hourly steps in which every value is different."""
    ticks = tuple(
        TickData(load_kw=1.0 + n, pv_kw=0.5 * n, buy_eur_kwh=0.1 - 0.05 * n, sell_eur_kwh=-0.01 * n)
        for n in range(steps + following)
    )
    spec = EpisodeSpec(
        start_utc=START,
        step_hours=1.0,
        initial_kwh=5.0,
        ticks=ticks[:steps],
        following=ticks[steps] if following else None,
    )
    return replace(DAY, spec=spec, **changes)  # type: ignore[arg-type]


class Port:
    """Forecast port that gives what a function returns and notes every question."""

    def __init__(self, answer: Callable[[datetime], ForecastVintage | None]) -> None:
        self.answer = answer
        self.asked: list[datetime] = []

    def predict(self, decision_utc: datetime) -> ForecastVintage | None:
        self.asked.append(decision_utc)
        return self.answer(decision_utc)


class VintageTest(unittest.TestCase):
    def test_window_starts_at_the_decision(self) -> None:
        current = vintage()
        self.assertEqual(current.horizon_steps, 3)
        self.assertEqual(current.window(START)["load_kw"], (0.0, 1.0, 2.0))
        self.assertEqual(tuple(current.window(START)), MEASUREMENTS)

    def test_window_of_an_older_vintage_marks_its_end(self) -> None:
        self.assertEqual(vintage().window(START + HOUR)["load_kw"], (1.0, 2.0, None))
        self.assertEqual(vintage().window(START + 9 * HOUR)["load_kw"], (None,) * 3)

    def test_window_rejects_a_time_that_does_not_fit(self) -> None:
        for time in (START - HOUR, START + HOUR / 2):
            with self.subTest(time=time), self.assertRaises(ValueError):
                vintage().window(time)

    def test_window_with_a_step_that_is_no_binary_number(self) -> None:
        # Rounding to microseconds moves some of these times by one.
        times = [START + timedelta(hours=number * (1 / 7)) for number in range(20)]
        for first, issued in enumerate(times):
            third = replace(vintage(issued, steps=20), step_hours=1 / 7)
            for number, time in enumerate(times[first:]):
                self.assertEqual(third.window(time)["load_kw"][0], float(number))

    def test_invalid_vintages_are_rejected(self) -> None:
        good = vintage()
        load, *others = good.targets
        local = START.astimezone(timezone(timedelta(hours=1)))
        for name, changes in {
            "available before issue": {"available_at": START - HOUR},
            "issue not in UTC": {"issued_at": local},
            "availability not in UTC": {"available_at": local},
            "no time zone": {"issued_at": START.replace(tzinfo=None)},
            "step": {"step_hours": 0.0},
            "infinite step": {"step_hours": inf},
            "target missing": {"targets": tuple(others)},
            "order": {"targets": (*others, load)},
            "unit": {"targets": (replace(load, unit="W"), *others)},
            "length": {"targets": (replace(load, values=(1.0,)), *others)},
            "no step": {"targets": tuple(replace(entry, values=()) for entry in good.targets)},
            "hash": {"model_hash": "noisy"},
            "short hash": {"model_hash": "abc"},
            "upper case": {"model_hash": "A" * 64},
        }.items():
            with self.subTest(name), self.assertRaises(ValueError):
                replace(good, **changes)  # type: ignore[arg-type]

    def test_invalid_values_are_rejected(self) -> None:
        for name in UNITS:
            for value in (nan, inf):
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    vintage(**{name: (0.0, value, 0.0)})
        for name in ("load_kw", "pv_kw"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                vintage(**{name: (0.0, -0.1, 0.0)})

    def test_vintage_cannot_be_changed(self) -> None:
        with self.assertRaises(FrozenInstanceError):
            vintage().targets[0].values = ()  # type: ignore[misc]
        self.assertIsInstance(hash(vintage()), int)


class ReleaseTest(unittest.TestCase):
    def test_future_vintage_rejected(self) -> None:
        for delay in (timedelta(microseconds=1), HOUR):
            port = Port(lambda now, delay=delay: vintage(now, now + delay))
            with self.subTest(delay=delay), self.assertRaisesRegex(ValueError, "tick 0"):
                with_forecasts(scenario(), port)

    def test_future_vintage_rejected_at_every_tick(self) -> None:
        for late in range(5):
            port = Port(
                lambda now, late=late: vintage(now, now + HOUR * (now == START + late * HOUR))
            )
            with self.subTest(late=late), self.assertRaisesRegex(ValueError, f"tick {late}"):
                with_forecasts(scenario(following=True), port)

    def test_missing_forecast_marked(self) -> None:
        port = Port(lambda now: None if now == START + HOUR else vintage(now))
        case = with_forecasts(scenario(), port)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "episodes.jsonl"
            records = run_case(case, lambda setting: RandomController(), JsonlEpisodeLog(path))
            lines = path.read_text(encoding="utf-8").splitlines()
        seen = [record.observation.forecast for record in records]
        # The vintage of tick 0 would still cover tick 1, but nobody fills the gap with it.
        self.assertEqual([entry is None for entry in seen], [False, True, False, False])
        self.assertIn('"forecast":null', lines[1])

    def test_missing_values_stay_marked(self) -> None:
        gap = (0.0, None, 0.0)
        case = with_forecasts(scenario(), Port(lambda now: vintage(now, pv_kw=gap)))
        seen = Episode(case.limits, case.costs, case.spec).observe().forecast
        assert seen is not None
        self.assertEqual(seen.window(START)["pv_kw"], gap)

    def test_older_vintage_is_accepted(self) -> None:
        port = Port(lambda now: vintage(now - HOUR, now) if now > START else None)
        case = with_forecasts(scenario(), port)
        self.assertEqual([entry is None for entry in case.spec.forecasts], [True, *[False] * 3])

    def test_port_is_asked_once_per_decision_time(self) -> None:
        for following, count in ((False, 4), (True, 5)):
            port = Port(vintage)
            with_forecasts(scenario(following=following), port)
            with self.subTest(following=following):
                self.assertEqual(port.asked, [START + n * HOUR for n in range(count)])

    def test_unsuitable_vintages_are_rejected(self) -> None:
        for name, answer in {
            "no vintage at all": lambda now: None,
            "step length": lambda now: replace(vintage(now), step_hours=0.5),
            "other grid": lambda now: vintage(now - HOUR / 2, now),
            "changing horizon": lambda now: vintage(now, steps=3 + (now > START)),
            "changing model": lambda now: replace(
                vintage(now), model_hash=("a" if now == START else "b") * 64
            ),
        }.items():
            with self.subTest(name), self.assertRaises(ValueError):
                with_forecasts(scenario(), Port(answer))

    def test_wrong_number_of_vintages_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            replace(scenario().spec, forecasts=(vintage(),))

    def test_final_observation(self) -> None:
        for following in (False, True):
            case = with_forecasts(scenario(following=following), Port(vintage))
            episode = Episode(case.limits, case.costs, case.spec)
            while not episode.ended:
                episode.advance(0.0)
            forecast = episode.observe().forecast
            with self.subTest(following=following):
                self.assertEqual(forecast, vintage(START + 4 * HOUR) if following else None)


class RunTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.log = JsonlEpisodeLog(Path(folder.name) / "episodes.jsonl")

    def case(self, error: float = 0.2) -> Scenario:
        return with_forecasts(DAY, SyntheticForecast(DAY, error=error, horizon_steps=6))

    def test_every_strategy_gets_the_same_vintages(self) -> None:
        case = self.case()
        first = run_case(case, lambda setting: RandomController(), self.log)
        second = run_case(replace(case, policy_seed=case.policy_seed + 1), IdleController, self.log)
        self.assertNotEqual(first[0].requested_kw, second[0].requested_kw)
        self.assertEqual(
            [row.observation.forecast for row in first],
            [row.observation.forecast for row in second],
        )
        self.assertEqual(tuple(row.observation.forecast for row in first), case.spec.forecasts)

    def test_log_keeps_the_vintages(self) -> None:
        case = self.case()
        records = run_case(case, IdleController, self.log)
        self.assertEqual(self.log.read(records[0].episode), records)
        self.assertEqual(replay(case, records).tick, len(records))

    def test_name_contains_the_forecast_model(self) -> None:
        names = set()
        for case in (DAY, self.case(0.1), self.case(0.2)):
            names.add(run_case(case, IdleController, self.log)[0].episode)
        self.assertEqual(len(names), 3)
        plain = f"{DAY.id}/idle@1/s{DAY.scenario_seed}/p{DAY.policy_seed}"
        self.assertIn(plain, names)
        self.assertTrue(all(name == plain or name.startswith(f"{plain}/f") for name in names))

    def test_replay_rejects_another_forecast(self) -> None:
        records = run_case(self.case(0.1), IdleController, self.log)
        for other in (DAY, self.case(0.2)):
            with self.subTest(other=other.spec.forecast_model), self.assertRaises(ReplayError):
                replay(other, records)

    def test_comparison_needs_the_same_forecast(self) -> None:
        rule = TerminalRule(target_kwh=5.0, tolerance_kwh=1e-6)
        plain = run_case(DAY, IdleController, self.log)
        first, second = (run_case(self.case(e), IdleController, self.log) for e in (0.1, 0.2))
        self.assertEqual(len(compare_costs(rule, [first], [first])), 1)
        for other in (plain, second):
            with self.assertRaisesRegex(InvalidComparisonError, "forecast"):
                compare_costs(rule, [first], [other])


class SyntheticForecastTest(unittest.TestCase):
    def predict(self, case: Scenario, error: float, tick: int = 0, steps: int = 4):
        port = SyntheticForecast(case, error=error, horizon_steps=steps)
        time = case.spec.start_utc + timedelta(hours=tick * case.spec.step_hours)
        return port.predict(time).window(time)

    def test_negative_price_not_clipped(self) -> None:
        true = self.predict(scenario(), 0.0)
        self.assertEqual(true["buy_eur_kwh"], (0.1, 0.05, 0.0, 0.1 - 0.05 * 3))
        self.assertLess(true["buy_eur_kwh"][3], 0)
        self.assertEqual(true["sell_eur_kwh"], (0.0, -0.01, -0.02, -0.03))
        # An error may change the sign in both directions.
        values = [
            self.predict(scenario(scenario_seed=seed), 5.0)["buy_eur_kwh"] for seed in range(40)
        ]
        self.assertTrue(any(row[0] < 0 for row in values))
        self.assertTrue(any(row[3] > 0 for row in values))

    def test_zero_error_gives_the_true_values(self) -> None:
        case = scenario()
        for tick in range(4):
            seen = self.predict(case, 0.0, tick)
            for name in MEASUREMENTS:
                true = [getattr(row, name) for row in case.spec.ticks[tick:]]
                self.assertEqual(seen[name], (*true, *[None] * tick))

    def test_steps_without_data_are_marked(self) -> None:
        self.assertEqual(self.predict(scenario(2), 0.3)["load_kw"][2:], (None, None))
        self.assertNotIn(None, self.predict(scenario(2, following=True), 0.3)["load_kw"][:3])

    def test_same_seed_gives_the_same_forecast(self) -> None:
        first = self.predict(scenario(), 0.3)
        self.assertEqual(first, self.predict(scenario(policy_seed=99), 0.3))
        self.assertNotEqual(first, self.predict(scenario(scenario_seed=99), 0.3))

    def test_forecast_does_not_depend_on_the_horizon(self) -> None:
        self.assertEqual(
            self.predict(scenario(), 0.3, steps=2)["load_kw"],
            self.predict(scenario(), 0.3, steps=4)["load_kw"][:2],
        )

    def test_current_step_has_an_error(self) -> None:
        # Otherwise the forecast would replace a measurement that is missing.
        seen = self.predict(scenario(), 0.3, 1)
        for name in MEASUREMENTS:
            self.assertNotEqual(seen[name][0], getattr(scenario().spec.ticks[1], name))

    def test_error_grows_with_the_level(self) -> None:
        true, small, large = (self.predict(scenario(), e)["buy_eur_kwh"] for e in (0, 0.1, 0.2))
        for base, one, two in zip(true, small, large, strict=True):
            self.assertAlmostEqual(two - base, 2 * (one - base), places=12)

    def test_prices_share_their_error(self) -> None:
        # A feed-in price below the purchase price must not look like a chance for arbitrage.
        ticks = tuple(
            TickData(load_kw=1, pv_kw=0, buy_eur_kwh=0.1 * n + 0.2, sell_eur_kwh=0.1 * n)
            for n in range(4)
        )
        case = scenario()
        case = replace(case, spec=replace(case.spec, ticks=ticks))
        seen = self.predict(case, 2.0)
        for buy, sell in zip(seen["buy_eur_kwh"], seen["sell_eur_kwh"], strict=True):
            self.assertAlmostEqual(buy - sell, 0.2, places=12)

    def test_constant_price_and_dark_hours_are_exact(self) -> None:
        tick = TickData(load_kw=1, pv_kw=0, buy_eur_kwh=0.3, sell_eur_kwh=0.08)
        case = scenario()
        seen = self.predict(replace(case, spec=replace(case.spec, ticks=(tick,) * 4)), 5.0)
        self.assertEqual(seen["pv_kw"], (0.0,) * 4)
        self.assertEqual(seen["buy_eur_kwh"], (0.3,) * 4)
        self.assertNotEqual(seen["load_kw"], (1.0,) * 4)

    def test_size_of_the_error(self) -> None:
        """After 24 hours the standard deviation is the level, after 6 hours half of it."""
        steps = 6000
        ticks = tuple(
            TickData(load_kw=2, pv_kw=2, buy_eur_kwh=n % 2, sell_eur_kwh=0) for n in range(steps)
        )
        case = scenario()
        case = replace(case, spec=replace(case.spec, ticks=ticks))
        port = SyntheticForecast(case, error=0.2, horizon_steps=24)
        errors: dict[tuple[int, str], list[float]] = {}
        for tick in range(0, steps - 24, 3):
            time = START + tick * HOUR
            seen = port.predict(time).window(time)
            for lead in (24, 6):
                # The prices 0 and 1 have a standard deviation of 0.5.
                for name, scale in (("load_kw", 2), ("pv_kw", 2), ("buy_eur_kwh", 0.5)):
                    value = seen[name][lead - 1]
                    assert value is not None
                    true = getattr(ticks[tick + lead - 1], name)
                    errors.setdefault((lead, name), []).append((value - true) / scale)
        self.assertEqual(len(errors), 6)
        for (lead, name), found in errors.items():
            expected = {24: 0.2, 6: 0.1}[lead]
            with self.subTest(lead=lead, name=name):
                self.assertAlmostEqual(pstdev(found), expected, delta=0.15 * expected)
                self.assertAlmostEqual(fmean(found), 0, delta=0.25 * expected)

    def test_power_is_never_negative(self) -> None:
        for seed in range(30):
            seen = self.predict(scenario(scenario_seed=seed), 20.0)
            self.assertGreaterEqual(min(seen["load_kw"] + seen["pv_kw"]), 0)

    def test_model_hash_names_every_setting(self) -> None:
        def model(case: Scenario, error: float, steps: int) -> str:
            port = SyntheticForecast(case, error=error, horizon_steps=steps)
            return port.predict(START).model_hash

        case = scenario()
        hashes = {
            model(case, 0.1, 4), model(case, 0.2, 4), model(case, 0.1, 5),
            model(replace(case, scenario_seed=99), 0.1, 4),
        }  # fmt: skip
        self.assertEqual(len(hashes), 4)
        self.assertEqual(model(case, 0, 4), model(case, 0.0, 4))

    def test_invalid_settings_are_rejected(self) -> None:
        for error, steps in ((-0.1, 4), (nan, 4), (inf, 4), (0.1, 0)):
            with self.subTest(error=error, steps=steps), self.assertRaises(ValueError):
                SyntheticForecast(scenario(), error=error, horizon_steps=steps)

    def test_time_outside_the_episode_is_rejected(self) -> None:
        port = SyntheticForecast(scenario(), error=0.1, horizon_steps=4)
        for time in (START - HOUR, START + HOUR / 2, START + 4 * HOUR):
            with self.subTest(time=time), self.assertRaises(ValueError):
                port.predict(time)

    def test_strategy_gets_only_the_vintage(self) -> None:
        case = with_forecasts(DAY, SyntheticForecast(DAY, error=0.2, horizon_steps=6))
        seen: Observation = Episode(case.limits, case.costs, case.spec).observe()
        self.assertIs(type(seen.forecast), ForecastVintage)


if __name__ == "__main__":
    unittest.main()
