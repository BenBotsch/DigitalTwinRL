"""Tests for the scenario format and its time stamps."""

import hashlib
import json
import tempfile
import unittest
from datetime import UTC, timedelta
from pathlib import Path
from typing import Any

from digitaltwinrl.adapters.jsonl import parse_object
from digitaltwinrl.bootstrap import load_scenario
from digitaltwinrl.domain.episode import Episode, Scenario

from .scenarios import AUTUMN, CONTENT, FIXTURE, QUARTER, ROOT, SPRING, content, series


class ScenarioTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "scenario.json"

    def load(self, value: Any) -> Scenario:
        text = value if isinstance(value, str) else json.dumps(value)
        self.path.write_text(text, encoding="utf-8")
        return load_scenario(self.path)

    def test_values_reach_the_domain(self) -> None:
        scenario = load_scenario(FIXTURE / "scenario.json")
        spec = scenario.spec
        self.assertEqual(scenario.id, "building-a-doubled-hour-01")
        self.assertEqual((scenario.scenario_seed, scenario.policy_seed), (17, 29))
        self.assertEqual(scenario.limits.plant.battery.max_kw, 4)
        self.assertEqual(scenario.limits.spec.max_export_kw, 1)
        self.assertIsNone(scenario.limits.spec.max_ramp_kw_per_h)
        self.assertEqual(scenario.costs.failure_eur, 10)
        self.assertEqual((spec.initial_kwh, spec.step_hours, len(spec.ticks)), (5, 0.25, 8))
        self.assertEqual(spec.ticks[3].buy_eur_kwh, -0.04)
        self.assertEqual(spec.ticks[5].missing, {"load_kw"})
        self.assertFalse(spec.ticks[6].battery_available)
        self.assertTrue(spec.finite_horizon)

    def test_ramp_limit_reaches_the_domain(self) -> None:
        scenario = self.load(content(limits={**CONTENT["limits"], "max_ramp_kw_per_h": 4}))
        self.assertEqual(scenario.limits.spec.max_ramp_kw_per_h, 4)

    def test_following_values_cut_the_episode_off(self) -> None:
        after = {**CONTENT["ticks"][7], "time": "2026-10-25T03:00:00+01:00"}
        self.assertFalse(self.load(content(following=after)).spec.finite_horizon)
        with self.assertRaisesRegex(ValueError, "following"):
            self.load(content(following={**after, "time": "2026-10-25T03:15:00+01:00"}))

    def test_digest_is_that_of_the_file_and_the_manifest(self) -> None:
        for name in ("scenario.json", "episodes.jsonl"):
            with self.subTest(name=name):
                digest = hashlib.sha256((FIXTURE / name).read_bytes()).hexdigest()
                stem = name.partition(".")[0]
                manifest = ROOT / f"data/manifests/doubled-hour-{stem}.json"
                self.assertEqual(json.loads(manifest.read_text("utf-8"))["sha256"], digest)
        expected = hashlib.sha256((FIXTURE / "scenario.json").read_bytes()).hexdigest()
        self.assertEqual(load_scenario(FIXTURE / "scenario.json").sha256, expected)

    def test_dst_import(self) -> None:
        for times, hours_at_two, steps in ((AUTUMN, 8, 100), (SPRING, 0, 92)):
            with self.subTest(steps=steps):
                self.assertEqual(sum(time.hour == 2 for time in times), hours_at_two)
                scenario = self.load(series(times))
                episode = Episode(scenario.limits, scenario.costs, scenario.spec)
                seen = []
                while not episode.ended:
                    seen.append(episode.observe().time_utc)
                    episode.advance(0.0)
                start = times[0].astimezone(UTC)
                self.assertEqual(seen, [start + QUARTER * number for number in range(steps)])
                self.assertTrue(all(time.utcoffset() == timedelta(0) for time in seen))

    def test_wrong_hours_of_a_clock_change_are_rejected(self) -> None:
        once = [time for time in AUTUMN if not (time.hour == 2 and time.utcoffset() == QUARTER * 4)]
        summer = AUTUMN[0].tzinfo
        twice_the_same = [
            time.replace(tzinfo=summer) if time.hour == 2 else time for time in AUTUMN
        ]
        winter = SPRING[0].tzinfo
        invented = [*SPRING[:8], *(t.astimezone(winter) for t in SPRING[8:12]), *SPRING[8:]]
        for name, times in (("once", once), ("same", twice_the_same), ("invented", invented)):
            with self.subTest(name), self.assertRaisesRegex(ValueError, r"tick \d+.*expected"):
                self.load(series(times))

    def test_ambiguous_or_malformed_time_is_rejected(self) -> None:
        for time in (
            "2026-10-25T02:00:00", "2026-10-25", "2026-10-25 02:00:00+02:00",
            "20261025T020000+0200", "2026-10-25T25:00:00Z", 1761350400, None,
        ):  # fmt: skip
            with self.subTest(time=time):
                ticks = [{**CONTENT["ticks"][0], "time": time}, *CONTENT["ticks"][1:]]
                with self.assertRaisesRegex(ValueError, "RFC 3339"):
                    self.load(content(ticks=ticks))
        with self.assertRaisesRegex(ValueError, "UTC"):
            self.load(content(clock_utc="2026-10-25T02:00:00+02:00"))

    def test_unknown_missing_or_invalid_fields_are_rejected(self) -> None:
        tick = CONTENT["ticks"][0]
        without_following = content()
        del without_following["following"]
        cases: dict[str, Any] = {
            "following": without_following,
            "colour": content(colour="red"),
            "schema_rev": content(schema_rev="scenario@2"),
            "scenario_id": content(scenario_id="Building A/1"),
            "scenario_seed": content(scenario_seed=True),
            "policy_seed": content(policy_seed=-1),
            "max_import_kw": content(limits={**CONTENT["limits"], "max_import_kw": None}),
            "wear_eur_kwh": content(costs={**CONTENT["costs"], "wear_eur_kwh": "0.05"}),
            "initial_kwh": content(battery={**CONTENT["battery"], "initial_kwh": True}),
            "initial energy": content(battery={**CONTENT["battery"], "initial_kwh": 9.5}),
            "load": content(ticks=[{**tick, "load": 1}]),
            "load_kw": content(ticks=[{**tick, "load_kw": "1"}]),
            "grid_available": content(ticks=[{**tick, "grid_available": 1}]),
            "missing": content(ticks=[{**tick, "missing": "load_kw"}]),
            "ticks": content(ticks={}),
            "limits": content(limits=[]),
        }
        for name, value in cases.items():
            with self.subTest(name), self.assertRaisesRegex(ValueError, name):
                self.load(value)

    def test_text_that_is_no_strict_json_is_rejected(self) -> None:
        text = json.dumps(CONTENT)
        for wrong in (
            text.replace('"load_kw": 1.2', '"load_kw": NaN'),
            text.replace('"load_kw": 1.2', '"load_kw": 1.2, "load_kw": 1.3'),
            text[:-1],
            "[]",
        ):
            self.assertNotEqual(wrong, text)
            with self.subTest(wrong[-40:]), self.assertRaises(ValueError):
                self.load(wrong)

    def test_parser_rejects_nan_without_a_check_of_the_field(self) -> None:
        for value in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(value), self.assertRaisesRegex(ValueError, value):
                parse_object(f'{{"note": {value}}}')

    def test_number_outside_the_range_is_rejected(self) -> None:
        text = json.dumps(CONTENT)
        for old, wrong in (
            ('"load_kw": 1.2', "1e999"),
            ('"load_kw": 1.2', "1" + "0" * 400),
            ('"step_hours": 0.25', "1e999"),
            ('"step_hours": 0.25', "1e300"),
        ):
            new = f"{old.partition(' ')[0]} {wrong}"
            with self.subTest(new[:24]), self.assertRaises(ValueError):
                self.load(text.replace(old, new))


if __name__ == "__main__":
    unittest.main()
