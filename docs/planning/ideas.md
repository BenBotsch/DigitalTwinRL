# Ideas

None of these ideas is planned. Each one needs a separate decision, a hypothesis and a feature before work starts. The IDs of features are assigned at that point.

| Idea | Methods named in the guide | Possible place |
|---|---|---|
| State estimation for noisy measurements | Kalman filter, EKF, UKF, particle filter | DT-04 |
| Identification of the plant model, recorded as `TwinCalibration` on training periods only | ARX, NARX, SINDy, neural ODE | DT-04 |
| Thermal extension of the building | PID, LQR, MPC | New epic |
| Further learned strategies | TD3, offline reinforcement learning with IQL or CQL | DT-03 |
| Several buildings with CityLearn | MAPPO | DT-04 |
| Multi-objective optimisation | NSGA-II | New epic |
| Discrete events and coupled physical models | SimPy, OpenModelica with FMI | New epic |
| Load shedding and curtailment of photovoltaics | Additional actuators with a cost model of their own | DT-01 |
| Alternative forecast uncertainty | Ensembles, MC dropout, conformal prediction sets | DT-04 |
| Native inference | C++20, CMake, Conan, ONNX, only with a proven requirement | New epic |

A digital twin of a real plant would also need continuous synchronisation, identification and validation against measured data. A connection to real actuators stays excluded by [ADR-003](../adr/ADR-003-simulation-only.md).
