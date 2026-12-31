"""CPU demo that runs the idle battery and the price rule on a constructed day.

The values are invented and describe no real building or tariff. On its own, the price rule
uses up the initial energy, and the comparison is blocked. With the return to the initial energy
both strategies are comparable, but the difference is still no result about a real building.
"""

import tempfile
from collections.abc import Callable
from pathlib import Path

from digitaltwinrl.adapters.jsonl import JsonlEpisodeLog
from digitaltwinrl.application import InvalidComparisonError, compare_costs, run_case
from digitaltwinrl.bootstrap import load_controllers, load_scenario
from digitaltwinrl.domain.controller import Controller, ReturnController, Setting, fit_thresholds
from digitaltwinrl.domain.episode import TerminalRule, summarise

FIXTURES = Path(__file__).resolve().parents[1] / "data/fixtures/reference-days"
# The values of `terminal` in protocols/twin.battery/v1/protocol.yaml.
TERMINAL = TerminalRule(target_kwh=5.0, tolerance_kwh=1e-6)


def main(folder: Path) -> None:
    """Determine the price limits on the training day and run both strategies on the test day."""
    training, test = (load_scenario(FIXTURES / f"{name}.json") for name in ("train", "test"))
    thresholds = fit_thresholds([training], low_share=0.25, high_share=0.75)
    print(
        f"Limits from training until {thresholds.trained_until_utc:%Y-%m-%d %H:%M} UTC  "
        f"low {thresholds.low_eur_kwh:.4f}, high {thresholds.high_eur_kwh:.4f} EUR/kWh"
    )
    classes = load_controllers("idle@1", "rule@1")

    def rule(setting: Setting) -> Controller:
        return classes["rule@1"](setting, thresholds)

    def returning(create: Callable[[Setting], Controller]) -> Callable[[Setting], Controller]:
        return lambda setting: ReturnController(create(setting), setting, TERMINAL.target_kwh)

    log = JsonlEpisodeLog(folder / "episodes.jsonl")
    runs = {}
    for name, create in {
        "idle@1": classes["idle@1"],
        "rule@1": rule,
        "idle@1 with return": returning(classes["idle@1"]),
        "rule@1 with return": returning(rule),
    }.items():
        runs[name] = run_case(test, create, log)
        summary = summarise(runs[name])
        if summary.cost_eur is None:
            raise SystemExit(f"{name} failed")
        print(
            f"{name}  cost {summary.cost_eur:.4f} EUR, stored at the end "
            f"{summary.terminal_kwh:.3f} kWh, interventions {summary.interventions}"
        )
    try:
        compare_costs(TERMINAL, [runs["idle@1"]], [runs["rule@1"]])
    except InvalidComparisonError as error:
        print(f"Blocked: {error}")
    else:
        raise SystemExit("the comparison with unequal terminal energy was not blocked")
    (pair,) = compare_costs(TERMINAL, [runs["idle@1 with return"]], [runs["rule@1 with return"]])
    print(f"Difference with equal terminal energy {pair.difference_eur:.4f} EUR, invented data")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as name:
        main(Path(name))
