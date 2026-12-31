"""Values of one complete episode, calculated from nothing but its step records.

Energy is in kWh, power in kW and money in EUR without rounding.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import timedelta
from itertools import pairwise
from math import fsum, isclose

from ..constraints import TOLERANCE_KW, ConstraintEvent
from .record import StepRecord

WEEK_HOURS = 168
TOTALS = ("total_cost_eur", "energy_cost_eur", "import_kwh", "throughput_kwh", "interventions")
"""Names of the values that are sums over the steps, so that each has a worst week."""


@dataclass(frozen=True, slots=True)
class WorstWeek:
    """Highest sum within any seven days in a row.

    Attributes:
        first_tick: First step of the week, the earliest one if several weeks are equal.
        value: Sum over the steps of the week.
    """

    first_tick: int
    value: float


@dataclass(frozen=True, slots=True, kw_only=True)
class EpisodeSummary:
    """Reported values of one episode.

    A failed episode covers less time than planned, so its totals would look too low. They are
    None, and only the counts and the failure remain.

    Attributes:
        episode: Name of the episode.
        scenario_sha256: Digest of the scenario file.
        step_hours: Length of every step, to which `ramp_kw` refers.
        steps: Number of executed steps.
        terminal_kwh: Stored energy after the last step.
        cost_eur: Energy, wear, interventions and peak charge. The penalty of a failure is no
            cost.
        energy_cost_eur: Import minus the payment for the feed-in.
        peak_cost_eur: Charge for the increase of the peak, or None if the tariff has no such
            charge.
        imports_kwh: Energy from the grid. The feed-in is not subtracted.
        max_kw: Highest import from the grid.
        throughput_kwh: Energy that the battery charged or discharged at the AC connection.
        load_factor: Mean import divided by the highest one, or None without import.
        ramp_kw: Mean absolute change of the import between two steps, or None for one step.
        interventions: Number of requests that the limits changed.
        violations: Number of steps in which a grid limit could not be met.
        failure: Record of the unsolvable step, or None.
        worst_week: One entry per name in `TOTALS`. It is None if the episode is shorter than
            seven days or if no whole number of steps fills them.
    """

    episode: str
    scenario_sha256: str
    step_hours: float
    steps: int
    terminal_kwh: float | None
    cost_eur: float | None
    energy_cost_eur: float | None
    peak_cost_eur: float | None
    imports_kwh: float | None
    max_kw: float | None
    throughput_kwh: float | None
    load_factor: float | None
    ramp_kw: float | None
    interventions: int
    violations: int
    failure: ConstraintEvent | None
    worst_week: Mapping[str, WorstWeek | None]

    def metrics(self) -> dict[str, float | None]:
        """Return the values under the names in `protocols/twin.battery/v1/metrics.yaml`.

        None means that the episode has no value. The interventions of a failed episode are
        None as well, because their number covers only the time until the failure.

        Raises:
            ValueError: If the episode has a peak charge. The metric `total_cost_eur@1` is
                fixed without it, so such a tariff needs a new version of the metrics.
        """
        if self.peak_cost_eur is not None:
            raise ValueError("the metrics of twin.battery@1 do not cover a peak charge")
        values: dict[str, float | None] = {
            "total_cost_eur": self.cost_eur,
            "energy_cost_eur": self.energy_cost_eur,
            "import_kwh": self.imports_kwh,
            "peak_import_kw": self.max_kw,
            "throughput_kwh": self.throughput_kwh,
            "load_factor": self.load_factor,
            "import_ramp_kw": self.ramp_kw,
            "interventions": self.interventions if self.failure is None else None,
            "violations": self.violations,
        }
        for name in TOTALS:
            week = self.worst_week[name]
            values[f"worst_week_{name}"] = None if week is None else week.value
        return {f"{name}@1": value for name, value in values.items()}


@dataclass(frozen=True, slots=True)
class _Executed:
    """Values of one executed step."""

    total_eur: float
    energy_eur: float
    peak_eur: float
    import_kw: float
    battery_kw: float
    intervention: bool


def summarise(records: Sequence[StepRecord]) -> EpisodeSummary:
    """Calculate every reported value of one episode.

    Args:
        records: All records of the episode in the order of their ticks.

    Raises:
        ValueError: If the records are not one complete episode with a fixed interval. The end
            of an episode that is only cut off is not part of its records, so a missing end is
            detected only if the horizon is finite.
    """
    _check_sequence(records)
    first, last = records[0], records[-1]
    failure = last.event if last.event is not None and last.event.infeasible else None
    done = [_executed(record) for record in (records if failure is None else records[:-1])]
    if failure is not None and any(
        value is not None
        for value in (last.executed_kw, last.grid_kw, last.energy_after_kwh, last.cost)
    ):
        raise ValueError(f"tick {last.tick}: an unsolvable step has no result")

    hours = first.step_hours
    series: dict[str, list[float]] = {
        "total_cost_eur": [step.total_eur for step in done],
        "energy_cost_eur": [step.energy_eur for step in done],
        "import_kwh": [hours * step.import_kw for step in done],
        "throughput_kwh": [hours * abs(step.battery_kw) for step in done],
        "interventions": [float(step.intervention) for step in done],
    }
    imports = [step.import_kw for step in done]
    totals: dict[str, float | None] = dict.fromkeys(TOTALS)
    weeks: dict[str, WorstWeek | None] = dict.fromkeys(TOTALS)
    peak_cost: float | None = None
    if failure is None:
        totals = {name: fsum(series[name]) for name in TOTALS}
        if first.observation.peak_kw is not None:
            peak_cost = fsum(step.peak_eur for step in done)
        weeks = {name: _worst_week(series[name], hours) for name in TOTALS}
    return EpisodeSummary(
        episode=first.episode,
        scenario_sha256=first.scenario_sha256,
        step_hours=hours,
        steps=len(done),
        terminal_kwh=last.energy_after_kwh,
        cost_eur=totals["total_cost_eur"],
        energy_cost_eur=totals["energy_cost_eur"],
        peak_cost_eur=peak_cost,
        imports_kwh=totals["import_kwh"],
        max_kw=max(imports) if failure is None else None,
        throughput_kwh=totals["throughput_kwh"],
        load_factor=_load_factor(imports) if failure is None else None,
        ramp_kw=_ramp(imports) if failure is None else None,
        interventions=sum(step.intervention for step in done),
        violations=int(failure is not None),
        failure=failure,
        worst_week=weeks,
    )


def _check_sequence(records: Sequence[StepRecord]) -> None:
    """Reject records that are not one complete episode with a fixed interval."""
    if not records:
        raise ValueError("an episode needs at least one record")
    first = records[0]
    for tick, record in enumerate(records):
        if record.tick != tick:
            raise ValueError(f"tick {tick}: the record of tick {record.tick} is in its place")
        if (record.episode, record.scenario_sha256) != (first.episode, first.scenario_sha256):
            raise ValueError(f"tick {tick}: the record belongs to another episode")
        start = first.observation.time_utc + timedelta(hours=tick * first.step_hours)
        if record.step_hours != first.step_hours or record.observation.time_utc != start:
            raise ValueError(f"tick {tick}: the interval between the steps is not fixed")
    for before, after in pairwise(records):
        if before.energy_after_kwh != after.energy_before_kwh:
            raise ValueError(f"tick {after.tick}: the energy does not follow from the last step")
    last = records[-1]
    remaining = last.observation.remaining_hours
    failed = last.event is not None and last.event.infeasible
    if not failed and remaining is not None and remaining > 1.5 * last.step_hours:
        raise ValueError(f"tick {last.tick}: the episode has not ended")


def _executed(record: StepRecord) -> _Executed:
    """Return the values of a step that has to be executed."""
    event = record.event
    if (
        record.executed_kw is None
        or record.grid_kw is None
        or record.energy_after_kwh is None
        or record.cost is None
        or (event is not None and event.infeasible)
    ):
        raise ValueError(f"tick {record.tick}: the step has no result")
    return _Executed(
        total_eur=record.cost.total_eur,
        energy_eur=record.cost.energy_eur,
        peak_eur=record.cost.peak_eur,
        import_kw=max(0.0, record.grid_kw),
        battery_kw=record.executed_kw,
        intervention=event is not None,
    )


def _load_factor(imports_kw: Sequence[float]) -> float | None:
    """Return the load factor. An import within the tolerance of the limits is none."""
    highest = max(imports_kw)
    if highest <= TOLERANCE_KW:
        return None
    return fsum(imports_kw) / (len(imports_kw) * highest)


def _ramp(imports_kw: Sequence[float]) -> float | None:
    if len(imports_kw) < 2:
        return None
    changes = [abs(after - before) for before, after in pairwise(imports_kw)]
    return fsum(changes) / len(changes)


def _worst_week(values: Sequence[float], step_hours: float) -> WorstWeek | None:
    length = round(WEEK_HOURS / step_hours)
    if not 1 <= length <= len(values) or not isclose(length * step_hours, WEEK_HOURS):
        return None
    # A running sum would collect rounding errors and could prefer a later, equal week.
    sums = [fsum(values[start : start + length]) for start in range(len(values) - length + 1)]
    value = max(sums)
    return WorstWeek(sums.index(value), value)
