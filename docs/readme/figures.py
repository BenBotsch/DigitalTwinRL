r"""Draw the reference function `battery_step` on a constructed request profile.

The profile is artificial. It asks for more than the power limit and runs the battery into its
upper and lower energy bound. Run it from the repository root:

    uv run --with "figurekit @ git+https://github.com/BenBotsch/FigureKit@d3040f8" \
        python docs/readme/figures.py
"""

import json
from collections.abc import Callable
from functools import partial
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import figkit
import matplotlib.pyplot as plt
from matplotlib.figure import Figure

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
STEP_H = 0.25
BOUNDS_KWH = (1.0, 9.0)
INITIAL_KWH = 5.0
# Requested power in kW per quarter hour, positive values charge the battery.
REQUESTS_KW = (5.0,) * 8 + (0.0,) * 2 + (-3.0,) * 4 + (-6.0,) * 8 + (2.0,) * 2


def load_battery_step() -> Callable:
    """Return `battery_step` of `examples/`, which also runs the assertions of that file."""
    spec = spec_from_file_location("battery_step", ROOT / "examples" / "battery_step.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.battery_step


def measure() -> dict[str, object]:
    """Run the profile step by step and return requested power, executed power and energy."""
    battery_step = load_battery_step()
    energy = INITIAL_KWH
    steps = []
    for request in REQUESTS_KW:
        after, executed = battery_step(energy, request, dt=STEP_H)
        steps.append(
            {
                "energy_before_kwh": energy,
                "requested_kw": request,
                "executed_kw": executed + 0.0,  # no negative zero in the result file
                "energy_after_kwh": after,
            }
        )
        energy = after
    scenario = json.loads((ROOT / "examples" / "scenario.json").read_text(encoding="utf-8"))
    start = scenario["battery"]["initial_kwh"]
    after, executed = battery_step(start, scenario["action"]["requested_kw"], dt=STEP_H)
    worked = {
        "energy_before_kwh": start,
        "requested_kw": scenario["action"]["requested_kw"],
        "executed_kw": executed,
        "energy_after_kwh": after,
    }
    return {
        "step_h": STEP_H,
        "bounds_kwh": BOUNDS_KWH,
        "worked_step": worked,
        "profile": steps,
    }


def draw(results: dict, theme: figkit.Theme) -> Figure:
    """Return the requested and executed power above the stored energy."""
    steps = results["profile"]
    hours = [index * results["step_h"] for index in range(len(steps) + 1)]
    requested = [step["requested_kw"] for step in steps]
    executed = [step["executed_kw"] for step in steps]
    energy = [
        steps[0]["energy_before_kwh"],
        *(step["energy_after_kwh"] for step in steps),
    ]

    figure, (power, stored) = plt.subplots(2, 1, figsize=(6.4, 4.4), sharex=True)
    power.stairs(requested, hours, baseline=None, color=theme.muted, lw=2,
                 ls=(0, (5, 3)), label="Requested")  # fmt: skip
    power.stairs(executed, hours, baseline=None, color=theme.series[0], lw=2, label="Executed")
    power.set_ylim(-7, 6)
    power.set_yticks([-6, -4, 0, 4])
    power.set_ylabel("Power in kW")

    stored.plot(hours, energy, color=theme.series[0], lw=2)
    # The labels sit where the energy line does not pass their bound.
    lower, upper = results["bounds_kwh"]
    for bound, x, side in ((lower, 0.1, "left"), (upper, hours[-1], "right")):
        stored.axhline(bound, color=theme.muted, lw=1.2, ls=(0, (2, 2)))
        stored.text(
            x, bound + 0.35, f"bound {bound:g} kWh", ha=side, va="bottom",
            color=theme.secondary, fontsize=theme.type.annotation,
        )  # fmt: skip
    stored.set_ylim(0, 11)
    stored.set_yticks([1, 5, 9])
    stored.set_ylabel("Energy in kWh")
    stored.set_xlabel("Hours")
    stored.set_xlim(0, hours[-1])
    for axis in (power, stored):
        figkit.grid(axis, "y")
    figkit.title(power, "Constructed battery profile", theme)
    figkit.legend_top(power)
    return figure


def main() -> None:
    """Write `results.json` and the figure in a light and a dark version."""
    results = measure()
    (OUT / "results.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    figkit.render(OUT, "results", partial(draw, results), outputs=(figkit.SVG,))


if __name__ == "__main__":
    main()
