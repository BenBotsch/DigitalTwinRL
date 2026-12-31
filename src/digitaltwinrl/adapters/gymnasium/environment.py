"""Interface of Gymnasium for one simulated episode.

The class only translates. Limits, energy and cost come from the domain, so that a strategy
without Gymnasium gets the same episode.
"""

from math import cos, pi, sin
from typing import Any

import gymnasium as gym
import numpy as np
from numpy.typing import NDArray

from ...domain.constraints import ConstraintSet, InfeasibleStepError
from ...domain.episode import MEASUREMENTS, Episode, EpisodeSpec, Observation, Transition
from ...domain.tariff import CostSpec

MEASUREMENT_ORDER = MEASUREMENTS
"""Names of the entries in `measurements` and `mask`."""

type Arrays = dict[str, Any]
"""Observation as arrays by name, as `gymnasium.spaces.Dict` declares it."""


class BatteryEnv(gym.Env[Arrays, NDArray[np.float32]]):
    """Battery of one building with a continuous action.

    The action in [-1, 1] is scaled to the highest battery power in kW and then projected.
    The reward is the negative total cost of the executed step in EUR.

    The observation contains physical units without a normalisation:

    - `energy_kwh` is the stored energy.
    - `measurements` holds the last received values in the order of `MEASUREMENT_ORDER`.
    - `mask` is 1 for a value of this tick. It is 0 for an older value and for a value that
      never arrived, which is reported as 0.
    - `previous_kw` is the executed power of the previous step. `has_previous` is 0 in the first
      step, which has no ramp limit.
    - `available` is 1 for a battery and a grid without an outage, in this order.
    - `time` holds sine and cosine of the time of day in UTC.
    - `remaining_hours` exists only if the horizon is truly finite.
    - `forecast` exists only if the episode has forecasts. It holds one row per entry of
      `MEASUREMENT_ORDER` and one column per step from the current one. `forecast_mask` is 0 for
      a step without a forecast, which is reported as 0.
    - `peak_kw` exists only if the tariff has a peak charge. It is the highest import of the
      billing period so far.

    A finite horizon and a failed episode terminate. A cut-off episode is truncated.
    """

    def __init__(self, limits: ConstraintSet, costs: CostSpec, spec: EpisodeSpec) -> None:
        self._limits = limits
        self._costs = costs
        self._spec = spec
        self._episode: Episode | None = None
        Episode(limits, costs, spec)  # An invalid combination fails here and not at the reset.
        spaces: dict[str, gym.Space[Any]] = {
            # Rounding can exceed an energy limit slightly, so no bound is declared.
            "energy_kwh": _unbounded(1),
            "measurements": _unbounded(len(MEASUREMENTS)),
            "mask": gym.spaces.MultiBinary(len(MEASUREMENTS)),
            "previous_kw": _unbounded(1),
            "has_previous": gym.spaces.MultiBinary(1),
            "available": gym.spaces.MultiBinary(2),
            "time": gym.spaces.Box(-1.0, 1.0, (2,), np.float64),
        }
        if spec.finite_horizon:
            hours = len(spec.ticks) * spec.step_hours
            spaces["remaining_hours"] = gym.spaces.Box(0.0, hours, (1,), np.float64)
        if spec.forecasts:
            shape = (len(MEASUREMENTS), spec.horizon_steps)
            spaces["forecast"] = gym.spaces.Box(-np.inf, np.inf, shape, np.float64)
            spaces["forecast_mask"] = gym.spaces.MultiBinary(shape)
        if costs.peak_charge is not None:
            spaces["peak_kw"] = _unbounded(1)
        self.observation_space = gym.spaces.Dict(spaces)
        self.action_space = gym.spaces.Box(-1.0, 1.0, (1,), np.float32)

    def reset(
        self, *, seed: int | None = None, options: dict[str, Any] | None = None
    ) -> tuple[Arrays, dict[str, Any]]:
        """Start the episode again. The simulation has no randomness, so the seed changes nothing.

        Raises:
            ValueError: If options are given, because none is supported.
        """
        super().reset(seed=seed)
        if options:
            raise ValueError(f"unknown options: {sorted(options)}")
        self._episode = Episode(self._limits, self._costs, self._spec)
        return self._arrays(self._episode.observe()), {}

    def step(self, action: NDArray[np.float32]) -> tuple[Arrays, float, bool, bool, dict[str, Any]]:
        """Execute one step.

        Raises:
            ValueError: If the action is not one finite number in [-1, 1]. It is never clipped,
                because the log would then miss the original request.
            RuntimeError: If the episode was not reset or has ended.
        """
        if self._episode is None:
            raise RuntimeError("call reset before the first step")
        episode = self._episode
        value = np.asarray(action, dtype=np.float64)
        if value.shape != (1,) or not abs(value[0]) <= 1:
            raise ValueError("the action must be one number in [-1, 1]")
        requested_kw = float(value[0]) * self._limits.plant.battery.max_kw
        try:
            transition = episode.advance(requested_kw)
        except InfeasibleStepError:
            info = _failure_info(episode, requested_kw)
            return self._arrays(episode.observe()), -self._costs.failure_eur, True, False, info
        finite = self._spec.finite_horizon
        return (
            self._arrays(episode.observe()),
            -transition.cost.total_eur,
            episode.ended and finite,
            episode.ended and not finite,
            _step_info(transition),
        )

    def _arrays(self, seen: Observation) -> Arrays:
        """Return new arrays for one observation."""
        received = [seen.measurements[name] for name in MEASUREMENTS]
        time = seen.time_utc
        angle = 2 * pi * (time.hour + time.minute / 60 + time.second / 3600) / 24
        arrays: Arrays = {
            "energy_kwh": np.array([seen.energy_kwh], dtype=np.float64),
            "measurements": np.array(
                [0.0 if entry.value is None else entry.value for entry in received],
                dtype=np.float64,
            ),
            "mask": np.array([entry.current for entry in received], dtype=np.int8),
            "previous_kw": np.array([seen.previous_kw or 0.0], dtype=np.float64),
            "has_previous": np.array([seen.previous_kw is not None], dtype=np.int8),
            "available": np.array([seen.battery_available, seen.grid_available], dtype=np.int8),
            "time": np.array([sin(angle), cos(angle)], dtype=np.float64),
        }
        if seen.remaining_hours is not None:
            arrays["remaining_hours"] = np.array([seen.remaining_hours], dtype=np.float64)
        if seen.peak_kw is not None:
            arrays["peak_kw"] = np.array([seen.peak_kw], dtype=np.float64)
        if self._spec.forecasts:
            window = seen.forecast.window(seen.time_utc) if seen.forecast else {}
            gap = (None,) * self._spec.horizon_steps
            rows = [window.get(name, gap) for name in MEASUREMENTS]
            arrays["forecast"] = np.array(
                [[0.0 if value is None else value for value in row] for row in rows],
                dtype=np.float64,
            )
            arrays["forecast_mask"] = np.array(
                [[value is not None for value in row] for row in rows], dtype=np.int8
            )
        return arrays


