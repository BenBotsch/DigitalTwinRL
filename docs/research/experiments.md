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

The price limits of D1 are quantiles of the training prices. [ADR-010](../adr/ADR-010-controller-interface-and-price-rule.md) defines the details, and the two shares are still open.

MPC and reinforcement learning get the same forecast that is available at the time of the decision. Training steps, simulation steps and offline compute time are reported separately. The LP must explicitly prevent simultaneous charging and discharging under negative prices or unusual tariffs, for example with a binary mode. The terminal energy is equal for all strategies, or a residual value is defined in advance. Otherwise a strategy could win by using up the initial charge.

## MPC problem

At time $t$ the MPC minimises over $H$ steps

$$
\min_{p_{t:t+H-1}}\left[\sum_{j=0}^{H-1} C_{t+j}+c_{peak}z+\lambda|E_{t+H}-E^*|\right],\quad
z\geq\max(0,g_{t+j}).
$$

$C_t$ is the step cost from the [architecture](../architecture/overview.md), and $E^*$ is a target that is agreed in advance. An auxiliary variable with two linear inequalities represents the absolute value. The peak term is used only when the tariff scenario contains a peak charge. For a charge per billing period, the previous peak is the lower bound of $z$ and only the increase is billed.

Only the first optimised action is executed. The problem is then solved again with new measurements. The soft terminal term in the planning horizon does not replace the identical terminal condition of the final comparison. `compare_costs` checks this condition in the step records, and [ADR-011](../adr/ADR-011-terminal-energy-and-return.md) defines the details.

## Interface of the learned strategies

A normalised continuous action in $[-1,1]$ is mapped to kW and then projected. The observation contains the current state of charge, the last permitted measurement, the time as sine and cosine, the available forecast and a mask for missing values. The previous power and the availability of battery and grid are added, because they determine the limits of the next step. A truly finite horizon adds the remaining time.

PPO is the on-policy reference. SAC uses a replay buffer and is trained separately. Neither the normaliser nor the buffer is updated on future test days. The comparison uses the unscaled cost account and not the scaled reward.

## Reward and report

The reward is the negative operating cost including wear and intervention costs that are fixed in advance. Hard limits are enforced independently of the reward. The report shows energy cost, total cost, peak, throughput, interventions, remaining energy and prohibited states separately. An agent that constantly presses against the limit is conspicuous even when its cost is low.

The [KPIs of CityLearn](https://www.citylearn.net/dev/kpis.html) separate cost, grid load and self-consumption, and the report follows this separation.

## Grid metrics

For the import $u_t=\max(0,g_t)$ the load factor and the mean absolute change of load are

$$
LF=\frac{\sum_t u_t}{T\max_t u_t},\qquad
R=\frac{1}{T-1}\sum_{t=2}^T|u_t-u_{t-1}|.
$$

$LF$ is undefined when there is no import. $R$ refers to a fixed interval, so series with different sampling rates are harmonised first. The report shows the worst week next to each total value. The metrics of an episode are defined in [metrics.yaml](../../protocols/twin.battery/v1/metrics.yaml), and [ADR-009](../adr/ADR-009-summary-of-an-episode.md) defines the meaning of a week and of an undefined value.

## Training protocol

Chronological blocks are separated by a gap as long as the largest window in use. Scaling uses training data only. Tariff and weather are versioned in time. Scenario seeds and policy seeds vary separately. The pilot has three seeds and several weeks without overlap. Single quarter hours are not independent cases, so they get no confidence interval of their own. [Gymnasium](https://gymnasium.farama.org/v0.28.0/tutorials/gymnasium_basics/handling_time_limits/) distinguishes the real end of an episode from an external time limit, and the bootstrap target follows this distinction.

[splits.json](../../protocols/twin.battery/v1/splits.json) fixes eight training weeks, two validation weeks and four test weeks of constructed data. One week lies between two partitions. Each partition has its own buildings, and the week is the group of the evaluation. The training steps, the simulation steps and the offline time are separate values of each training. [ADR-015](../adr/ADR-015-training-protocol.md) defines the details.

## Pilot study

[study-plan.json](../../examples/study-plan.json) is the template of the study `dt-pilot-001`. It compares MPC with SAC under `twin.battery@1` in steps of 15 minutes, a horizon of 96 steps and 5 kWh at the start and at the end. The seeds are 17, 29 and 43. The primary metric is `total_cost_eur@1`, and lower is better. The reported effect is the paired difference to D2.

The plan is a configuration template. All symbolic IDs have to be resolved to real versions, rights and digests before a run. This includes the dataset, whose constructed weeks have the name `synthetic-weeks`. Fixtures only check the mechanics, and a meaningful measurement needs frozen manifests for development and test. A deterministic controller gives the same result for each policy seed, so repeating it adds no evidence.

## Evaluation

Hypothesis, scope, exclusions, minimum improvement, primary metric and maximum acceptable harm are fixed before the first result. The minimum improvement and the acceptable harm are still open.

The split separates complete weather blocks, buildings and periods. Scenarios and training seeds are evaluated hierarchically. Paired differences use the same drawn blocks for both strategies in a block bootstrap. Interval, effect size and number of blocks are always stated, and with few blocks the single results are shown. Results of learned strategies also show the interquartile mean and performance profiles from [Agarwal et al.](https://arxiv.org/abs/2108.13264). The sample size after the pilot follows from the observed spread and the smallest relevant difference.

Planned cases stay in the denominator when an episode fails. An equal compute budget answers the question of efficiency, and an equal tuning budget per strategy answers the question of the best possible performance. The report names which of the two applies. The [benchmark rules of ResearchKit](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/architecture/benchmarking.md) describe the suites, further statistics and the steps for adding a method.

## Disturbance catalogue

Each disturbance is first applied on its own.

| Disturbance | Setting |
|---|---|
| Price | The sign of the price changes |
| Sensor | Four measurements are missing |
| Forecast | The forecast arrives one step late |
| Capacity | The usable capacity is reduced |
| Efficiency | The efficiency differs from the model |

A combined stress week follows. The controller state is reset for each variant, and the training seed and scenario seed are logged. Regret is measured against an oracle solution with identical limits and is reported separately ([ADR-014](../adr/ADR-014-oracle-and-regret.md)). A forecast error of zero makes a strategy an oracle, so this variant cannot take part in the comparison.

## External data and simulators

[SMARD](https://www.smard.de/home/daten-herunterladen-vorstellung-des-seitenbereichs-210122) provides market time series, [DWD](https://opendata.dwd.de/) weather and [CityLearn](https://www.citylearn.net/dev/citylearn_challenge/2023.html) buildings. A wholesale price is not a household tariff. Time is UTC internally, and import tests cover daylight saving time and doubled hours. [BOPTEST](https://github.com/ibpsa/project1-boptest) is connected through an adapter for initialisation, forecast, step and KPI query. [Hierarchical Control via MPC-RL](https://arxiv.org/abs/2610.03508) motivates D4.

[CityLearn](https://arxiv.org/abs/2012.10504) is also a framework for later experiments with several buildings. [safe-control-gym](https://arxiv.org/abs/2109.06325) motivates disturbance tests with logged violations. Its results come from robotics and support no statement about this battery.

[Chronos-2](https://arxiv.org/abs/2510.15821) is compared with a seasonal naive forecast, ARIMA, XGBoost, TFT and PatchTST. MAE, pinball loss, interval coverage and economic effect are measured separately.

## Acceptance

Tests cover a full and an empty battery, NaN, an invalid efficiency, sensor loss, a negative price and a restart. Each episode reproduces its energy and cost balance. Violations and interventions are always reported, and negative results are published.
