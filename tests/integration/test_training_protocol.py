"""The stored split has to follow from its command and has to fit the shared contracts."""

import json
import sys
import tempfile
import unittest
from datetime import timedelta
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from training_protocol import CASES, MANIFEST, SPLITS, files  # noqa: E402

from digitaltwinrl.bootstrap import load_training_plan, plan_content, synthetic_scenarios  # noqa: E402
from digitaltwinrl.domain.training import fit_scaling  # noqa: E402

WEEK = timedelta(days=7)


class StoredProtocolTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.plan = load_training_plan(SPLITS, CASES)
        cls.scenarios = synthetic_scenarios()

    def test_command_gives_the_stored_files(self) -> None:
        for path, text in files().items():
            with self.subTest(path.name):
                self.assertEqual(path.read_text(encoding="utf-8"), text)

    def test_index_belongs_to_the_scenarios(self) -> None:
        by_digest = {scenario.sha256: scenario for scenario in self.scenarios}
        self.assertEqual(by_digest.keys(), {case.sha256 for case in self.plan.cases})
        for name in ("train", "validation", "test"):
            chosen = [by_digest[case.sha256] for case in self.plan.cases_of(name)]
            self.assertEqual(self.plan.select(name, chosen), self.plan.cases_of(name))

    def test_pilot_has_three_seeds_and_several_weeks(self) -> None:
        plan = self.plan
        study = json.loads((ROOT / "examples/study-plan.json").read_text(encoding="utf-8"))
        self.assertEqual(plan.seeds, (17, 29, 43))
        self.assertEqual(plan.seeds, tuple(study["seeds"]))
        steps, minutes = study["fixed"]["horizon_steps"], study["fixed"]["step_minutes"]
        self.assertEqual(plan.largest_window, steps * timedelta(minutes=minutes))
        self.assertEqual({name: len(blocks) for name, blocks in plan.partitions.items()},
                         {"train": 8, "validation": 2, "test": 4})  # fmt: skip
        self.assertEqual({case.end_utc - case.start_utc for case in plan.cases}, {WEEK})
        self.assertEqual({len(scenario.spec.ticks) for scenario in self.scenarios}, {672})

    def test_every_scenario_can_be_simulated(self) -> None:
        for scenario in self.scenarios:
            limits = scenario.limits.spec
            net = [tick.load_kw - tick.pv_kw for tick in scenario.spec.ticks]
            with self.subTest(scenario.id):
                self.assertLessEqual(max(net), limits.max_import_kw)
                self.assertGreaterEqual(min(net), -limits.max_export_kw)
                self.assertTrue(scenario.spec.finite_horizon)
        self.assertEqual(len({scenario.scenario_seed for scenario in self.scenarios}), 32)

    def test_scaling_uses_the_training_weeks(self) -> None:
        digests = {case.sha256 for case in self.plan.cases_of("train")}
        training = [scenario for scenario in self.scenarios if scenario.sha256 in digests]
        self.assertEqual(set(fit_scaling(self.plan, training).training), digests)

    def test_changed_file_is_rejected(self) -> None:
        stored = json.loads(SPLITS.read_text(encoding="utf-8"))
        split = stored["split"]
        moved = json.loads(json.dumps(split))
        moved["partitions"]["train"].append(moved["partitions"]["test"].pop())
        for changed in (
            {**stored, "split": {**split, "digest": "0" * 64}},
            {**stored, "split": {**split, "dataset_digest": "0" * 64}},
            {**stored, "split": {**split, "seed": 1}},
            {**stored, "split": {**split, "exclusions": []}},
            {**stored, "split": moved},
            {**stored, "largest_window_hours": 400},
            {**stored, "largest_window_hours": "24"},
            {**stored, "pilot_seeds": [17, 17]},
            {**stored, "pilot_seeds": 17},
            {**stored, "extra": 1},
            {"split": split},
        ):
            with tempfile.TemporaryDirectory() as folder, self.subTest(changed.keys()):
                path = Path(folder) / "splits.json"
                path.write_text(json.dumps(changed), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_training_plan(path, CASES)

    def test_changed_index_is_rejected(self) -> None:
        text = CASES.read_text(encoding="utf-8")
        for old, new in (("building-a", "building-e"), ('"block"', '"group"'), ("Z", "")):
            with tempfile.TemporaryDirectory() as folder, self.subTest(new):
                path = Path(folder) / "cases.json"
                path.write_text(text.replace(old, new, 1), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_training_plan(SPLITS, path)

    def test_unknown_field_is_rejected_in_spite_of_a_right_digest(self) -> None:
        index = json.loads(CASES.read_text(encoding="utf-8"))
        index["cases"][0]["note"] = "unknown"
        data = json.dumps(index).encode()
        with tempfile.TemporaryDirectory() as folder:
            cases, splits = Path(folder) / "cases.json", Path(folder) / "splits.json"
            cases.write_bytes(data)
            content = plan_content(self.plan, sha256(data).hexdigest())
            splits.write_text(json.dumps(content), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unknown"):
                load_training_plan(splits, cases)

    def test_manifest_has_the_digest_of_the_index(self) -> None:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        self.assertEqual(manifest["sha256"], sha256(CASES.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
