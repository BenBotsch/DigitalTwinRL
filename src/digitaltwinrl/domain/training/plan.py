"""Assignment of complete blocks to training, validation and test."""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise

from ..episode import Scenario

PARTITIONS = ("train", "validation", "test")
"""Names of the partitions in the order of time."""
GAP = "gap"
"""Reason for leaving out a block that lies too close to the partition before it."""


class LeakageError(ValueError):
    """Data of another partition was used, or a policy changed during its evaluation."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ScenarioCase:
    """Origin of one scenario.

    Attributes:
        id: Name of the scenario.
        block: Name of the group of dependent cases. All cases of a block share period and
            weather, so the block and never a single step is the unit of an evaluation.
        building: Name of the building.
        weather: Name of the weather.
        start_utc: Start of the first step.
        end_utc: End of the last step.
        sha256: Digest of the scenario.
    """

    id: str
    block: str
    building: str
    weather: str
    start_utc: datetime
    end_utc: datetime
    sha256: str

    def __post_init__(self) -> None:
        if any(time.utcoffset() != timedelta(0) for time in (self.start_utc, self.end_utc)):
            raise ValueError(f"{self.id}: the period must be given in UTC")
        if self.end_utc <= self.start_utc:
            raise ValueError(f"{self.id}: the period is empty")


@dataclass(frozen=True, slots=True, kw_only=True)
class TrainingPlan:
    """Checked split together with the values that were fixed for the training.

    Attributes:
        cases: All cases, including the ones that are left out.
        partitions: Blocks of each entry in `PARTITIONS` in the order of time.
        exclusions: Reason for each block that is left out.
        largest_window: Longest period that a strategy looks ahead or back. It is the lowest
            permitted distance between two partitions.
        seeds: Permitted seeds of the training.

    Raises:
        ValueError: If a block, a building, a weather or a scenario belongs to two partitions,
            if two blocks overlap, if a gap is too short or if a block is not assigned.
    """

    cases: tuple[ScenarioCase, ...]
    partitions: Mapping[str, tuple[str, ...]]
    exclusions: Mapping[str, str]
    largest_window: timedelta
    seeds: tuple[int, ...]

    def __post_init__(self) -> None:
        if self.largest_window <= timedelta(0):
            raise ValueError("the largest window must be positive")
        if not self.seeds or len(set(self.seeds)) != len(self.seeds) or min(self.seeds) < 0:
            raise ValueError("the seeds must be different and not negative")
        for name in ("id", "sha256"):
            _unique(name, (getattr(case, name) for case in self.cases))
        if self.partitions.keys() != set(PARTITIONS) or not all(self.partitions.values()):
            raise ValueError(f"the partitions {PARTITIONS} need at least one block each")
        assigned = [block for blocks in self.partitions.values() for block in blocks]
        _unique("block", [*assigned, *self.exclusions])
        ordered = _ordered_blocks(self.cases)
        if wrong := sorted({*assigned, *self.exclusions} ^ {case.block for case in ordered}):
            raise ValueError(f"blocks without a partition or without a case: {wrong}")
        self._check_gaps({case.block: case for case in ordered})
        self._check_buildings()

    def cases_of(self, partition: str) -> tuple[ScenarioCase, ...]:
        """Return all cases of one partition."""
        blocks = self.partitions[partition]
        return tuple(case for case in self.cases if case.block in blocks)

    def select(self, partition: str, scenarios: Sequence[Scenario]) -> tuple[ScenarioCase, ...]:
        """Return the cases of scenarios that all belong to one partition.

        Raises:
            LeakageError: If a scenario belongs to another partition or to none.
            ValueError: If there is no scenario, or if one appears twice or does not have the
                period of its case.
        """
        if not scenarios:
            raise ValueError("there is no scenario")
        _unique("scenario", (scenario.sha256 for scenario in scenarios))
        known = {case.sha256: case for case in self.cases_of(partition)}
        chosen = []
        for scenario in scenarios:
            case, spec = known.get(scenario.sha256), scenario.spec
            if case is None:
                raise LeakageError(f"{scenario.id} does not belong to the partition {partition}")
            end = spec.start_utc + timedelta(hours=len(spec.ticks) * spec.step_hours)
            if (case.start_utc, case.end_utc) != (spec.start_utc, end):
                raise ValueError(f"{scenario.id} does not have the period of its case")
            chosen.append(case)
        return tuple(chosen)

    def _check_gaps(self, blocks: Mapping[str, ScenarioCase]) -> None:
        for before, after in pairwise(PARTITIONS):
            end = max(blocks[block].end_utc for block in self.partitions[before])
            start = min(blocks[block].start_utc for block in self.partitions[after])
            if start - end < self.largest_window:
                raise ValueError(
                    f"the gap between {before} and {after} is {start - end}, "
                    f"but the largest window is {self.largest_window}"
                )

    def _check_buildings(self) -> None:
        uses = Counter(
            building
            for partition in PARTITIONS
            for building in {case.building for case in self.cases_of(partition)}
        )
        if shared := sorted(name for name, count in uses.items() if count > 1):
            raise ValueError(f"a building belongs to several partitions: {shared}")


def chronological_split(
    cases: Sequence[ScenarioCase], sizes: Mapping[str, int], *, largest_window: timedelta
) -> tuple[dict[str, tuple[str, ...]], dict[str, str]]:
    """Assign the blocks in the order of time and leave out every block within a gap.

    Args:
        cases: All cases. Their order has no meaning.
        sizes: Number of blocks for each entry in `PARTITIONS`.
        largest_window: Lowest permitted distance between two partitions.

    Returns:
        The partitions and the reason for each block that is left out, as `TrainingPlan`
        expects them.

    Raises:
        ValueError: If the sizes do not fit the number of blocks or if two blocks overlap.
    """
    if sizes.keys() != set(PARTITIONS) or min(sizes.values()) < 1:
        raise ValueError(f"the partitions {PARTITIONS} need at least one block each")
    if sizes["test"] < 2:
        raise ValueError("an interval over blocks needs at least two test blocks")
    waiting = _ordered_blocks(cases)
    partitions: dict[str, tuple[str, ...]] = {}
    exclusions: dict[str, str] = {}
    end: datetime | None = None
    for name in PARTITIONS:
        while waiting and end is not None and waiting[0].start_utc - end < largest_window:
            exclusions[waiting.pop(0).block] = GAP
        chosen, waiting = waiting[: sizes[name]], waiting[sizes[name] :]
        if len(chosen) < sizes[name]:
            raise ValueError(f"there are too few blocks for the partition {name}")
        partitions[name] = tuple(case.block for case in chosen)
        end = chosen[-1].end_utc
    if waiting:
        raise ValueError(f"blocks are left over: {[case.block for case in waiting]}")
    return partitions, exclusions


def _ordered_blocks(cases: Iterable[ScenarioCase]) -> list[ScenarioCase]:
    """Return one case per block in the order of time.

    Raises:
        ValueError: If the cases of a block differ in weather or period, if two blocks
            have the same weather or if they overlap.
    """
    blocks: dict[str, ScenarioCase] = {}
    for case in cases:
        first = blocks.setdefault(case.block, case)
        if (first.weather, first.start_utc, first.end_utc) != (
            case.weather, case.start_utc, case.end_utc,
        ):  # fmt: skip
            raise ValueError(f"the cases of {case.block} differ in weather or period")
    _unique("weather", (case.weather for case in blocks.values()))
    ordered = sorted(blocks.values(), key=lambda case: case.start_utc)
    for before, after in pairwise(ordered):
        if after.start_utc < before.end_utc:
            raise ValueError(f"{before.block} and {after.block} overlap")
    return ordered


def _unique(name: str, values: Iterable[str]) -> None:
    if repeated := sorted(value for value, count in Counter(values).items() if count > 1):
        raise ValueError(f"a {name} appears twice: {repeated}")
