"""Loading of the training plan and of the scenarios that belong to it."""

import json
from collections.abc import Mapping
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Any

from ..adapters.jsonl import parse_object
from ..adapters.synthetic import synthetic_weeks
from ..domain.episode import Scenario
from ..domain.training import PARTITIONS, ScenarioCase, TrainingPlan
from .scenario import parse_scenario

INDEX_SCHEMA = "scenario-index@1"
SPLIT_ID = "synthetic-weeks-blocks"
METHOD = "scenario_block@1"
CASE_FIELDS = ("id", "block", "building", "weather", "start_utc", "end_utc", "sha256")


def synthetic_scenarios() -> tuple[Scenario, ...]:
    """Return the scenarios of all constructed weeks in the order of the index."""
    return tuple(parse_scenario(week.content) for week in synthetic_weeks())


def synthetic_cases() -> tuple[ScenarioCase, ...]:
    """Return the origin of each constructed week in the order of the index."""
    cases = []
    for week, scenario in zip(synthetic_weeks(), synthetic_scenarios(), strict=True):
        spec = scenario.spec
        cases.append(
            ScenarioCase(
                id=scenario.id,
                block=week.block,
                building=week.building,
                weather=week.weather,
                start_utc=spec.start_utc,
                end_utc=spec.start_utc + timedelta(hours=len(spec.ticks) * spec.step_hours),
                sha256=scenario.sha256,
            )
        )
    return tuple(cases)


def index_content(cases: tuple[ScenarioCase, ...]) -> dict[str, Any]:
    """Return the content of the index file."""
    rows = [{name: _json(getattr(case, name)) for name in CASE_FIELDS} for case in cases]
    return {"schema_rev": INDEX_SCHEMA, "cases": rows}


def plan_content(plan: TrainingPlan, dataset_sha256: str) -> dict[str, Any]:
    """Return the content of `splits.json`.

    `split` is a `SplitManifest` of ResearchKit. The other values have no field there.
    """
    content = {
        "dataset_digest": dataset_sha256,
        "method": METHOD,
        "seed": 0,  # The split follows from the order of time and draws nothing.
        "partitions": {name: sorted(plan.partitions[name]) for name in sorted(PARTITIONS)},
        "exclusions": [
            {"group": block, "reason": reason} for block, reason in sorted(plan.exclusions.items())
        ],
    }
    return {
        "split": {"id": SPLIT_ID, **content, "digest": _digest(content)},
        "largest_window_hours": plan.largest_window / timedelta(hours=1),
        "pilot_seeds": list(plan.seeds),
    }


def load_training_plan(splits: Path, index: Path) -> TrainingPlan:
    """Read the split and the index of its cases and check both completely.

    Raises:
        ValueError: If a field is missing, unknown or invalid, if a digest does not match or
            if the split shares data between its partitions.
    """
    data = index.read_bytes()
    rows, content = parse_object(data), parse_object(splits.read_bytes())
    try:
        cases = tuple(_case(row) for row in rows["cases"])
        split = content["split"]
        plan = TrainingPlan(
            cases=cases,
            partitions={name: tuple(blocks) for name, blocks in split["partitions"].items()},
            exclusions={entry["group"]: entry["reason"] for entry in split["exclusions"]},
            largest_window=timedelta(hours=content["largest_window_hours"]),
            seeds=tuple(content["pilot_seeds"]),
        )
    except (AttributeError, KeyError, TypeError) as error:
        raise ValueError(f"the training plan has a missing or malformed field: {error}") from error
    # Writing the plan again finds every unknown field and every wrong digest.
    if _text(index_content(cases)) != _text(rows):
        raise ValueError(f"{index.name} contains unknown or malformed fields")
    if _text(plan_content(plan, sha256(data).hexdigest())) != _text(content):
        raise ValueError(f"{splits.name} contains unknown or malformed fields or a wrong digest")
    return plan


def _case(row: Mapping[str, str]) -> ScenarioCase:
    times = {name: datetime.fromisoformat(row[name]) for name in ("start_utc", "end_utc")}
    texts = {name: row[name] for name in CASE_FIELDS if name not in times}
    return ScenarioCase(**texts, **times)  # type: ignore[arg-type]


def _json(value: object) -> object:
    return value.isoformat().replace("+00:00", "Z") if isinstance(value, datetime) else value


def _text(content: object) -> str:
    """Return the canonical JSON of ResearchKit."""
    return json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _digest(content: object) -> str:
    return sha256(_text(content).encode()).hexdigest()
