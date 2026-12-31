"""Release of forecasts to the strategies of a scenario."""

from dataclasses import replace

from ..domain.episode import Scenario
from ..ports import ForecastPort


def with_forecasts(scenario: Scenario, port: ForecastPort) -> Scenario:
    """Return the scenario with the forecast that is available at each decision.

    The port is asked before the first run and once per decision. Every strategy that runs the
    returned scenario therefore gets the same vintages.

    Raises:
        ValueError: If a vintage is available only after its decision, or if the vintages do
            not fit the steps of the scenario or each other.
    """
    spec = scenario.spec
    times = map(spec.time_of, range(spec.decisions))
    return replace(
        scenario, spec=replace(spec, forecasts=tuple(port.predict(time) for time in times))
    )
