"""Interfaces that the package needs from outside, as typed protocols."""

from .episode_log import EpisodeLog
from .forecast import ForecastPort
from .research import (
    Case,
    CaseScore,
    Difference,
    ManifestCheck,
    Outcome,
    PairedEvaluation,
    Runner,
    Strategy,
)

__all__ = [
    "Case",
    "CaseScore",
    "Difference",
    "EpisodeLog",
    "ForecastPort",
    "ManifestCheck",
    "Outcome",
    "PairedEvaluation",
    "Runner",
    "Strategy",
]
