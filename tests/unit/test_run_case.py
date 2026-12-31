"""Tests for the run, the restart and the replay of one scenario."""

import json
import tempfile
import unittest
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from typing import Any

from digitaltwinrl.adapters.jsonl import JsonlEpisodeLog
from digitaltwinrl.application import ReplayError, replay, run_case
from digitaltwinrl.bootstrap import load_scenario
from digitaltwinrl.domain.episode import Scenario, StepRecord

from .scenarios import CONTENT, FIXTURE, RandomPolicy, content


class RunCaseTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.path = self.folder / "episodes.jsonl"
        self.scenario = load_scenario(FIXTURE / "scenario.json")

    def load(self, value: dict[str, Any]) -> Scenario:
        path = self.folder / "scenario.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return load_scenario(path)

    def run_new(self, scenario: Scenario, name: str) -> tuple[StepRecord, ...]:
        log = JsonlEpisodeLog(self.folder / f"{name}.jsonl")
        return run_case(scenario, RandomPolicy(), log, strategy="random@1")

    def test_deterministic_reset(self) -> None:
        first = self.run_new(self.scenario, "first")
        self.assertEqual(len(first), 8)
        self.assertEqual(first, self.run_new(self.scenario, "second"))
        self.assertEqual(
            (self.folder / "first.jsonl").read_bytes(), (self.folder / "second.jsonl").read_bytes()
        )

    def test_seeds_are_separate(self) -> None:
        def requests(records: tuple[StepRecord, ...]) -> list[float]:
            return [record.requested_kw for record in records]

        first = self.run_new(self.scenario, "first")
        policy = self.run_new(replace(self.scenario, policy_seed=30), "policy")
        scenario = self.run_new(replace(self.scenario, scenario_seed=18), "scenario")
        self.assertNotEqual(requests(first), requests(policy))
        self.assertEqual(requests(first), requests(scenario))
        self.assertEqual(len({records[0].episode for records in (first, policy, scenario)}), 3)
        self.assertEqual(len(set(requests(first))), 8)

    def test_restart(self) -> None:
        complete = self.run_new(self.scenario, "complete")
        for stop_at in range(8):
            with self.subTest(stop_at=stop_at):
                path = self.folder / f"stop-{stop_at}.jsonl"
                with self.assertRaises(KeyboardInterrupt):
                    run_case(
                        self.scenario, RandomPolicy(stop_at), JsonlEpisodeLog(path),
                        strategy="random@1",
                    )  # fmt: skip
                self.assertEqual(path.read_bytes().count(b"\n") if stop_at else 0, stop_at)
                policy = RandomPolicy()
                result = run_case(self.scenario, policy, JsonlEpisodeLog(path), strategy="random@1")
                self.assertEqual(result, complete)
                self.assertEqual(policy.ticks, list(range(stop_at, 8)))
                self.assertEqual(path.read_bytes(), (self.folder / "complete.jsonl").read_bytes())

    def test_one_execution_per_tick(self) -> None:
        policy, log = RandomPolicy(), JsonlEpisodeLog(self.path)
        records = run_case(self.scenario, policy, log, strategy="random@1")
        self.assertEqual([record.tick for record in records], list(range(8)))
        self.assertEqual(policy.ticks, list(range(8)))
        content_before = self.path.read_bytes()
        again = run_case(self.scenario, policy, JsonlEpisodeLog(self.path), strategy="random@1")
        self.assertEqual(again, records)
        self.assertEqual(policy.ticks, list(range(8)))
        self.assertEqual(self.path.read_bytes(), content_before)

    def test_record_contains_the_whole_step(self) -> None:
        records = self.run_new(self.scenario, "run")
        for before, after in pairwise(records):
            self.assertEqual(before.energy_after_kwh, after.energy_before_kwh)
            self.assertEqual(after.observation.previous_kw, before.executed_kw)
        for record in records:
            assert record.cost is not None
            self.assertEqual(record.reward_eur, -record.cost.total_eur)
            self.assertEqual(record.scenario_sha256, self.scenario.sha256)
            self.assertEqual(record.observation.tick, record.tick)
        outage = records[6]
        self.assertEqual(outage.executed_kw, 0.0)
        self.assertNotEqual(outage.requested_kw, 0.0)
        assert outage.event is not None
        self.assertEqual(outage.event.cause, "battery_outage")

    def test_energy_cost_follows_from_a_single_record(self) -> None:
        for record in self.run_new(self.scenario, "run"):
            prices = record.observation.measurements
            assert record.grid_kw is not None and record.cost is not None
            price = prices["buy_eur_kwh" if record.grid_kw > 0 else "sell_eur_kwh"].value
            assert price is not None
            self.assertEqual(record.step_hours, 0.25)
            self.assertAlmostEqual(
                record.step_hours * record.grid_kw * price, record.cost.energy_eur, 12
            )

    def test_failed_episode_is_recorded_once_and_replayed(self) -> None:
        ticks = [dict(tick) for tick in CONTENT["ticks"]]
        ticks[2]["load_kw"] = 50
        scenario = self.load(content(ticks=ticks))
        records = self.run_new(scenario, "run")
        self.assertEqual(len(records), 3)
        last = records[-1]
        self.assertEqual((last.executed_kw, last.grid_kw, last.cost), (None, None, None))
        self.assertIsNone(last.energy_after_kwh)
        self.assertEqual(last.reward_eur, -10)
        assert last.event is not None
        self.assertTrue(last.event.infeasible)
        self.assertEqual(self.run_new(scenario, "run"), records)
        self.assertIsNotNone(replay(scenario, records).failure)

    def test_stored_fixture_is_replayed(self) -> None:
        log = JsonlEpisodeLog(FIXTURE / "episodes.jsonl")
        name = "building-a-doubled-hour-01/random@1/s17/p29"
        records = log.read(name)
        self.assertEqual(len(records), 8)
        episode = replay(self.scenario, records)
        self.assertTrue(episode.ended)
        self.assertEqual(episode.energy_kwh, records[-1].energy_after_kwh)
        self.assertEqual(records, self.run_new(self.scenario, "again"))

    def test_changed_record_is_noticed(self) -> None:
        records = self.run_new(self.scenario, "run")
        assert records[3].cost is not None
        seen = records[3].observation
        for change in (
            {"requested_kw": records[3].requested_kw / 2},
            {"energy_after_kwh": 5.0},
            {"reward_eur": 1.0},
            {"episode": "other"},
            {"observation": replace(seen, energy_kwh=seen.energy_kwh + 1e-9)},
            {"cost": replace(records[3].cost, wear_eur=0.0)},
        ):
            with self.subTest(change=change):
                changed = [*records[:3], replace(records[3], **change), *records[4:]]
                with self.assertRaisesRegex(ReplayError, "tick 3"):
                    replay(self.scenario, changed)

    def test_records_that_do_not_fit_the_scenario_are_rejected(self) -> None:
        records = self.run_new(self.scenario, "run")
        for name, wrong in {
            "gap": [*records[:3], *records[4:]],
            "twice": [*records[:3], records[2]],
            "too long": [*records, replace(records[-1], tick=8)],
        }.items():
            with self.subTest(name), self.assertRaises(ReplayError):
                replay(self.scenario, wrong)

    def test_changed_scenario_does_not_continue_an_old_episode(self) -> None:
        with self.assertRaises(KeyboardInterrupt):
            run_case(
                self.scenario, RandomPolicy(3), JsonlEpisodeLog(self.path), strategy="random@1"
            )
        ticks = [dict(tick) for tick in CONTENT["ticks"]]
        ticks[7]["load_kw"] = 2  # The recorded ticks do not contain this difference.
        policy = RandomPolicy()
        with self.assertRaisesRegex(ReplayError, "tick 0"):
            run_case(
                self.load(content(ticks=ticks)), policy, JsonlEpisodeLog(self.path),
                strategy="random@1",
            )  # fmt: skip
        self.assertEqual(policy.ticks, [])

    def test_invalid_request_is_not_recorded(self) -> None:
        log = JsonlEpisodeLog(self.path)
        with self.assertRaises(ValueError):
            run_case(self.scenario, lambda seen, seed: float("nan"), log, strategy="nan@1")
        self.assertFalse(self.path.exists())

    def test_invalid_strategy_name_is_rejected(self) -> None:
        for name in ("", "a/b", "A", "a b"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "strategy"):
                run_case(self.scenario, RandomPolicy(), JsonlEpisodeLog(self.path), strategy=name)


class JsonlEpisodeLogTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "episodes.jsonl"
        scenario = load_scenario(FIXTURE / "scenario.json")
        self.records = run_case(
            scenario, RandomPolicy(), JsonlEpisodeLog(self.path), strategy="random@1"
        )
        self.name = self.records[0].episode
        self.lines = self.path.read_bytes().splitlines(keepends=True)

    def test_stored_values_are_exact(self) -> None:
        self.assertEqual(JsonlEpisodeLog(self.path).read(self.name), self.records)

    def test_money_is_decimal_and_time_is_utc(self) -> None:
        row = json.loads(self.lines[0])
        self.assertEqual(float(row["reward_eur"]), self.records[0].reward_eur)
        self.assertIsInstance(row["reward_eur"], str)
        self.assertTrue(all(isinstance(value, str) for value in row["cost"].values()))
        self.assertEqual(row["observation"]["time_utc"], "2026-10-25T00:00:00Z")

    def test_several_episodes_share_one_file(self) -> None:
        log = JsonlEpisodeLog(self.path)
        other = replace(self.records[0], episode="other")
        log.append(other)
        self.assertEqual(log.read("other"), (other,))
        self.assertEqual(log.read(self.name), self.records)
        self.assertEqual(log.read("unknown"), ())

    def test_second_execution_of_a_tick_is_rejected(self) -> None:
        log, before = JsonlEpisodeLog(self.path), self.path.read_bytes()
        for tick in (7, 9):
            with self.subTest(tick=tick), self.assertRaisesRegex(ValueError, "expected tick 8"):
                log.append(replace(self.records[7], tick=tick))
        self.assertEqual(self.path.read_bytes(), before)

    def test_stored_gap_or_repetition_is_rejected(self) -> None:
        for lines in (self.lines[:2] + self.lines[3:], [*self.lines, self.lines[7]]):
            self.path.write_bytes(b"".join(lines))
            with self.subTest(len(lines)), self.assertRaisesRegex(ValueError, "expected tick"):
                JsonlEpisodeLog(self.path).read(self.name)

    def test_incomplete_last_line_is_replaced(self) -> None:
        for cut in (1, 10, len(self.lines[7]) - 1):
            with self.subTest(cut=cut):
                torn = b"".join(self.lines[:7]) + self.lines[7][:cut]
                self.path.write_bytes(torn)
                log = JsonlEpisodeLog(self.path)
                self.assertEqual(log.read(self.name), self.records[:7])
                self.assertEqual(self.path.read_bytes(), torn)
                log.append(self.records[7])
                self.assertEqual(self.path.read_bytes(), b"".join(self.lines))

    def test_nothing_remains_of_a_longer_incomplete_line(self) -> None:
        self.path.write_bytes(b"".join(self.lines)[:-1])
        log, short = JsonlEpisodeLog(self.path), replace(self.records[0], episode="x")
        log.append(short)
        self.assertEqual(log.read("x"), (short,))
        self.assertTrue(self.path.read_bytes().startswith(b"".join(self.lines[:7])))

    def test_foreign_file_is_never_changed(self) -> None:
        for foreign in (b'{"scenario_id": "a"}', b"notes", b"notes\n"):
            self.path.write_bytes(foreign)
            with self.subTest(foreign), self.assertRaises(ValueError):
                JsonlEpisodeLog(self.path).append(self.records[0])
            self.assertEqual(self.path.read_bytes(), foreign)

    def test_second_writer_is_noticed(self) -> None:
        first, second = JsonlEpisodeLog(self.path), JsonlEpisodeLog(self.path)
        first.read(self.name)
        second.append(replace(self.records[0], episode="other"))
        before = self.path.read_bytes()
        with self.assertRaisesRegex(RuntimeError, "changed"):
            first.append(replace(self.records[0], episode="other"))
        self.assertEqual(self.path.read_bytes(), before)

    def test_damaged_row_is_rejected_with_its_line(self) -> None:
        row = json.loads(self.lines[1])
        without_grid = {name: value for name, value in row.items() if name != "grid_kw"}
        for wrong in (
            {**row, "colour": "red"},
            {**row, "schema_rev": "step-record@2"},
            {**row, "reward_eur": "much"},
            {**row, "event": {"cause": "unknown"}},
            {**row, "observation": None},
            without_grid,
        ):
            line = json.dumps(wrong, separators=(",", ":")).encode() + b"\n"
            self.path.write_bytes(self.lines[0] + line)
            with self.subTest(line[:60]), self.assertRaisesRegex(ValueError, "line 2"):
                JsonlEpisodeLog(self.path).read(self.name)


if __name__ == "__main__":
    unittest.main()
