"""Optimistic bound that knows every value of the episode in advance."""

from ...domain.constraints import Conditions
from ...domain.controller import ORACLE, Setting
from ...domain.episode import Observation, Scenario
from .problem import Plan, Start, Step, Terminal, permitted_power, solve


class Oracle:
    """Schedule with the lowest cost under the limits and the terminal energy of the episode.

    It is no strategy that could be used, because it receives the whole scenario. It is
    therefore missing in the catalogue of the strategies. The planning problem is the one of
    the MPC, with the true values, every outage, hard grid limits and a fixed terminal energy.

    Attributes:
        plan: Schedule of the whole episode, solved once.
    """

    def __init__(self, setting: Setting, scenario: Scenario, *, target_kwh: float) -> None:
        """Solve the whole episode.

        Args:
            setting: Setting that the simulation gives to every strategy.
            scenario: Scenario that is simulated, with all true values.
            target_kwh: Stored energy that is reached at the end.

        Raises:
            ValueError: If the setting has other limits than the scenario, the target is
                outside the battery limits or the episode has no finite horizon.
            InfeasiblePlanError: If no schedule meets all limits and the target.
        """
        if setting != Setting.of(scenario):
            raise ValueError("the oracle needs the limits and costs of the simulated scenario")
        battery, spec = setting.limits.plant.battery, scenario.spec
        if not battery.min_kwh <= target_kwh <= battery.max_kwh:
            raise ValueError(f"the target of {target_kwh} kWh is outside the battery limits")
        if not spec.finite_horizon:
            raise ValueError("the oracle needs a finite horizon")
        self._setting = setting
        self._ticks = spec.ticks
        self._target_kwh = target_kwh
        charge = setting.costs.peak_charge
        self.plan: Plan = solve(
            setting,
            Start(spec.initial_kwh, None, None if charge is None else charge.previous_kw),
            [
                Step(
                    tick.load_kw - tick.pv_kw,
                    tick.buy_eur_kwh,
                    tick.sell_eur_kwh,
                    tick.battery_available,
                    tick.grid_available,
                )
                for tick in spec.ticks
            ],
            Terminal(target_kwh, None),
            hard_steps=len(spec.ticks),
        )

    @property
    def id(self) -> str:
        """Label of the oracle with its version and the target in kWh."""
        return f"{ORACLE}1_target_{self._target_kwh}"

    def act(self, observation: Observation, *, seed: int) -> float:
        """Return the power that leads to the planned energy after this step.

        Following the energy instead of the power keeps the rounding of the solver from
        adding up over the episode.

        Raises:
            ValueError: If a measured value differs from the scenario of the plan.
        """
        number, tick = observation.tick, self._ticks[observation.tick]
        for name, seen in observation.measurements.items():
            if seen.current and seen.value != getattr(tick, name):
                raise ValueError(f"tick {number}: {name} differs from the scenario of the oracle")
        battery = self._setting.limits.plant.battery
        last = number == len(self._ticks) - 1
        planned_kwh = self._target_kwh if last else self.plan.energy_kwh[number]
        stored_kw = (planned_kwh - observation.energy_kwh) / self._setting.step_hours
        eta = battery.eta_charge if stored_kw > 0 else 1 / battery.eta_discharge
        conditions = Conditions(
            tick=number,
            energy_kwh=observation.energy_kwh,
            net_load_kw=tick.load_kw - tick.pv_kw,
            step_hours=self._setting.step_hours,
            previous_kw=observation.previous_kw,
            battery_available=tick.battery_available,
            grid_available=tick.grid_available,
        )
        request = stored_kw / eta
        permitted = permitted_power(self._setting, request, conditions)
        return request if permitted is None else permitted
