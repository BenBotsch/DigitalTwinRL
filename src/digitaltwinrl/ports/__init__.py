"""Interfaces that the package needs from outside, as typed protocols."""

from .episode_log import EpisodeLog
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
    "ManifestCheck",
    "Outcome",
    "PairedEvaluation",
    "Runner",
    "Strategy",
]
