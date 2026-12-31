from collections.abc import Mapping
from dataclasses import fields

from ..domain.plant import BatterySpec, Plant


def create_plant(battery: Mapping[str, object]) -> Plant:
    """Create the plant from the battery values of a configuration.

    Raises:
        ValueError: If a field is missing or unknown or a value is not a permitted number.
    """
    names = {field.name for field in fields(BatterySpec)}
    if battery.keys() != names:
        difference = sorted(map(str, battery.keys() ^ names))
        raise ValueError(f"missing or unknown battery fields: {difference}")
    values: dict[str, float] = {}
    for name, value in battery.items():
        # A Boolean is an integer in Python and would pass as a limit of 1 kWh.
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ValueError(f"{name} is not a number")
        values[name] = value
    return Plant(BatterySpec(**values))
