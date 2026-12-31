"""Port for the forecasts that a strategy receives."""

from datetime import datetime
from typing import Protocol

from ..domain.tariff import ForecastVintage


class ForecastPort(Protocol):
    """Source of forecasts, such as a model or an archive of earlier releases."""

    def predict(self, decision_utc: datetime) -> ForecastVintage | None:
        """Return the newest forecast that is available at the time of the decision.

        None means that there is none. A step or a target without a forecast is None within
        the vintage. A substitute value is never returned in either case.
        """
        ...
