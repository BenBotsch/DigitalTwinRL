# Experiments

## Hypothesis

The study asks under which forecast errors a learned strategy has lower cost than MPC. The primary metric is the cost difference to D2 with equal terminal state.

## Variants

| Strategy | Information and implementation | Purpose |
|---|---|---|
| D0 | Inactive battery | Cost without control |
| D1 | Fixed price limits from training, rule for photovoltaic surplus | Robust reference |
| D2 | Rolling LP or MILP with Pyomo or CVXPY and HiGHS | MPC with released forecasts, only the first action is executed |
| D3 | PPO and SAC, each on its own, with Gymnasium and Stable-Baselines3 | Continuous action, same observation and same safety projection |
| D4 | MPC set point, reinforcement learning for fast deviations | Additional value of the hierarchy |
| Oracle | Fully known future, identical physical limits | Optimistic bound, reported separately |

MPC and reinforcement learning get the same forecast that is available at the time of the decision. Training steps, simulation steps and offline compute time are reported separately. The LP must explicitly prevent simultaneous charging and discharging under negative prices or unusual tariffs, for example with a binary mode. The terminal energy is equal for all strategies, or a residual value is defined in advance. Otherwise a strategy could win by using up the initial charge.

## Reward and report

The reward is the negative operating cost including wear and intervention costs that are fixed in advance. Hard limits are enforced independently of the reward. The report shows energy cost, total cost, peak, throughput, interventions, remaining energy and prohibited states separately. An agent that constantly presses against the limit is conspicuous even when its cost is low.

## Training protocol

Chronological blocks are separated by a gap as long as the largest window in use. Scaling uses training data only. Tariff and weather are versioned in time. Scenario seeds and policy seeds vary separately. The pilot has three seeds and several weeks without overlap. Single quarter hours are not independent cases, so they get no confidence interval of their own. [Gymnasium](https://gymnasium.farama.org/v0.28.0/tutorials/gymnasium_basics/handling_time_limits/) distinguishes the real end of an episode from an external time limit, and the bootstrap target follows this distinction.

## External data and simulators

[SMARD](https://www.smard.de/home/daten-herunterladen-vorstellung-des-seitenbereichs-210122) provides market time series, [DWD](https://opendata.dwd.de/) weather and [CityLearn](https://www.citylearn.net/dev/citylearn_challenge/2023.html) buildings. A wholesale price is not a household tariff. Time is UTC internally, and import tests cover daylight saving time and doubled hours. [BOPTEST](https://github.com/ibpsa/project1-boptest) is connected through an adapter for initialisation, forecast, step and KPI query. [Hierarchical Control via MPC-RL](https://arxiv.org/abs/2610.03508) motivates D4.

[Chronos-2](https://arxiv.org/abs/2510.15821) is compared with a seasonal naive forecast, ARIMA, XGBoost, TFT and PatchTST. MAE, pinball loss, interval coverage and economic effect are measured separately.

## Acceptance

Tests cover a full and an empty battery, NaN, an invalid efficiency, sensor loss, a negative price and a restart. Each episode reproduces its energy and cost balance. Violations and interventions are always reported, and negative results are published.
