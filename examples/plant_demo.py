"""CPU demo that runs the worked step of `scenario.json` with the installed package."""

import json
from pathlib import Path

from digitaltwinrl.bootstrap import create_plant


def main() -> None:
    """Execute the step and print the energy and the power."""
    path = Path(__file__).with_name("scenario.json")
    scenario = json.loads(path.read_text(encoding="utf-8"))
    battery, seen = dict(scenario["battery"]), scenario["observation"]
    energy_kwh = battery.pop("initial_kwh")
    step = create_plant(battery).step(
        energy_kwh,
        scenario["action"]["requested_kw"],
        net_load_kw=seen["load_kw"] - seen["pv_kw"],
        step_hours=scenario["step_hours"],
    )
    print(
        f"Battery power  requested {step.requested_kw:.2f} kW, executed {step.executed_kw:.2f} kW"
    )
    print(f"Stored energy  {step.energy_before_kwh:.5f} kWh -> {step.energy_after_kwh:.5f} kWh")
    print(f"Grid power     {step.grid_kw:.2f} kW, negative values are feed-in")


if __name__ == "__main__":
    main()