def _unbounded(size: int) -> gym.spaces.Box:
    return gym.spaces.Box(-np.inf, np.inf, (size,), np.float64)


def _step_info(transition: Transition) -> dict[str, Any]:
    """Return the balance of an executed step."""
    step, cost, event = transition.step, transition.cost, transition.event
    info: dict[str, Any] = {
        "tick": transition.tick,
        "failed": False,
        "requested_kw": transition.requested_kw,
        "executed_kw": step.executed_kw,
        "grid_kw": step.grid_kw,
        "energy_before_kwh": step.energy_before_kwh,
        "energy_after_kwh": step.energy_after_kwh,
        "energy_eur": cost.energy_eur,
        "wear_eur": cost.wear_eur,
        "intervention_eur": cost.intervention_eur,
        "peak_eur": cost.peak_eur,
        "intervention_kw": event.intervention_kw if event else 0.0,
    }
    if event:
        info["limit"] = event.cause.value
    return info


def _failure_info(episode: Episode, requested_kw: float) -> dict[str, Any]:
    """Return time and cause of a failed episode, without a balance."""
    failure = episode.failure
    assert failure is not None
    event = failure.event
    return {
        "tick": event.tick,
        "failed": True,
        "failure_time_utc": failure.time_utc.isoformat().replace("+00:00", "Z"),
        "requested_kw": requested_kw,
        "limit": event.cause.value,
        "conflict": event.conflict.value if event.conflict else None,
        "violation_kw": event.violation_kw,
    }
