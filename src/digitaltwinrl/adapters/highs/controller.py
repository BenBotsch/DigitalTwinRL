"""Model predictive control as a mixed-integer linear problem.

Pyomo describes the problem and HiGHS solves it. Energy is in kWh, power in kW, time in hours
and money in EUR. Positive battery power means charging at the AC connection.
"""

from dataclasses import dataclass
from math import isfinite

import pyomo.environ as pyo
from pyomo.contrib.solver.solvers.highs import Highs

from ...domain.constraints import Conditions, InfeasibleStepError
from ...domain.controller import Setting
from ...domain.episode import MEASUREMENTS, Observation

VIOLATION_EUR_KW = 1000.0
"""Price for each kW beyond a grid limit, far above any gain from it.

A predicted load can exceed the grid limits. A hard limit would then leave no plan at all.
"""


@dataclass(frozen=True, slots=True)
class Plan:
    """Solution of one planning problem, with one entry per step.

    Attributes:
        battery_kw: Planned battery power.
        energy_kwh: Stored energy after each step.
        grid_kw: Grid power, positive for import.
        cost_eur: Value of the objective with the terminal term.
    """

    battery_kw: tuple[float, ...]
    energy_kwh: tuple[float, ...]
    grid_kw: tuple[float, ...]
    cost_eur: float


