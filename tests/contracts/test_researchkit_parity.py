"""The same contract for the local test doubles and for the packages of ResearchKit.

The second class is skipped until `bb-research-contracts` and `bb-research-bench` are installed.
"""

import json
import random
import socket
import unittest
from collections.abc import Callable
from importlib.util import find_spec
from pathlib import Path

from digitaltwinrl.ports import (
    Case,
    CaseScore,
    ManifestCheck,
    Outcome,
    PairedEvaluation,
    Runner,
)

from .doubles import FakeManifestCheck, FakePairedEvaluation, FakeRunner, split_digest

ROOT = Path(__file__).resolve().parents[2]
CASES = tuple(Case(f"case-{name}", f"block-{name[0]}", {"load_kw": load})
              for name, load in (("b1", 2.5), ("a1", 1.0), ("a2", 4.0)))  # fmt: skip


class Answering:
    """Strategy that applies one function to every case."""

    def __init__(self, answer: Callable[[dict[str, float], int], object]) -> None:
        self.answer = answer

    def predict(self, data: object, *, seed: int) -> object:
        assert isinstance(data, dict)
        return self.answer(data, seed)


def raising(error: Exception) -> Callable[[dict[str, float], int], object]:
    def answer(data: dict[str, float], seed: int) -> object:
        if data["load_kw"] == 1.0:
            raise error
        return data["load_kw"]

    return answer


def scores(*values: tuple[str, str, float]) -> list[CaseScore]:
    return [CaseScore(*value) for value in values]


