"""Contract that every strategy has to meet, whatever its method is."""

from collections.abc import Callable, Sequence
from dataclasses import replace
from itertools import product
from math import isfinite
from pathlib import Path

from digitaltwinrl.adapters.synthetic import SyntheticForecast
from digitaltwinrl.application import run_case, with_forecasts
from digitaltwinrl.bootstrap import load_scenario
from digitaltwinrl.domain.controller import Controller, Setting
from digitaltwinrl.domain.episode import MEASUREMENTS, Observation, Scenario, StepRecord
from digitaltwinrl.domain.tariff import PeakCharge

FIXTURES = Path(__file__).resolve().parents[2] / "data/fixtures"
CASES = ("reference-days/test.json", "doubled-hour/scenario.json")


class MemoryLog:
    """Episode log without a file."""

    def __init__(self) -> None:
        self.records: list[StepRecord] = []

    def read(self, episode: str) -> tuple[StepRecord, ...]:
        return tuple(record for record in self.records if record.episode == episode)

    def append(self, record: StepRecord) -> None:
        self.records.append(record)


def contract_problems(name: str, create: Callable[[Setting], Controller]) -> list[str]:
    """Return every rule that the strategy breaks. `name` is its approved name and version."""
    problems: list[str] = []
    for case in CASES:
        plain = load_scenario(FIXTURES / case)
        port = SyntheticForecast(plain, error=0.2, horizon_steps=8)
        known = with_forecasts(plain, port)
        charge = replace(known.costs, peak_charge=PeakCharge(eur_kw=2.0, previous_kw=1.0))
        for text, scenario in (
            ("", plain),
            (" with forecast", known),
            (" with forecast and peak charge", replace(known, costs=charge)),
        ):
            records = run_case(scenario, create, MemoryLog())
            found = _check(name, create, scenario, records)
            problems += [f"{case}{text}: {problem}" for problem in found]
    return problems


def _check(
    name: str,
    create: Callable[[Setting], Controller],
    scenario: Scenario,
    records: Sequence[StepRecord],
) -> list[str]:
    problems = []
    setting = Setting.of(scenario)
    controller = create(setting)
    if controller.id != name and not controller.id.startswith(f"{name}_"):
        problems.append(f"the ID {controller.id!r} does not start with {name}")

    # The same questions in another order, and each one of a new object as well.
    seen = [*(record.observation for record in records), *_unusual(records[0].observation)]
    copies = [replace(entry, measurements=dict(entry.measurements)) for entry in seen]
    answers = [create(setting).act(observation, seed=7) for observation in seen]
    if not all(isfinite(answer) for answer in answers):
        problems.append("a request is not finite")
    backwards = [controller.act(observation, seed=7) for observation in reversed(seen)]
    if backwards[::-1] != answers:
        problems.append("a request depends on earlier questions")
    if seen != copies:
        problems.append("the observation was changed")

    # A different future must not change a decision before it. The forecast stays the same.
    ticks = scenario.spec.ticks
    middle = len(ticks) // 2
    later = [
        replace(tick, load_kw=0.0, pv_kw=0.5, buy_eur_kwh=-tick.buy_eur_kwh, sell_eur_kwh=-1.0)
        for tick in ticks[middle:]
    ]
    other = replace(scenario, spec=replace(scenario.spec, ticks=(*ticks[:middle], *later)))
    changed = run_case(other, create, MemoryLog())
    if [row.requested_kw for row in changed[:middle]] != [
        row.requested_kw for row in records[:middle]
    ]:
        problems.append("a request depends on later values")
    return problems


def _unusual(observation: Observation) -> list[Observation]:
    """Return states with missing values or forecast, outages and an empty or full battery."""
    result = []
    for missing in ((), *((name,) for name in MEASUREMENTS), MEASUREMENTS):
        measurements = {
            name: replace(value, value=None, current=False) if name in missing else value
            for name, value in observation.measurements.items()
        }
        for energy, battery, grid in product((1.0, 9.0), (True, False), (True, False)):
            for forecast in dict.fromkeys((observation.forecast, None)):
                result.append(
                    replace(
                        observation, measurements=measurements, energy_kwh=energy,
                        battery_available=battery, grid_available=grid, forecast=forecast,
                    )
                )  # fmt: skip
    return result