@dataclass(frozen=True, slots=True)
class _Step:
    """Expected values of one step."""

    net_load_kw: float
    buy_eur_kwh: float
    sell_eur_kwh: float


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
        # The solver meets a limit up to its tolerance, which would count as intervention.
        permitted = self._project(request, observation, steps[0])
        # The episode decides on the true values whether the step fails.
        return request if permitted is None else permitted

    def plan(self, observation: Observation) -> Plan | None:
        """Return the whole plan, or None if nothing is known about the current step.

        Raises:
            ValueError: If the state is invalid or a peak charge comes without the previous peak.
            NoOptimalSolutionError: If the solver finds no optimal solution.
        """
        steps = self._steps(observation)
        return self._solve(observation, steps) if steps else None

    def _steps(self, observation: Observation) -> list[_Step]:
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
            steps.append(_Step(load - pv, buy, sell))
        return steps

    def _project(self, request: float, observation: Observation, step: _Step) -> float | None:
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
        try:
            return self._setting.limits.project(request, conditions).power_kw
        except InfeasibleStepError:
            return None

    def _solve(self, observation: Observation, steps: list[_Step]) -> Plan:
        model = self._model(observation, steps)
        solver = Highs()
        # One thread and no time limit, so that the result does not depend on the load of the
        # computer. A plan is optimal up to the absolute gap of HiGHS, which is 1e-6 EUR.
        solver.config.threads = 1
        solver.config.rel_gap = 0.0
        solver.solve(model)  # Raises an error if the result is not optimal.
        indices = range(len(steps))
        return Plan(
            battery_kw=tuple(model.charge[j].value - model.discharge[j].value for j in indices),
            energy_kwh=tuple(model.energy[j].value for j in indices),
            grid_kw=tuple(model.imported[j].value - model.exported[j].value for j in indices),
            cost_eur=float(pyo.value(model.cost)),
        )

    def _model(self, observation: Observation, steps: list[_Step]) -> pyo.ConcreteModel:
        """Return the planning problem."""
        battery = self._setting.limits.plant.battery
        max_kw = battery.max_kw
        model = pyo.ConcreteModel()
        model.steps = pyo.RangeSet(0, len(steps) - 1)
        model.charge = pyo.Var(model.steps, bounds=(0, max_kw))
        model.discharge = pyo.Var(model.steps, bounds=(0, max_kw))
        model.charging = pyo.Var(model.steps, domain=pyo.Binary)
        model.energy = pyo.Var(model.steps, bounds=(battery.min_kwh, battery.max_kwh))
        model.imported = pyo.Var(model.steps, domain=pyo.NonNegativeReals)
        model.exported = pyo.Var(model.steps, domain=pyo.NonNegativeReals)
        model.importing = pyo.Var(model.steps, domain=pyo.Binary)
        model.excess = pyo.Var(model.steps, domain=pyo.NonNegativeReals)
        model.miss = pyo.Var(domain=pyo.NonNegativeReals)
        model.limits = pyo.ConstraintList()
        self._add_battery(model, observation)
        self._add_grid(model, observation, steps)
        self._add_ramp(model, observation)
        self._add_objective(model, observation, steps)
        return model

    def _add_battery(self, model: pyo.ConcreteModel, observation: Observation) -> None:
        battery, hours = self._setting.limits.plant.battery, self._setting.step_hours
        require = model.limits.add
        # Rounding can leave the energy slightly beyond a limit, which would have no solution.
        energy = min(battery.max_kwh, max(battery.min_kwh, observation.energy_kwh))
        for j in model.steps:
            charge, discharge = model.charge[j], model.discharge[j]
            # The binary mode keeps the battery from burning energy under a negative price.
            require(charge <= battery.max_kw * model.charging[j])
            require(discharge <= battery.max_kw * (1 - model.charging[j]))
            stored = battery.eta_charge * charge - discharge / battery.eta_discharge
            require(model.energy[j] == energy + hours * stored)
            energy = model.energy[j]
        if not observation.battery_available:
            # A later outage is unknown, so the battery counts as available after this step.
            model.charge[0].fix(0)
            model.discharge[0].fix(0)

    def _add_grid(
        self, model: pyo.ConcreteModel, observation: Observation, steps: list[_Step]
    ) -> None:
        spec, max_kw = self._setting.limits.spec, self._setting.limits.plant.battery.max_kw
        require = model.limits.add
        for j, step in enumerate(steps):
            imported, exported = model.imported[j], model.exported[j]
            require(imported - exported == step.net_load_kw + model.charge[j] - model.discharge[j])
            if step.sell_eur_kwh > step.buy_eur_kwh:
                # Otherwise the plan would import and export at once to earn the difference.
                most_import = max(0.0, step.net_load_kw + max_kw)
                most_export = max(0.0, max_kw - step.net_load_kw)
                require(imported <= most_import * model.importing[j])
                require(exported <= most_export * (1 - model.importing[j]))
            # A later outage is unknown, so the grid counts as available after this step.
            connected = observation.grid_available or j > 0
            require(imported <= (spec.max_import_kw if connected else 0.0) + model.excess[j])
            require(exported <= (spec.max_export_kw if connected else 0.0) + model.excess[j])
        if self._project(0.0, observation, steps[0]) is not None:
            # The limits of this step are certain. Breaking them to avoid a predicted excess
            # later would be a plan that cannot be executed.
            model.excess[0].fix(0)

    def _add_ramp(self, model: pyo.ConcreteModel, observation: Observation) -> None:
        """Limit the change of the power. The way to zero is always open, as in the projection."""
        ramp = self._setting.limits.spec.max_ramp_kw_per_h
        if ramp is None:
            return
        change, max_kw = ramp * self._setting.step_hours, self._setting.limits.plant.battery.max_kw
        before = observation.previous_kw
        for j in model.steps:
            if before is not None:
                # Each inequality is inactive in the other mode.
                model.limits.add(
                    model.charge[j] <= before + change + max_kw * (1 - model.charging[j])
                )
                model.limits.add(model.discharge[j] <= change - before + max_kw * model.charging[j])
            before = model.charge[j] - model.discharge[j]

    def _add_objective(
        self, model: pyo.ConcreteModel, observation: Observation, steps: list[_Step]
    ) -> None:
        costs, hours, require = self._setting.costs, self._setting.step_hours, model.limits.add
        # Two inequalities replace the absolute value.
        end = model.energy[len(steps) - 1]
        require(model.miss >= end - self._target_kwh)
        require(model.miss >= self._target_kwh - end)
        total = self._terminal_eur_kwh * model.miss + sum(
            hours * step.buy_eur_kwh * model.imported[j]
            - hours * step.sell_eur_kwh * model.exported[j]
            + hours * costs.wear_eur_kwh * (model.charge[j] + model.discharge[j])
            + VIOLATION_EUR_KW * model.excess[j]
            for j, step in enumerate(steps)
        )
        if costs.peak_charge is not None:
            if observation.peak_kw is None:
                raise ValueError("a peak charge needs the previous peak in the observation")
            # The previous peak is the lower bound, so only the increase costs money.
            model.peak = pyo.Var(bounds=(observation.peak_kw, None))
            for j in model.steps:
                require(model.peak >= model.imported[j])
            total += costs.peak_charge.eur_kw * (model.peak - observation.peak_kw)
        model.cost = pyo.Objective(expr=total)
