"""CPU demo that runs the idle battery and the price rule on a constructed day.

The values are invented and describe no real building or tariff. The two strategies end with
different stored energy, so their costs are shown side by side and are not compared.
"""

import tempfile
from pathlib import Path

from digitaltwinrl.adapters.jsonl import JsonlEpisodeLog
from digitaltwinrl.application import run_case
from digitaltwinrl.bootstrap import load_controllers, load_scenario
from digitaltwinrl.domain.controller import Controller, Setting, fit_thresholds
from digitaltwinrl.domain.episode import summarise

FIXTURES = Path(__file__).resolve().parents[1] / "data/fixtures/reference-days"


def main(folder: Path) -> None:
    """Determine the price limits on the training day and run both strategies on the test day."""
    training, test = (load_scenario(FIXTURES / f"{name}.json") for name in ("train", "test"))
    thresholds = fit_thresholds([training], low_share=0.25, high_share=0.75)
    print(
        f"Limits from training until {thresholds.trained_until_utc:%Y-%m-%d %H:%M} UTC  "
        f"low {thresholds.low_eur_kwh:.4f}, high {thresholds.high_eur_kwh:.4f} EUR/kWh"
    )
    classes = load_controllers()

    def rule(setting: Setting) -> Controller:
        return classes["rule@1"](setting, thresholds)

    for name, create in (("idle@1", classes["idle@1"]), ("rule@1", rule)):
        summary = summarise(run_case(test, create, JsonlEpisodeLog(folder / "episodes.jsonl")))
        if summary.cost_eur is None:
            raise SystemExit(f"{name} failed")
        print(
            f"{name}  cost {summary.cost_eur:.4f} EUR, stored at the end "
            f"{summary.terminal_kwh:.3f} kWh, interventions {summary.interventions}"
        )
    print("The stored energy differs, so the difference in cost is no result")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as name:
        main(Path(name))
