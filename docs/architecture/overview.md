# Architecture

DigitalTwinRL is a modular monolith. The domain contains the battery, the limits and the cost balance. Solvers, learning libraries and external simulators are adapters. Contracts, runner and statistics come from ResearchKit.

## Model and units

Positive battery power $p$ means charging at the AC connection. With time step $\Delta t$ in hours, energy $E$ in kWh and power in kW,

$$
E_{t+1}=E_t+\Delta t\left(\eta_c\max(p_t,0)-\frac{\max(-p_t,0)}{\eta_d}\right)
$$

$$
g_t=L_t-PV_t+p_t,\quad
C_t=\Delta t\left(c^{buy}_t\max(g_t,0)-c^{sell}_t\max(-g_t,0)+c^{wear}|p_t|\right).
$$

$g_t$ is the grid power, and a negative sign means feed-in. The wear term is a linear substitute model. The physical limits have to hold before the step. The permitted charging power is at most $(E_{max}-E_t)/(\eta_c\Delta t)$ and the permitted discharge at most $(E_t-E_{min})\eta_d/\Delta t$. Device and grid limits are intersected with these. If the intersection is empty, the step is reported as unsolvable and raises a defined simulation error. Energy is never corrected silently at the end.

## Worked step

[scenario.json](../../examples/scenario.json) contains a step without further grid limits. The battery delivers 1 kWh AC, loses about 1.05263 kWh internally and ends at 3.94737 kWh. The feed-in is 0.8 kW. If the experiment prohibits export, the discharge has to be limited to 3.2 kW beforehand.

[battery_step.py](../../examples/battery_step.py) is the reference function. It checks the battery only. Grid limit, export rules, ramps and outages belong in a further constraint adapter. The account balance always uses the executed action, and the intervention rate needs both the requested and the executed value.

## Later components

Kalman filter, EKF, UKF or particle filter can estimate noisy states. ARX, NARX, SINDy and neural ODE serve identification. PID, LQR and MPC suit thermal extensions. TD3, offline reinforcement learning with IQL or CQL, multi-agent learning with MAPPO and multi-objective optimisation with NSGA-II are later candidates. SimPy covers discrete events, and OpenModelica with FMI covers coupled physical models.
