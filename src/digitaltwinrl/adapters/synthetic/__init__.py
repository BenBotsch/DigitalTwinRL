"""Simulated data sources that need no external data."""

from .forecast import SyntheticForecast
from .weeks import SyntheticWeek, synthetic_weeks

__all__ = ["SyntheticForecast", "SyntheticWeek", "synthetic_weeks"]
