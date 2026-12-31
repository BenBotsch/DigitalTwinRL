"""Constructed scenarios for the tests."""

import json
from copy import deepcopy
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from random import Random
from typing import Any, Self

from digitaltwinrl.domain.controller import Setting
from digitaltwinrl.domain.episode import Observation

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "data/fixtures/doubled-hour"
CONTENT: dict[str, Any] = json.loads((FIXTURE / "scenario.json").read_text(encoding="utf-8"))
QUARTER = timedelta(minutes=15)


def content(**changes: Any) -> dict[str, Any]:
    """Return a new copy of the fixture with changed fields."""
    return {**deepcopy(CONTENT), **changes}


def local_day(first_utc: datetime, steps: int, change_utc: datetime, before: int, after: int):
    """Return the time stamps of one local day in which the offset from UTC changes."""
    times = [first_utc + QUARTER * number for number in range(steps)]
    return [
        time.astimezone(timezone(timedelta(hours=before if time < change_utc else after)))
        for time in times
    ]


# The local days on which the clocks change in Germany.
SPRING = local_day(
    datetime(2026, 3, 28, 23, tzinfo=UTC), 92, datetime(2026, 3, 29, 1, tzinfo=UTC), 1, 2
)
AUTUMN = local_day(
    datetime(2026, 10, 24, 22, tzinfo=UTC), 100, datetime(2026, 10, 25, 1, tzinfo=UTC), 2, 1
)


def series(times: list[datetime]) -> dict[str, Any]:
    """Return a scenario with one tick per time stamp."""
    tick = CONTENT["ticks"][0]
    return content(
        clock_utc=times[0].astimezone(UTC).isoformat().replace("+00:00", "Z"),
        ticks=[{**tick, "time": time.isoformat()} for time in times],
    )


class RandomController:
    """Strategy without skill that notes every tick at which it decides."""

    id = "random@1"

    def __init__(self, stop_at: int | None = None) -> None:
        self.ticks: list[int] = []
        self.stop_at = stop_at

    def __call__(self, setting: Setting) -> Self:
        """Take the place of the class, so that a test keeps the object."""
        return self

    def act(self, observation: Observation, *, seed: int) -> float:
        if observation.tick == self.stop_at:
            raise KeyboardInterrupt
        self.ticks.append(observation.tick)
        return Random(seed).uniform(-5.0, 5.0)
