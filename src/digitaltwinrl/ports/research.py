"""Ports for the runner, the paired evaluation and the dataset contract of ResearchKit.

They contain only what this repository uses. The contract tests run against every
implementation, so that a difference between them becomes visible.
"""

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Case:
    """Input of one case without a reference label.

    Attributes:
        id: Lower-case name that is unique within a run.
        group: Lower-case name of the group of dependent cases, such as a building and week.
        data: Input for the strategy, limited to JSON values.
    """

    id: str
    group: str
    data: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class Outcome:
    """Answer to one case or the reason why there is none.

    Attributes:
        case: Name of the case.
        value: JSON value of the answer, or None after a failure.
        failure: Reason code of the failure, or None after an answer.
    """

    case: str
    value: object = None
    failure: str | None = None


@dataclass(frozen=True, slots=True)
class CaseScore:
    """Value of one metric for one case."""

    case: str
    group: str
    value: float


@dataclass(frozen=True, slots=True)
class Difference:
    """Mean paired difference, candidate minus baseline, with a 95 percent interval."""

    mean: float
    low: float
    high: float
    groups: int


class Strategy(Protocol):
    """Strategy that answers one case at a time."""

    def predict(self, data: object, *, seed: int) -> object:
        """Return a JSON value other than None.

        Args:
            data: Input of the case, without its name and its group.
            seed: Seed that depends only on the run and the case.
        """
        ...


class Runner(Protocol):
    """Execution of one strategy on all cases of a run."""

    def run(
        self, create: Callable[[], Strategy], cases: Iterable[Case], *, seed: int
    ) -> Sequence[Outcome]:
        """Return exactly one outcome per case, also after a failure.

        The strategy is created and used without network access.

        Raises:
            ValueError: If a case appears twice.
        """
        ...


class PairedEvaluation(Protocol):
    """Comparison of two strategies on the same cases."""

    def compare(
        self, baseline: Iterable[CaseScore], candidate: Iterable[CaseScore], *, seed: int
    ) -> Difference:
        """Give every group the same weight and resample whole groups.

        Raises:
            ValueError: If the cases or groups differ, a case appears twice, a value is not
                finite or there are fewer than two groups.
        """
        ...


class ManifestCheck(Protocol):
    """Check of manifests against the published contracts."""

    def check(self, manifest: object) -> None:
        """Accept a valid manifest of a dataset.

        Raises:
            ValueError: If a field is missing, unknown or malformed.
        """
        ...

    def check_split(self, manifest: object) -> None:
        """Accept a valid manifest of a split.

        Raises:
            ValueError: If a field is missing, unknown or malformed, if a group is assigned
                twice or if the digest does not match the content.
        """
        ...
