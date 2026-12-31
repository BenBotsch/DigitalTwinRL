"""Binding of the ports to the packages of ResearchKit.

It moves to `adapters/` when the packages are published and can be a dependency.
"""

import json
from collections.abc import Callable, Iterable, Sequence
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import bb_bench
import bb_contracts as contracts

from digitaltwinrl.ports import Case, CaseScore, Difference, Outcome, Strategy

PARTITION = "test"


class _Answering:
    """Wrap the plain value of a strategy in the answer type of ResearchKit."""

    def __init__(self, strategy: Strategy) -> None:
        self.strategy = strategy

    def predict(self, data: object, *, seed: int) -> bb_bench.Answer:
        return bb_bench.Answer(self.strategy.predict(data, seed=seed))


class ResearchKitRunner:
    def run(
        self, create: Callable[[], Strategy], cases: Iterable[Case], *, seed: int
    ) -> Sequence[Outcome]:
        planned = [
            bb_bench.Case(
                contracts.CaseId(case.id),
                contracts.GroupId(case.group),
                contracts.canonical_json(dict(case.data)).decode(),
            )
            for case in cases
        ]
        some_digest = contracts.Digest("a" * 64)
        reference = contracts.Reference("contract-test", 1)
        configuration = contracts.canonical_json({"network": "disabled"})
        split = contracts.SplitManifest(
            id=contracts.SplitId("contract-test"),
            dataset_digest=some_digest,
            method=reference,
            seed=seed,
            partitions=(contracts.Partition(PARTITION, frozenset(c.group for c in planned)),),
        )
        environment = contracts.Environment(reference, some_digest, (("python", "3.12.0"),))
        run = contracts.RunSpec(
            id=contracts.RunId(f"contract-test.s{seed}.a1"),
            study_id=contracts.StudyId("contract-test"),
            protocol_ref=contracts.Pin(reference, some_digest),
            components=(
                contracts.RunComponent(
                    "strategy", contracts.ComponentId("contract-test"), some_digest
                ),
            ),
            seed=seed,
            split_ref=contracts.Pin(reference, split.digest),
            environment_ref=environment.pin,
            config_digest=contracts.Digest(sha256(configuration).hexdigest()),
        )
        record = bb_bench.RunRecord.draft(run, PARTITION, bb_bench.runner.now())
        with TemporaryDirectory() as folder:
            bb_bench.execute(
                record,
                lambda: _Answering(create()),
                planned,
                configuration=configuration,
                split=split,
                environment=environment,
                root=Path(folder),
            )
            path = Path(folder) / run.id.value / "predictions.jsonl"
            lines = path.read_text(encoding="utf-8").splitlines()
        predictions = [contracts.Prediction.from_json(json.loads(line)) for line in lines]
        return [
            Outcome(p.case_id.value, None if p.value_json is None else json.loads(p.value_json),
                    p.reason_code)
            for p in predictions
        ]  # fmt: skip


class ResearchKitPairs:
    def compare(
        self, baseline: Iterable[CaseScore], candidate: Iterable[CaseScore], *, seed: int
    ) -> Difference:
        result = bb_bench.paired_difference(
            self._scores(baseline), self._scores(candidate), higher_is_better=False, seed=seed
        )
        return Difference(result.difference, result.low, result.high, result.groups)

    def _scores(self, scores: Iterable[CaseScore]) -> list[bb_bench.Score]:
        return [bb_bench.Score(score.case, score.group, score.value) for score in scores]


class ResearchKitManifestCheck:
    def check(self, manifest: object) -> None:
        contracts.DatasetManifest.from_json(manifest)

    def check_split(self, manifest: object) -> None:
        contracts.SplitManifest.from_json(manifest)
