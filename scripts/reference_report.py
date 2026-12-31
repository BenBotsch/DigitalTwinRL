"""Run the reference strategies and the oracle on a constructed day and write the report.

The JSON file contains all values without rounding, and the Markdown file is made from it. The
data is invented, so the report shows the mechanics and is no result about a real building.
"""

import json
import tempfile
from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path
from statistics import fmean
from typing import Any

from digitaltwinrl.adapters.highs import Oracle
from digitaltwinrl.adapters.jsonl import JsonlEpisodeLog
from digitaltwinrl.adapters.synthetic import SyntheticForecast
from digitaltwinrl.application import calculate_regrets, compare_costs, run_case, with_forecasts
from digitaltwinrl.bootstrap import load_controllers, load_scenario
from digitaltwinrl.domain.controller import Controller, ReturnController, Setting, fit_thresholds
from digitaltwinrl.domain.episode import StepRecord, TerminalRule, summarise

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "data/fixtures/reference-days"
NAME = "reference-controllers"
# The values of `terminal` in protocols/twin.battery/v1/protocol.yaml.
TERMINAL = TerminalRule(target_kwh=5.0, tolerance_kwh=1e-6)
# Chosen for the demonstration before the first run and not tuned. A study has to fix its own.
LOW_SHARE, HIGH_SHARE = 0.25, 0.75
FORECAST_ERROR, HORIZON_STEPS = 0.2, 24
METRICS = ("total_cost_eur@1", "energy_cost_eur@1", "peak_import_kw@1", "throughput_kwh@1",
           "interventions@1", "violations@1")  # fmt: skip


def measure(folder: Path) -> dict[str, Any]:
    """Run all episodes with their records in `folder` and return the values of the report."""
    training, plain = (load_scenario(FIXTURES / f"{name}.json") for name in ("train", "test"))
    port = SyntheticForecast(plain, error=FORECAST_ERROR, horizon_steps=HORIZON_STEPS)
    test = with_forecasts(plain, port)
    thresholds = fit_thresholds([training], low_share=LOW_SHARE, high_share=HIGH_SHARE)
    # A missing kWh at the end of a plan is worth the mean price of the training day.
    weight = round(fmean(tick.buy_eur_kwh for tick in training.spec.ticks), 4)
    classes = load_controllers("idle@1", "rule@1", "mpc@1")
    creates: dict[str, Callable[[Setting], Controller]] = {
        "D0": classes["idle@1"],
        "D1": lambda setting: classes["rule@1"](setting, thresholds),
        "D2": lambda setting: classes["mpc@1"](
            setting, target_kwh=TERMINAL.target_kwh, terminal_eur_kwh=weight
        ),
    }
    log = JsonlEpisodeLog(folder / "episodes.jsonl")

    def returning(create: Callable[[Setting], Controller]) -> tuple[StepRecord, ...]:
        return run_case(
            test, lambda given: ReturnController(create(given), given, TERMINAL.target_kwh), log
        )

    runs = {name: returning(create) for name, create in creates.items()}
    oracle = run_case(test, lambda given: Oracle(given, test, target_kwh=TERMINAL.target_kwh), log)
    regrets = calculate_regrets(test, TERMINAL, oracle, list(runs.values()))
    strategies = {}
    for (name, records), regret in zip(runs.items(), regrets, strict=True):
        (pair,) = compare_costs(TERMINAL, [runs["D0"]], [records]) if name != "D0" else (None,)
        strategies[name] = {
            "id": regret.strategy,
            **_values(records),
            "difference_to_d0_eur": None if pair is None else pair.difference_eur,
        }
    return {
        "command": "uv run python scripts/reference_report.py",
        "data": "constructed",
        "episodes": 1,
        "scenario": {"id": test.id, "sha256": test.sha256, "steps": len(test.spec.ticks)},
        "training_sha256": training.sha256,
        "forecast": {"error": FORECAST_ERROR, "horizon_steps": HORIZON_STEPS},
        "packages": {name: version(name) for name in ("highspy", "pyomo")},
        "strategies": strategies,
        "oracle": {"id": oracle[0].episode.split("/")[1], **_values(oracle)},
        "regret_eur": {name: regret.regret_eur for name, regret in zip(runs, regrets, strict=True)},
    }


