"""Records of episodes in one file, with one line per tick.

Amounts of money are decimal strings without rounding, and time stamps are in UTC.
"""

import json
from dataclasses import asdict, fields
from datetime import datetime
from pathlib import Path
from typing import Any

from ...domain.constraints import ConstraintEvent, Limit
from ...domain.episode import Measurement, Observation, StepRecord
from ...domain.tariff import ForecastSeries, ForecastVintage, StepCost
from .strict import parse_object

SCHEMA = "step-record@2"
START = f'{{"schema_rev":"{SCHEMA}"'.encode()


class JsonlEpisodeLog:
    """Log for one writer at a time.

    A line without its end is the rest of an interrupted write. It counts as not written and is
    replaced by the next record. Reading never changes the file.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._ticks: dict[str, int] = {}
        self._size: int | None = None  # Size of the file at the last access, None before it.
        self._complete = 0  # Size of the lines that were written to their end.

    def read(self, episode: str) -> tuple[StepRecord, ...]:
        """Return the records of one episode after a check of the whole file.

        Raises:
            ValueError: If a line is damaged, or a tick is missing or repeated.
        """
        data = self._path.read_bytes() if self._path.exists() else b""
        *lines, rest = data.split(b"\n")
        if not (rest.startswith(START) or START.startswith(rest)):
            raise ValueError(f"{self._path} ends with a line that is no step record")
        ticks: dict[str, int] = {}
        records = []
        for number, line in enumerate(lines, start=1):
            try:
                record = _decode(line)
                _check_next(record, ticks)
            except (ArithmeticError, AttributeError, KeyError, TypeError, ValueError) as error:
                raise ValueError(f"{self._path}, line {number}: {error}") from error
            ticks[record.episode] = record.tick + 1
            if record.episode == episode:
                records.append(record)
        self._ticks, self._size, self._complete = ticks, len(data), len(data) - len(rest)
        return tuple(records)

    def append(self, record: StepRecord) -> None:
        """Write the record of the next tick.

        Raises:
            ValueError: If the tick is not the next one of its episode.
            RuntimeError: If something else has changed the file since the last access.
        """
        if self._size is None:
            self.read(record.episode)
        _check_next(record, self._ticks)
        size = self._path.stat().st_size if self._path.exists() else 0
        if size != self._size:
            raise RuntimeError(f"{self._path} was changed by another writer")
        line = _encode(record) + b"\n"
        with self._path.open("r+b" if self._path.exists() else "xb") as file:
            file.truncate(self._complete)
            file.seek(self._complete)
            file.write(line)
        self._complete += len(line)
        self._size = self._complete
        self._ticks[record.episode] = record.tick + 1


def _check_next(record: StepRecord, ticks: dict[str, int]) -> None:
    expected = ticks.get(record.episode, 0)
    if record.tick != expected:
        raise ValueError(f"{record.episode}: expected tick {expected}, got {record.tick}")


def _encode(record: StepRecord) -> bytes:
    row = {"schema_rev": SCHEMA, **asdict(record)}
    del row["observation"]["tick"]  # The record contains it already.
    row["observation"]["time_utc"] = _utc(record.observation.time_utc)
    forecast = record.observation.forecast
    if forecast:
        row["observation"]["forecast"]["issued_at"] = _utc(forecast.issued_at)
        row["observation"]["forecast"]["available_at"] = _utc(forecast.available_at)
    row["reward_eur"] = repr(record.reward_eur)
    if record.cost:
        row["cost"] = {name: repr(value) for name, value in asdict(record.cost).items()}
    return json.dumps(row, separators=(",", ":"), allow_nan=False).encode()


def _decode(line: bytes) -> StepRecord:
    row = parse_object(line)
    seen, cost, event = row["observation"], row["cost"], row["event"]
    record = StepRecord(
        **{
            **{field.name: row[field.name] for field in fields(StepRecord)},
            "observation": _observation(row["tick"], seen),
            "cost": cost and StepCost(**{name: float(value) for name, value in cost.items()}),
            "reward_eur": float(row["reward_eur"]),
            "event": event and _event(event),
        }
    )
    # The program wrote the line itself, so any other field, type or notation is a damage.
    if _encode(record) != line:
        raise ValueError("the line is not in the form of a step record")
    return record


def _observation(tick: int, seen: dict[str, Any]) -> Observation:
    measurements = {name: Measurement(**entry) for name, entry in seen["measurements"].items()}
    time, forecast = datetime.fromisoformat(seen["time_utc"]), seen["forecast"]
    return Observation(
        **{
            **seen,
            "tick": tick,
            "time_utc": time,
            "measurements": measurements,
            "forecast": forecast and _forecast(forecast),
        }
    )


def _forecast(vintage: dict[str, Any]) -> ForecastVintage:
    return ForecastVintage(
        **{
            **vintage,
            "issued_at": datetime.fromisoformat(vintage["issued_at"]),
            "available_at": datetime.fromisoformat(vintage["available_at"]),
            "targets": tuple(
                ForecastSeries(**{**series, "values": tuple(series["values"])})
                for series in vintage["targets"]
            ),
        }
    )


def _utc(time: datetime) -> str:
    return time.isoformat().replace("+00:00", "Z")


def _event(event: dict[str, Any]) -> ConstraintEvent:
    conflict = event["conflict"]
    return ConstraintEvent(
        **{
            **event,
            "cause": Limit(event["cause"]),
            "conflict": None if conflict is None else Limit(conflict),
        }
    )
