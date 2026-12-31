"""Strategies and the interface that all of them share."""

from .controller import ORACLE, Controller, IdleController, Setting, is_oracle
from .rule import PriceRule, PriceThresholds, fit_thresholds
from .terminal import ReturnController

__all__ = [
    "ORACLE",
    "Controller",
    "IdleController",
    "PriceRule",
    "PriceThresholds",
    "ReturnController",
    "Setting",
    "fit_thresholds",
    "is_oracle",
]
