"""Local test doubles for ResearchKit until its packages are published.

They belong to the tests and never to the package. Results of a study must not come from them.
"""

import json
import random
import re
import sys
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from hashlib import sha256
from math import isfinite
from statistics import fmean

from digitaltwinrl.ports import Case, CaseScore, Difference, Outcome, Strategy

DRAWS = 2000
_NAME = r"[a-z0-9]+(?:[._-][a-z0-9]+)*"
_MANIFEST = {
    "id": _NAME,
    "revision": r"[!-~]{1,128}",
    "sha256": r"[0-9a-f]{64}",
    "source_uri": r"https?://[A-Za-z0-9.-]+(?:/[!-~]*)?|doi:10\.[0-9]{4,9}/[!-~]+",
    "license_ref": r"(?!(?i:none|noassertion|unknown)$)[A-Za-z0-9][A-Za-z0-9.+-]*",
    "sensitivity": r"public|synthetic-reviewed|restricted|sensitive",
    "group_key": _NAME,
    "schema_rev": _NAME + r"@[1-9][0-9]*",
}
_SPLIT = {"id", "dataset_digest", "method", "seed", "partitions", "exclusions", "digest"}
_network = {"blocked": False, "installed": False}


class _NetworkBlockedError(PermissionError):
    pass


def _audit(event: str, _: tuple[object, ...]) -> None:
    if _network["blocked"] and event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise _NetworkBlockedError(event)


@contextmanager
def _isolated() -> Iterator[None]:
    """Block the network and restore the shared random generator at the end."""
    if not _network["installed"]:
        # Python cannot remove an audit hook, so it is added once and switched.
        sys.addaudithook(_audit)
        _network["installed"] = True
    state = random.getstate()
    _network["blocked"] = True
    try:
        yield
    finally:
        _network["blocked"] = False
        random.setstate(state)


def _reason(error: Exception) -> str:
    if isinstance(error, MemoryError):
        return "resource_out_of_memory"
    if isinstance(error, _NetworkBlockedError):
        return "network_blocked"
    return "resource_timeout" if isinstance(error, TimeoutError) else "strategy_error"


class FakeRunner:
    """Runner in the memory of this process."""

    def run(
        self, create: Callable[[], Strategy], cases: Iterable[Case], *, seed: int
    ) -> Sequence[Outcome]:
        planned = sorted(cases, key=lambda case: case.id)
        if len({case.id for case in planned}) != len(planned):
            raise ValueError("a case appears twice")
        with _isolated():
            try:
                strategy = create()
            except Exception as error:
                return [Outcome(case.id, failure=_reason(error)) for case in planned]
            return [self._answer(strategy, case, seed) for case in planned]

    def _answer(self, strategy: Strategy, case: Case, seed: int) -> Outcome:
        case_seed = int.from_bytes(sha256(f"{seed}:{case.id}".encode()).digest()[:4])
        random.seed(case_seed)
        try:
            value = strategy.predict(json.loads(json.dumps(case.data)), seed=case_seed)
        except Exception as error:
            return Outcome(case.id, failure=_reason(error))
        try:
            value = json.loads(json.dumps(value, allow_nan=False))
        except (TypeError, ValueError):
            value = None
        return (
            Outcome(case.id, failure="invalid_output") if value is None else Outcome(case.id, value)
        )


class FakePairedEvaluation:
    """Percentile bootstrap over groups."""

    def compare(
        self, baseline: Iterable[CaseScore], candidate: Iterable[CaseScore], *, seed: int
    ) -> Difference:
        old, new = self._by_case(baseline), self._by_case(candidate)
        if old.keys() != new.keys():
            raise ValueError("the scores are not paired")
        groups: dict[str, list[float]] = {}
        for case, group in sorted(old):
            groups.setdefault(group, []).append(new[case, group] - old[case, group])
        if len(groups) < 2:
            raise ValueError("at least two groups are required")
        means = [fmean(groups[name]) for name in sorted(groups)]
        rng = random.Random(seed)
        draws = sorted(fmean(rng.choices(means, k=len(means))) for _ in range(DRAWS))
        tail = DRAWS // 40
        return Difference(fmean(means), draws[tail], draws[-1 - tail], len(means))

    def _by_case(self, scores: Iterable[CaseScore]) -> dict[tuple[str, str], float]:
        items = list(scores)
        if len({score.case for score in items}) != len(items):
            raise ValueError("a case appears twice")
        if not all(isfinite(score.value) for score in items):
            raise ValueError("a score is not finite")
        return {(score.case, score.group): score.value for score in items}


class FakeManifestCheck:
    """Form of the dataset manifest."""

    def check(self, manifest: object) -> None:
        if not isinstance(manifest, dict) or manifest.keys() != _MANIFEST.keys() | {"allowed_uses"}:
            raise ValueError("missing or unknown field")
        for name, pattern in _MANIFEST.items():
            if not isinstance(manifest[name], str) or not re.fullmatch(pattern, manifest[name]):
                raise ValueError(f"malformed {name}")
        uses = manifest["allowed_uses"]
        if not isinstance(uses, list) or not uses or len(set(map(str, uses))) != len(uses):
            raise ValueError("malformed allowed_uses")
        if not all(isinstance(use, str) and re.fullmatch(_NAME, use) for use in uses):
            raise ValueError("malformed allowed_uses")

    def check_split(self, manifest: object) -> None:
        if not isinstance(manifest, dict) or manifest.keys() != _SPLIT:
            raise ValueError("missing or unknown field")
        partitions, exclusions = manifest["partitions"], manifest["exclusions"]
        if not isinstance(partitions, dict) or not partitions or not isinstance(exclusions, list):
            raise ValueError("malformed partitions or exclusions")
        if any(not isinstance(e, dict) or e.keys() != {"group", "reason"} for e in exclusions):
            raise ValueError("malformed exclusion")
        groups = [group for names in partitions.values() for group in names]
        groups += [entry["group"] for entry in exclusions]
        if len(set(groups)) != len(groups):
            raise ValueError("a group is assigned twice")
        for name in (manifest["id"], *partitions, *groups):
            if not isinstance(name, str) or not re.fullmatch(_NAME, name):
                raise ValueError(f"malformed name {name!r}")
        method, seed = manifest["method"], manifest["seed"]
        if not isinstance(method, str) or not re.fullmatch(_MANIFEST["schema_rev"], method):
            raise ValueError("malformed method")
        if type(seed) is not int or seed < 0:
            raise ValueError("malformed seed")
        if manifest["digest"] != split_digest(manifest):
            raise ValueError("the digest does not match the content")


def split_digest(manifest: dict[str, object]) -> str:
    """Return the digest of every field except `id` and `digest`."""
    content = {key: value for key, value in manifest.items() if key not in {"id", "digest"}}
    text = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256(text.encode()).hexdigest()
