from math import inf, isfinite

from ..episode import Observation
from .controller import Controller, Setting

VERSION = 1


class ReturnController:
    """Shell around any strategy that brings the battery back to a target in time.

    A request stays unchanged as long as the target can still be reached afterwards. Otherwise
    it is moved to the closest power that keeps the target within reach. The shell knows the
    limits of the battery and the ramp limit. It does not know future outages or grid limits,
    so an episode can still miss the target, and a comparison then rejects it.
    """

    def __init__(self, inner: Controller, setting: Setting, target_kwh: float) -> None:
        battery = setting.limits.plant.battery
        if not battery.min_kwh <= target_kwh <= battery.max_kwh:
            raise ValueError(f"the target of {target_kwh} kWh is outside the battery limits")
        self._inner = inner
        self._setting = setting
        self._target_kwh = target_kwh

    @property
    def id(self) -> str:
        """ID of the strategy with the version of the shell and the target in kWh."""
        return f"{self._inner.id}_return@{VERSION}_{self._target_kwh}"

    def act(self, observation: Observation, *, seed: int) -> float:
        """Return the request of the strategy or the closest one that can still return.

        Raises:
            ValueError: If the episode has no finite horizon, because its end is then unknown.
        """
        if observation.remaining_hours is None:
            raise ValueError("a return to the target needs a finite horizon")
        request = self._inner.act(observation, seed=seed)
        if not isfinite(request):
            return request  # The episode rejects it, so the fault does not stay hidden.
        later = round(observation.remaining_hours / self._setting.step_hours) - 1
        max_kw = self._setting.limits.plant.battery.max_kw
        power = min(max_kw, max(-max_kw, request))
        if self._highest(observation.energy_kwh, power, later) < self._target_kwh:
            return self._closest(observation.energy_kwh, power, max_kw, later)
        if self._lowest(observation.energy_kwh, power, later) > self._target_kwh:
            return self._closest(observation.energy_kwh, power, -max_kw, later)
        return request

    def _closest(self, energy_kwh: float, short_kw: float, end_kw: float, later: int) -> float:
        """Return the power closest to `short_kw` that reaches the target, by bisection.

        If even `end_kw` is not enough, the result is `end_kw`.
        """
        charging = end_kw > 0
        while True:
            middle = (short_kw + end_kw) / 2
            if middle in (short_kw, end_kw):
                return end_kw
            if charging:
                enough = self._highest(energy_kwh, middle, later) >= self._target_kwh
            else:
                enough = self._lowest(energy_kwh, middle, later) <= self._target_kwh
            if enough:
                end_kw = middle
            else:
                short_kw = middle

    def _highest(self, energy_kwh: float, power_kw: float, later: int) -> float:
        """Return the energy at the end if the battery charges as fast as possible later."""
        eta = self._setting.limits.plant.battery.eta_charge
        return self._after(energy_kwh, power_kw) + eta * self._later_kwh(power_kw, later)

    def _lowest(self, energy_kwh: float, power_kw: float, later: int) -> float:
        """Return the energy at the end if the battery discharges as fast as possible later."""
        eta = self._setting.limits.plant.battery.eta_discharge
        return self._after(energy_kwh, power_kw) - self._later_kwh(-power_kw, later) / eta

    def _after(self, energy_kwh: float, power_kw: float) -> float:
        battery = self._setting.limits.plant.battery
        stored = battery.eta_charge * max(power_kw, 0.0) - max(-power_kw, 0.0) / (
            battery.eta_discharge
        )
        return energy_kwh + self._setting.step_hours * stored

    def _later_kwh(self, power_kw: float, steps: int) -> float:
        """Return the highest energy at the AC connection in the direction of `power_kw`.

        The power rises by the ramp limit in each step. A power in the other direction may stop
        at once, so it counts as at most one step below zero.
        """
        max_kw, hours = self._setting.limits.plant.battery.max_kw, self._setting.step_hours
        ramp = self._setting.limits.spec.max_ramp_kw_per_h
        change = inf if ramp is None else ramp * hours
        if change >= 2 * max_kw:
            return hours * steps * max_kw
        start = max(power_kw, -change)
        rising = min(steps, int((max_kw - start) / change))
        total = rising * start + change * rising * (rising + 1) / 2 + (steps - rising) * max_kw
        return hours * total