def _values(records: tuple[StepRecord, ...]) -> dict[str, float | None]:
    summary = summarise(records)
    metrics = summary.metrics()
    return {**{name: metrics[name] for name in METRICS}, "terminal_kwh": summary.terminal_kwh}


def render(result: dict[str, Any]) -> str:
    """Return the report as Markdown. It depends on the values of the JSON file only."""
    scenario, forecast = result["scenario"], result["forecast"]
    head = (
        "Total cost in EUR | Energy cost in EUR | Peak import in kW | Throughput in kWh | "
        "Interventions | Violations | Energy at the end in kWh"
    )

    def row(values: dict[str, Any]) -> str:
        cells = [f"{values[name]:.4f}" for name in METRICS[:4]]
        cells += [f"{values[name]:.0f}" for name in METRICS[4:]]
        return " | ".join([*cells, f"{values['terminal_kwh']:.4f}"])

    lines = [
        "# Reference strategies and oracle",
        "",
        "> The data is invented. The report shows that the comparison works and supports no "
        "statement about a real building, a tariff or the order of the strategies.",
        "",
        f"`{result['command']}` writes this file and [{NAME}.json]({NAME}.json) with all values "
        f"without rounding. The scenario `{scenario['id']}` has {scenario['steps']} steps and the "
        f"digest `{scenario['sha256'][:12]}`. There is one episode, so there is no spread and no "
        "interval.",
        "",
        "## Strategies",
        "",
        "All strategies got the same forecast. Its simulated relative error after 24 hours is "
        f"{forecast['error']}, and it covers {forecast['horizon_steps']} steps. The strategies "
        "are listed in the order of the study plan and not by their cost.",
        "",
        f"| Strategy | {head} | Difference to D0 in EUR |",
        "|---|" + "---:|" * 8,
    ]
    for name, values in result["strategies"].items():
        change = values["difference_to_d0_eur"]
        shown = "none" if change is None else f"{change:.4f}"
        lines.append(f"| {name} | {row(values)} | {shown} |")
    lines += ["", "| Strategy | ID |", "|---|---|"]
    lines += [f"| {name} | `{values['id']}` |" for name, values in result["strategies"].items()]
    lines += [
        "",
        "## Oracle",
        "",
        f"`{result['oracle']['id']}` knows every value of the episode in advance. It is an "
        "optimistic bound under the same limits, costs and terminal energy. It is no strategy and "
        "takes no part in the comparison above.",
        "",
        f"| {head} |",
        "|" + "---:|" * 7,
        f"| {row(result['oracle'])} |",
        "",
        "The regret is the total cost of a strategy minus the total cost of the oracle.",
        "",
        "| Strategy | Regret in EUR |",
        "|---|---:|",
    ]
    lines += [f"| {name} | {value:.4f} |" for name, value in result["regret_eur"].items()]
    packages = " and ".join(f"{name} {number}" for name, number in result["packages"].items())
    lines += [
        "",
        "## Limits",
        "",
        "- One constructed day is no evidence for a difference between strategies.",
        "- The shares of D1, the terminal weight of D2 and the forecast error were chosen for this "
        "demonstration. They are not tuned and not fixed for a study.",
        f"- The values were calculated with {packages}. The plan of D2 can have several solutions "
        "with the same planned cost, so another version of the solver can lead to other costs of "
        "D2.",
        "- The regret contains the missing knowledge of the future. It is therefore no saving that "
        "a better strategy could reach.",
        "",
    ]
    return "\n".join(lines)


def main(folder: Path) -> None:
    """Write both files of the report."""
    result = measure(folder)
    reports = ROOT / "reports"
    text = json.dumps(result, indent=2, allow_nan=False) + "\n"
    (reports / f"{NAME}.json").write_text(text, encoding="utf-8", newline="\n")
    (reports / f"{NAME}.md").write_text(render(result), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as name:
        main(Path(name))
