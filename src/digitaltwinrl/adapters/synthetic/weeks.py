"""Constructed weeks of quarter hours for the training protocol.

Load, generation and tariff are invented. They have the rough form of a household with
photovoltaics and a price that depends on the time, and they describe no real building.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from random import Random

FIRST_UTC = datetime(2025, 3, 3, tzinfo=UTC)  # A Monday.
STEP = timedelta(minutes=15)
DAYS, STEPS_PER_DAY = 7, 96
# Buildings of each week. A week between two partitions keeps the buildings of the earlier one.
BUILDINGS = (
    *(("a", "b"), ("c", "d")) * 4, ("a", "b"),
    *(("e", "f"),) * 3,
    *(("g", "h"),) * 4,
)  # fmt: skip
# Values for each hour in UTC.
LOAD_KW = (
    0.25, 0.22, 0.20, 0.20, 0.22, 0.35, 0.60, 0.70, 0.50, 0.40, 0.45, 0.60,
    0.55, 0.40, 0.40, 0.50, 0.80, 1.10, 1.20, 1.00, 0.80, 0.60, 0.40, 0.30,
)  # fmt: skip
PRICE_EUR_KWH = (
    0.26, 0.25, 0.24, 0.24, 0.25, 0.29, 0.34, 0.35, 0.32, 0.28, 0.25, 0.23,
    0.22, 0.22, 0.24, 0.28, 0.34, 0.39, 0.41, 0.38, 0.34, 0.31, 0.29, 0.27,
)  # fmt: skip
SELL_EUR_KWH = 0.08
SUNRISE, SUNSET = 5 * 4, 18 * 4  # Steps of the day.


@dataclass(frozen=True, slots=True)
class SyntheticWeek:
    """One building in one week.

    Attributes:
        block: Name of the week. All buildings of a week share weather and tariff.
        building: Name of the building.
        weather: Name of the weather.
        content: Scenario file in the format `scenario@1`.
    """

    block: str
    building: str
    weather: str
    content: bytes


def synthetic_weeks() -> tuple[SyntheticWeek, ...]:
    """Return all weeks in the order of time, with the same bytes on every platform.

    The calculation uses only basic arithmetic and rounds its results, because the digits of
    a sine or a logarithm can differ between platforms.
    """
    return tuple(
        _week(number, building)
        for number, buildings in enumerate(BUILDINGS)
        for building in buildings
    )


def _week(number: int, letter: str) -> SyntheticWeek:
    start = FIRST_UTC + number * DAYS * timedelta(days=1)
    block, weather = f"week-{start.date().isoformat()}", f"weather-{number + 1:02}"
    building = f"building-{letter}"
    size, own = _random(building), _random(f"{block}:{building}")
    load_scale, peak_kw = 0.8 + 0.5 * size.random(), 3.0 + 3.0 * size.random()
    sun, day_prices = _sun(weather, number), _day_prices(block)
    ticks = []
    for step in range(DAYS * STEPS_PER_DAY):
        day, quarter = divmod(step, STEPS_PER_DAY)
        load_kw = load_scale * LOAD_KW[quarter // 4] * (0.7 + 0.6 * own.random())
        load_kw *= 1.2 if day >= 5 else 1.0
        if own.random() < 0.03:  # A large appliance runs for one step.
            load_kw += 2.0
        ticks.append(
            {
                "time": _text(start + step * STEP),
                "load_kw": round(load_kw, 3),
                "pv_kw": round(peak_kw * sun[step], 3),
                "buy_eur_kwh": round(day_prices[day] * PRICE_EUR_KWH[quarter // 4], 4),
                "sell_eur_kwh": SELL_EUR_KWH,
            }
        )
    scenario = {
        "schema_rev": "scenario@1",
        "scenario_id": f"{block}.{building}",
        "clock_utc": _text(start),
        "step_hours": 0.25,
        "battery": {
            "min_kwh": 1, "max_kwh": 9, "initial_kwh": 5, "max_kw": 4,
            "eta_charge": 0.95, "eta_discharge": 0.95,
        },
        "limits": {"max_import_kw": 11, "max_export_kw": 10, "max_ramp_kw_per_h": None},
        "costs": {"wear_eur_kwh": 0.02, "intervention_eur_kwh": 0.2, "failure_eur": 10},
        "ticks": ticks,
        "following": None,
        # The simulated error of a forecast follows from this seed, so no two cases share it.
        "scenario_seed": 100 * number + ord(letter) - ord("a"),
        "policy_seed": 0,
    }  # fmt: skip
    content = json.dumps(scenario, separators=(",", ":")).encode()
    return SyntheticWeek(block, building, weather, content)


def _sun(weather: str, number: int) -> Sequence[float]:
    """Return the share of the peak power for each step. It rises slowly over the weeks."""
    random = _random(weather)
    season = 0.6 + 0.02 * number
    shares = []
    for _ in range(DAYS):
        clear = 0.15 + 0.85 * random.random()
        for quarter in range(STEPS_PER_DAY):
            passing = 0.8 + 0.2 * random.random()
            height = 4 * (quarter - SUNRISE) * (SUNSET - quarter) / (SUNSET - SUNRISE) ** 2
            shares.append(season * clear * passing * max(0.0, height))
    return shares


def _day_prices(block: str) -> Sequence[float]:
    random = _random(f"{block}:tariff")
    return [0.8 + 0.4 * random.random() for _ in range(DAYS)]


def _random(seed: str) -> Random:
    return Random(int.from_bytes(sha256(seed.encode()).digest()))


def _text(time: datetime) -> str:
    return time.isoformat().replace("+00:00", "Z")
