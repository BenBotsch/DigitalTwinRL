"""Planning problem that the MPC and the oracle share, as a mixed-integer linear problem.

Pyomo describes the problem and HiGHS solves it. Energy is in kWh, power in kW, time in hours
and money in EUR. Positive battery power means charging at the AC connection.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import pyomo.environ as pyo
from pyomo.contrib.solver.common.results import TerminationCondition
from pyomo.contrib.solver.solvers.highs import Highs

from ...domain.constraints import Conditions, InfeasibleStepError
from ...domain.controller import Setting

VIOLATION_EUR_KW = 1000.0
"""Price for each kW beyond a soft grid limit, far above any gain from it."""


class InfeasiblePlanError(ValueError):
    """No schedule meets all conditions of the planning problem."""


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
class Step:
    """Values of one step for which the problem is solved."""

    net_load_kw: float
    buy_eur_kwh: float
    sell_eur_kwh: float
    battery_available: bool = True
    grid_available: bool = True


@dataclass(frozen=True, slots=True)
class Start:
    """State before the first step.

    Attributes:
        energy_kwh: Stored energy.
        previous_kw: Executed battery power of the step before, or None.
        peak_kw: Highest import of the billing period so far, or None without a peak charge.
    """

    energy_kwh: float
    previous_kw: float | None
    peak_kw: float | None


@dataclass(frozen=True, slots=True)
class Terminal:
    """Condition for the stored energy after the last step.

    Attributes:
        target_kwh: Stored energy that the plan aims at.
        miss_eur_kwh: Price for each kWh of distance to the target, or None if the plan has to
            reach the target.
    """

    target_kwh: float
    miss_eur_kwh: float | None


def permitted_power(setting: Setting, request: float, conditions: Conditions) -> float | None:
    """Return the permitted power that is closest to the request, or None if there is none.

    The solver meets a limit up to its tolerance, which would count as an intervention.
    """
    try:
        return setting.limits.project(request, conditions).power_kw
    except InfeasibleStepError:
        return None


def solve(
    setting: Setting, start: Start, steps: Sequence[Step], terminal: Terminal, *, hard_steps: int
) -> Plan:
    """Return the cheapest schedule.

    Args:
        setting: Limits, cost parameters and step length.
        start: State before the first step.
        steps: Values of all steps of the plan.
        terminal: Condition for the energy at the end.
        hard_steps: Number of steps from the first one that must meet the grid limits. Later
            steps may exceed them for `VIOLATION_EUR_KW`.

    Raises:
        ValueError: If a peak charge comes without the previous peak.
        InfeasiblePlanError: If no schedule meets all conditions.
        RuntimeError: If the solver stops for another reason.
    """
    model = _model(setting, start, steps, terminal, hard_steps)
    solver = Highs()
    # One thread and no time limit, so that the result does not depend on the load of the
    # computer. A plan is optimal up to the absolute gap of HiGHS, which is 1e-6 EUR.
    solver.config.threads = 1
    solver.config.rel_gap = 0.0
    solver.config.load_solutions = False
    solver.config.raise_exception_on_nonoptimal_result = False
    result = solver.solve(model)
    reason = result.termination_condition
    # Every variable is bounded or has a positive cost, so the problem is never unbounded.
    if reason in (
        TerminationCondition.provenInfeasible,
        TerminationCondition.infeasibleOrUnbounded,
    ):
        raise InfeasiblePlanError("no schedule meets all limits and the terminal energy")
    if reason != TerminationCondition.convergenceCriteriaSatisfied:
        raise RuntimeError(f"the solver found no optimal plan: {reason}")
    result.solution_loader.load_vars()
    indices = range(len(steps))
    return Plan(
        battery_kw=tuple(model.charge[j].value - model.discharge[j].value for j in indices),
        energy_kwh=tuple(model.energy[j].value for j in indices),
        grid_kw=tuple(model.imported[j].value - model.exported[j].value for j in indices),
        cost_eur=float(pyo.value(model.cost)),
    )


def _model(
    setting: Setting, start: Start, steps: Sequence[Step], terminal: Terminal, hard_steps: int
) -> pyo.ConcreteModel:
    battery = setting.limits.plant.battery
    model = pyo.ConcreteModel()
    model.steps = pyo.RangeSet(0, len(steps) - 1)
    model.charge = pyo.Var(model.steps, bounds=(0, battery.max_kw))
    model.discharge = pyo.Var(model.steps, bounds=(0, battery.max_kw))
    model.charging = pyo.Var(model.steps, domain=pyo.Binary)
    model.energy = pyo.Var(model.steps, bounds=(battery.min_kwh, battery.max_kwh))
    model.imported = pyo.Var(model.steps, domain=pyo.NonNegativeReals)
    model.exported = pyo.Var(model.steps, domain=pyo.NonNegativeReals)
    model.importing = pyo.Var(model.steps, domain=pyo.Binary)
    model.excess = pyo.Var(model.steps, domain=pyo.NonNegativeReals)
    model.miss = pyo.Var(domain=pyo.NonNegativeReals)
    model.limits = pyo.ConstraintList()
    _add_battery(model, setting, start, steps)
    _add_grid(model, setting, steps, hard_steps)
    _add_ramp(model, setting, start)
    _add_objective(model, setting, start, steps, terminal)
    return model


def _add_battery(
    model: pyo.ConcreteModel, setting: Setting, start: Start, steps: Sequence[Step]
) -> None:
    battery, require = setting.limits.plant.battery, model.limits.add
    # Rounding can leave the energy slightly beyond a limit, which would have no solution.
    energy = min(battery.max_kwh, max(battery.min_kwh, start.energy_kwh))
    for j, step in enumerate(steps):
        charge, discharge = model.charge[j], model.discharge[j]
        # The binary mode keeps the battery from burning energy under a negative price.
        require(charge <= battery.max_kw * model.charging[j])
        require(discharge <= battery.max_kw * (1 - model.charging[j]))
        stored = battery.eta_charge * charge - discharge / battery.eta_discharge
        require(model.energy[j] == energy + setting.step_hours * stored)
        energy = model.energy[j]
        if not step.battery_available:
            charge.fix(0)
            discharge.fix(0)


def _add_grid(
    model: pyo.ConcreteModel, setting: Setting, steps: Sequence[Step], hard_steps: int
) -> None:
    spec, max_kw = setting.limits.spec, setting.limits.plant.battery.max_kw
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
        connected = step.grid_available
        require(imported <= (spec.max_import_kw if connected else 0.0) + model.excess[j])
        require(exported <= (spec.max_export_kw if connected else 0.0) + model.excess[j])
        if j < hard_steps:
            model.excess[j].fix(0)


def _add_ramp(model: pyo.ConcreteModel, setting: Setting, start: Start) -> None:
    """Limit the change of the power. The way to zero is always open, as in the projection."""
    ramp = setting.limits.spec.max_ramp_kw_per_h
    if ramp is None:
        return
    change, max_kw = ramp * setting.step_hours, setting.limits.plant.battery.max_kw
    before = start.previous_kw
    for j in model.steps:
        if before is not None:
            # Each inequality is inactive in the other mode.
            model.limits.add(model.charge[j] <= before + change + max_kw * (1 - model.charging[j]))
            model.limits.add(model.discharge[j] <= change - before + max_kw * model.charging[j])
        before = model.charge[j] - model.discharge[j]


def _add_objective(
    model: pyo.ConcreteModel,
    setting: Setting,
    start: Start,
    steps: Sequence[Step],
    terminal: Terminal,
) -> None:
    costs, hours, require = setting.costs, setting.step_hours, model.limits.add
    # Two inequalities replace the absolute value.
    end = model.energy[len(steps) - 1]
    require(model.miss >= end - terminal.target_kwh)
    require(model.miss >= terminal.target_kwh - end)
    price = terminal.miss_eur_kwh
    if price is None:
        model.miss.fix(0)
        price = 0.0
    total = price * model.miss + sum(
        hours * step.buy_eur_kwh * model.imported[j]
        - hours * step.sell_eur_kwh * model.exported[j]
        + hours * costs.wear_eur_kwh * (model.charge[j] + model.discharge[j])
        + VIOLATION_EUR_KW * model.excess[j]
        for j, step in enumerate(steps)
    )
    if costs.peak_charge is not None:
        if start.peak_kw is None:
            raise ValueError("a peak charge needs the previous peak in the observation")
        # The previous peak is the lower bound, so only the increase costs money.
        model.peak = pyo.Var(bounds=(start.peak_kw, None))
        for j in model.steps:
            require(model.peak >= model.imported[j])
        total += costs.peak_charge.eur_kw * (model.peak - start.peak_kw)
    model.cost = pyo.Objective(expr=total)