class Contract:
    """Expectations of this repository. Both implementations have to meet them."""

    runner: Runner
    evaluation: PairedEvaluation
    manifests: ManifestCheck

    def outcomes(
        self, answer: Callable[[dict[str, float], int], object], cases=CASES, seed: int = 17
    ) -> dict[str, Outcome]:
        result = self.runner.run(lambda: Answering(answer), cases, seed=seed)
        self.assertEqual(len(result), len(cases))
        return {outcome.case: outcome for outcome in result}

    # Runner

    def test_every_case_has_one_outcome(self) -> None:
        result = self.outcomes(lambda data, seed: {"kw": data["load_kw"]})
        self.assertEqual(result["case-b1"], Outcome("case-b1", {"kw": 2.5}))
        self.assertEqual(result.keys(), {case.id for case in CASES})

    def test_failed_case_stays_with_its_cause(self) -> None:
        for error, reason in (
            (RuntimeError("solver"), "strategy_error"),
            (MemoryError(), "resource_out_of_memory"),
            (TimeoutError(), "resource_timeout"),
        ):
            with self.subTest(reason=reason):
                result = self.outcomes(raising(error))
                self.assertEqual(result["case-a1"], Outcome("case-a1", failure=reason))
                self.assertEqual(result["case-a2"], Outcome("case-a2", 4.0))

    def test_invalid_output_is_a_failure(self) -> None:
        for value in (float("nan"), None, object()):
            with self.subTest(value=value):
                failures = {o.failure for o in self.outcomes(lambda d, s, v=value: v).values()}
                self.assertEqual(failures, {"invalid_output"})

    def test_strategy_that_cannot_be_created_fails_all_cases(self) -> None:
        def create() -> Answering:
            raise RuntimeError("no model")

        result = self.runner.run(create, CASES, seed=17)
        self.assertEqual([o.failure for o in result], ["strategy_error"] * len(CASES))

    def test_seed_depends_only_on_run_and_case(self) -> None:
        def draw(data: dict[str, float], seed: int) -> object:
            return [seed, random.random()]

        first = self.outcomes(draw)
        self.assertEqual(first, self.outcomes(draw, tuple(reversed(CASES))))
        self.assertEqual(first["case-b1"], self.outcomes(draw, CASES[:1])["case-b1"])
        self.assertNotEqual(first["case-a1"].value, first["case-a2"].value)
        self.assertNotEqual(first, self.outcomes(draw, seed=29))

    def test_strategy_has_no_network(self) -> None:
        def connect(data: dict[str, float], seed: int) -> object:
            with socket.create_connection(("127.0.0.1", 9), timeout=1):
                return "connected"

        failures = {outcome.failure for outcome in self.outcomes(connect).values()}
        self.assertEqual(failures, {"network_blocked"})

    def test_duplicate_case_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.outcomes(lambda data, seed: 1, (CASES[0], CASES[0]))

    # Paired evaluation

    def test_constant_difference_has_no_spread(self) -> None:
        baseline = scores(("1", "a", 3), ("2", "b", 5), ("3", "c", 9))
        candidate = scores(("3", "c", 7), ("1", "a", 1), ("2", "b", 3))
        result = self.evaluation.compare(baseline, candidate, seed=17)
        self.assertEqual((result.mean, result.low, result.high), (-2, -2, -2))
        self.assertEqual(result.groups, 3)

    def test_every_group_counts_equally(self) -> None:
        baseline = scores(("1", "a", 0), ("2", "a", 0), ("3", "a", 0), ("4", "b", 0))
        candidate = scores(("1", "a", 1), ("2", "a", 1), ("3", "a", 1), ("4", "b", 5))
        result = self.evaluation.compare(baseline, candidate, seed=17)
        self.assertEqual(result.mean, 3)
        self.assertEqual((result.low, result.high), (1, 5))
        self.assertEqual(result.groups, 2)

    def test_interval_is_reproducible(self) -> None:
        rng = random.Random(17)
        cases = [(f"c{i}", f"g{i // 3}") for i in range(60)]
        baseline = scores(*((case, group, rng.gauss(10, 1)) for case, group in cases))
        candidate = scores(*((case, group, rng.gauss(9, 1)) for case, group in cases))
        first = self.evaluation.compare(baseline, candidate, seed=17)
        self.assertEqual(first, self.evaluation.compare(baseline[::-1], candidate, seed=17))
        self.assertLess(first.low, first.mean)
        self.assertLess(first.mean, first.high)
        self.assertLess(first.high, 0)

    def test_scores_that_do_not_fit_are_rejected(self) -> None:
        good = scores(("1", "a", 1), ("2", "b", 2))
        for name, other in {
            "unpaired": scores(("1", "a", 1), ("3", "b", 2)),
            "missing": good[:1],
            "other group": scores(("1", "b", 1), ("2", "b", 2)),
            "twice": [*good, good[0]],
            "not finite": scores(("1", "a", 1), ("2", "b", float("nan"))),
        }.items():
            with self.subTest(name), self.assertRaises(ValueError):
                self.evaluation.compare(good, other, seed=17)
        one_group = scores(("1", "a", 1), ("2", "a", 2))
        with self.subTest("one group"), self.assertRaises(ValueError):
            self.evaluation.compare(one_group, one_group, seed=17)

    # Dataset manifest

    def test_own_manifests_are_valid(self) -> None:
        paths = sorted((ROOT / "data/manifests").glob("*.json"))
        self.assertTrue(paths)
        for path in paths:
            with self.subTest(path=path.name):
                self.manifests.check(json.loads(path.read_text(encoding="utf-8")))

    def test_invalid_manifest_is_rejected(self) -> None:
        path = ROOT / "data/manifests/worked-step.json"
        valid = json.loads(path.read_text(encoding="utf-8"))
        for change in (
            {"extra": 1},
            {"sha256": "abc"},
            {"license_ref": "unknown"},
            {"allowed_uses": []},
            {"allowed_uses": ["demo", "demo"]},
            {"sensitivity": "secret"},
            {"schema_rev": "scenario"},
            {"source_uri": "../scenario.json"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.manifests.check({**valid, **change})
        for name in valid:
            rest = {key: value for key, value in valid.items() if key != name}
            with self.subTest(missing=name), self.assertRaises(ValueError):
                self.manifests.check(rest)

    # Split manifest

    def test_own_split_is_valid(self) -> None:
        self.manifests.check_split(self.split())

    def test_invalid_split_is_rejected(self) -> None:
        valid = self.split()
        partitions = valid["partitions"]
        twice = {**partitions, "test": [*partitions["test"], partitions["train"][0]]}
        for change in (
            {"extra": 1},
            {"digest": "0" * 64},
            {"dataset_digest": "0" * 64},
            {"partitions": twice},
            {"partitions": {}},
            {"exclusions": [{"group": partitions["train"][0], "reason": "gap"}]},
            {"exclusions": [{"group": "other"}]},
            {"method": "scenario_block"},
            {"seed": -1},
        ):
            changed = {**valid, **change}
            if "digest" not in change:
                changed["digest"] = split_digest(changed)
            if "dataset_digest" in change:
                changed["digest"] = valid["digest"]
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.manifests.check_split(changed)
        for name in valid:
            rest = {key: value for key, value in valid.items() if key != name}
            with self.subTest(missing=name), self.assertRaises(ValueError):
                self.manifests.check_split(rest)

    def split(self) -> dict:
        path = ROOT / "protocols/twin.battery/v1/splits.json"
        return json.loads(path.read_text(encoding="utf-8"))["split"]


class DoubleTest(Contract, unittest.TestCase):
    def setUp(self) -> None:
        self.runner = FakeRunner()
        self.evaluation = FakePairedEvaluation()
        self.manifests = FakeManifestCheck()


@unittest.skipUnless(
    find_spec("bb_contracts") and find_spec("bb_bench"), "ResearchKit is not installed"
)
class ResearchKitTest(Contract, unittest.TestCase):
    def setUp(self) -> None:
        from .researchkit import (  # noqa: PLC0415
            ResearchKitManifestCheck,
            ResearchKitPairs,
            ResearchKitRunner,
        )

        self.runner = ResearchKitRunner()
        self.evaluation = ResearchKitPairs()
        self.manifests = ResearchKitManifestCheck()


if __name__ == "__main__":
    unittest.main()
