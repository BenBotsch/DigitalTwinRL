"""Rule for the stored energy at the start and at the end of a compared episode."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True, slots=True)
class TerminalRule:
    """Fixed energy that is agreed before the first run and holds for every strategy.

    Attributes:
        target_kwh: Stored energy at the start and at the end.
        tolerance_kwh: Accepted distance. It covers rounding and is no room for a strategy.
    """

    target_kwh: float
    tolerance_kwh: float

    def __post_init__(self) -> None:
        for value in (self.target_kwh, self.tolerance_kwh):
            if not (isfinite(value) and value >= 0):
                raise ValueError("target and tolerance must be finite and not negative")

    def met_by(self, energy_kwh: float) -> bool:
        """Return whether the stored energy equals the target within the tolerance."""
        return abs(energy_kwh - self.target_kwh) <= self.tolerance_kwh
