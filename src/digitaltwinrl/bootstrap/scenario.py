"""Creation of a scenario from its file. The format is described in the data contracts."""

import re
from collections.abc import Mapping, Set
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Any

from ..adapters.jsonl import parse_object
from ..domain.constraints import ConstraintSet, ConstraintSpec
from ..domain.episode import MEASUREMENTS, EpisodeSpec, Scenario, TickData
from ..domain.tariff import CostSpec, PeakCharge
from .plant import create_plant

SCHEMAS = ("scenario@1", "scenario@2")
"""Known formats. The second one adds a peak charge, and it is used for such tariffs only."""
FIELDS = {
    "schema_rev", "scenario_id", "clock_utc", "step_hours", "battery", "limits", "costs",
    "ticks", "following", "scenario_seed", "policy_seed",
}  # fmt: skip
MAX_STEP_HOURS = 24
OPTIONAL = {"battery_available", "grid_available", "missing"}
IDENTIFIER = re.compile(r"[a-z0-9][a-z0-9._-]*")
RFC_3339 = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d{1,6})?(Z|[+-]\d\d:\d\d)")


def load_scenario(path: Path) -> Scenario:
    """Read a scenario from its file and check it like `parse_scenario`."""
    return parse_scenario(path.read_bytes())


def parse_scenario(data: bytes) -> Scenario:
    """Create a scenario from the content of its file and check every field.

    Raises:
        ValueError: If a field is missing, unknown or invalid, or if the time stamps of the
            ticks do not follow each other without a gap.
    """
    content = parse_object(data)
    _check_names("scenario", content, FIELDS)
    if content["schema_rev"] not in SCHEMAS:
        raise ValueError(f"schema_rev is none of {SCHEMAS}")
    name = content["scenario_id"]
    if not (isinstance(name, str) and IDENTIFIER.fullmatch(name)):
        raise ValueError("scenario_id must consist of lower-case letters, digits, '.', '_' and '-'")
    battery = dict(_object("battery", content["battery"]))
    initial_kwh = _number("initial_kwh", battery.pop("initial_kwh", None))
    limits = ConstraintSet(create_plant(battery), _limits(content["limits"]))
    if not limits.plant.battery.contains(initial_kwh):
        raise ValueError("the initial energy is outside the battery limits")
    return Scenario(
        id=name,
        sha256=sha256(data).hexdigest(),
        limits=limits,
        costs=_costs(content["costs"], with_peak=content["schema_rev"] == SCHEMAS[1]),
        spec=_episode(content, initial_kwh),
        scenario_seed=_seed("scenario_seed", content),
        policy_seed=_seed("policy_seed", content),
    )


def _episode(content: Mapping[str, Any], initial_kwh: float) -> EpisodeSpec:
    start = _time("clock_utc", content["clock_utc"])
    if start.utcoffset() != timedelta(0):
        raise ValueError("clock_utc must be in UTC")
    step_hours = _number("step_hours", content["step_hours"])
    if not 0 < step_hours <= MAX_STEP_HOURS:
        raise ValueError(f"step_hours must be positive and at most {MAX_STEP_HOURS}")
    rows, following = content["ticks"], content["following"]
    if not isinstance(rows, list):
        raise ValueError("ticks must be a list")
    entries = [(f"tick {number}", row) for number, row in enumerate(rows)]
    if following is not None:
        entries.append(("following", following))
    ticks = [
        _tick(place, row, start + timedelta(hours=number * step_hours))
        for number, (place, row) in enumerate(entries)
    ]
    return EpisodeSpec(
        start_utc=start.astimezone(UTC),
        step_hours=step_hours,
        initial_kwh=initial_kwh,
        ticks=tuple(ticks[: len(rows)]),
        following=None if following is None else ticks[-1],
    )


def _tick(place: str, value: object, expected: datetime) -> TickData:
    row = _object(place, value)
    _check_names(place, row, {"time", *MEASUREMENTS}, OPTIONAL)
    # The offset tells the doubled hour in autumn apart. A gap or a repeated step shows up here.
    time = _time(place, row["time"])
    if time != expected:
        raise ValueError(f"{place} starts at {time.isoformat()}, expected {expected.isoformat()}")
    missing = row.get("missing", [])
    if not (isinstance(missing, list) and all(isinstance(name, str) for name in missing)):
        raise ValueError(f"{place}: missing must be a list of names")
    numbers = {name: _number(f"{place}: {name}", row[name]) for name in MEASUREMENTS}
    return TickData(
        load_kw=numbers["load_kw"],
        pv_kw=numbers["pv_kw"],
        buy_eur_kwh=numbers["buy_eur_kwh"],
        sell_eur_kwh=numbers["sell_eur_kwh"],
        battery_available=_flag(place, "battery_available", row),
        grid_available=_flag(place, "grid_available", row),
        missing=frozenset(missing),
    )


def _flag(place: str, name: str, row: Mapping[str, object]) -> bool:
    value = row.get(name, True)
    if not isinstance(value, bool):
        raise ValueError(f"{place}: {name} is not a Boolean")
    return value


def _limits(value: object) -> ConstraintSpec:
    limits = _object("limits", value)
    _check_names("limits", limits, {"max_import_kw", "max_export_kw", "max_ramp_kw_per_h"})
    ramp = limits["max_ramp_kw_per_h"]
    return ConstraintSpec(
        _number("max_import_kw", limits["max_import_kw"]),
        _number("max_export_kw", limits["max_export_kw"]),
        None if ramp is None else _number("max_ramp_kw_per_h", ramp),
    )


def _costs(value: object, *, with_peak: bool) -> CostSpec:
    costs = _object("costs", value)
    names = {"wear_eur_kwh", "intervention_eur_kwh", "failure_eur"}
    _check_names("costs", costs, names | ({"peak_charge"} if with_peak else set()))
    charge = None
    if with_peak:
        fields = _object("peak_charge", costs["peak_charge"])
        _check_names("peak_charge", fields, {"eur_kw", "previous_kw"})
        charge = PeakCharge(**{name: _number(name, entry) for name, entry in fields.items()})
    numbers = {name: _number(name, costs[name]) for name in names}
    return CostSpec(**numbers, peak_charge=charge)


def _check_names(
    place: str, value: Mapping[str, object], required: set[str], optional: Set[str] = frozenset()
) -> None:
    wrong = sorted((required - value.keys()) | (value.keys() - required - optional))
    if wrong:
        raise ValueError(f"{place}: missing or unknown fields {wrong}")


def _object(name: str, value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{name} must be an object")
    return value


def _number(name: str, value: object) -> float:
    # A Boolean is an integer in Python and would pass as 1.
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{name} is not a number")
    try:
        return float(value)
    except OverflowError as error:
        raise ValueError(f"{name} is too large") from error


def _seed(name: str, content: Mapping[str, object]) -> int:
    value = content[name]
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a whole number that is not negative")
    return value


def _time(name: str, value: object) -> datetime:
    if isinstance(value, str) and RFC_3339.fullmatch(value):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            pass
    raise ValueError(f"{name}: {value!r} is not a time stamp with an offset as in RFC 3339")
