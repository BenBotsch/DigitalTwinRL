"""Model predictive control with the shared planning problem."""

from math import isfinite

from ...domain.constraints import Conditions
from ...domain.controller import Setting
from ...domain.episode import MEASUREMENTS, Observation
from .problem import Plan, Start, Step, Terminal, permitted_power, solve


class MpcController:
    """Strategy D2, which plans with the released forecast and executes the first step only.

    The problem is built and solved again for each decision. Nothing is kept in between, so a
    request depends on the setting and the observation only.
    """

    def __init__(self, setting: Setting, *, target_kwh: float, terminal_eur_kwh: float) -> None:
        """Fix the parameters of the terminal term.

        Args:
            setting: Limits and cost parameters of the episode.
            target_kwh: Stored energy that the plan aims at.
            terminal_eur_kwh: Price for each kWh by which the end of the plan misses the target.

        Raises:
            ValueError: If the target is outside the battery limits or the price is negative.
        """
        battery = setting.limits.plant.battery
        if not battery.min_kwh <= target_kwh <= battery.max_kwh:
            raise ValueError(f"the target of {target_kwh} kWh is outside the battery limits")
        if not (isfinite(terminal_eur_kwh) and terminal_eur_kwh >= 0):
            raise ValueError("the price of the terminal term must be finite and not negative")
        self._setting = setting
        self._target_kwh = target_kwh
        self._terminal_eur_kwh = terminal_eur_kwh

    @property
    def id(self) -> str:
        """Name and version with the target in kWh and the weight in EUR per kWh."""
        return f"mpc@1_target_{self._target_kwh}_weight_{self._terminal_eur_kwh}"

    def act(self, observation: Observation, *, seed: int) -> float:
        """Return the first step of a new plan, or zero if nothing is known about this step."""
        steps = self._steps(observation)
        if not steps:
            return 0.0
        request = self._solve(observation, steps).battery_kw[0]
        permitted = self._project(request, observation, steps[0])
        # The episode decides on the true values whether the step fails.
        return request if permitted is None else permitted

    def plan(self, observation: Observation) -> Plan | None:
        """Return the whole plan, or None if nothing is known about the current step.

        Raises:
            ValueError: If the state is invalid or a peak charge comes without the previous peak.
            RuntimeError: If the solver finds no optimal solution.
        """
        steps = self._steps(observation)
        return self._solve(observation, steps) if steps else None

    def _steps(self, observation: Observation) -> list[Step]:
        """Return the known steps until the first gap or the end of the episode.

        A value that was measured now replaces its forecast. An older one does not.
        """
        if observation.forecast is None:
            return []
        window = observation.forecast.window(observation.time_utc)
        length = observation.forecast.horizon_steps
        if observation.remaining_hours is not None:
            length = min(length, round(observation.remaining_hours / self._setting.step_hours))
        steps = []
        for number in range(length):
            values = {name: window[name][number] for name in MEASUREMENTS}
            if number == 0:
                measured = observation.measurements
                values |= {name: seen.value for name, seen in measured.items() if seen.current}
            load, pv = values["load_kw"], values["pv_kw"]
            buy, sell = values["buy_eur_kwh"], values["sell_eur_kwh"]
            if load is None or pv is None or buy is None or sell is None:
                break
            # A later outage is unknown, so both count as available after the current step.
            battery = observation.battery_available or number > 0
            grid = observation.grid_available or number > 0
            steps.append(Step(load - pv, buy, sell, battery, grid))
        return steps

    def _project(self, request: float, observation: Observation, step: Step) -> float | None:
        """Return the permitted power of the current step, or None if there is none."""
        conditions = Conditions(
            tick=observation.tick,
            energy_kwh=observation.energy_kwh,
            net_load_kw=step.net_load_kw,
            step_hours=self._setting.step_hours,
            previous_kw=observation.previous_kw,
            battery_available=observation.battery_available,
            grid_available=observation.grid_available,
        )
        return permitted_power(self._setting, request, conditions)

    def _solve(self, observation: Observation, steps: list[Step]) -> Plan:
        # A predicted load can exceed the grid limits. Hard limits would then leave no plan at
        # all. Those of the current step are certain, and breaking them to avoid a predicted
        # excess later would be a plan that cannot be executed.
        feasible = self._project(0.0, observation, steps[0]) is not None
        return solve(
            self._setting,
            Start(observation.energy_kwh, observation.previous_kw, observation.peak_kw),
            steps,
            Terminal(self._target_kwh, self._terminal_eur_kwh),
            hard_steps=int(feasible),
        )
