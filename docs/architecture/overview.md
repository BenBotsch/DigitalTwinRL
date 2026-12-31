# Architecture

DigitalTwinRL is a modular monolith. The domain contains the battery, the limits and the cost balance. Solvers, learning libraries and external simulators are adapters. Contracts, runner and statistics come from ResearchKit.

## Boundaries

```mermaid
flowchart TD
    UI["React or CLI"] --> UC["Use cases"]
    UC --> DOM["DigitalTwinRL domain"]
    UC --> PORT["Domain ports"]
    IMP["Adapters and strategies"] --> PORT
    BOOT["Composition root"] --> IMP
    BOOT --> UC
    UC --> RK["ResearchKit contracts"]
    RUN["Benchmark runner"] --> UC
    RUN --> SC["Separate scorer with references"]
```

The arrows show dependencies. The domain does not depend on the interface, databases, model vendors or the network. Only `bootstrap/` creates concrete clients. The runner hands immutable predictions to the scorer after a run has finished, and the model process has no access to the hidden references.

Physics and reward logic stay in this repository and never move to ResearchKit. PredictiveMaintenanceMLOps is the model for the tracking structure, and FigureKit draws cost and state curves. ResearchKit is installed as published wheels with a lockfile of its own in this repository. The first packages are `bb-research-contracts`, `bb-research-bench` and `bb-research-testkit`. The packages for artifacts, uncertainty and integrations are optional.

Until these packages are published, `ports/research.py` describes the runner, the paired evaluation and the manifest check that this repository uses. Local test doubles in `tests/contracts/` implement the ports, and the same contract tests run against ResearchKit as soon as it is installed. The doubles are never part of the wheel, and no result of a study comes from them. A test also checks the imports of every layer. The domain may use only a short list of modules of the standard library.

A single process with a command line is sufficient for local experiments. The [design patterns](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/architecture/overview.md) with their acceptance tests apply to all labs.

## Modules

| Module | Interface | First contract test |
|---|---|---|
| `plant` | `Plant.step` | Energy is constant without an action |
| `tariff` | `ForecastPort.predict` | Negative prices are not clipped |
| `controller` | `Controller.act` | No access to later forecasts |
| `constraints` | `ConstraintSet.project` | An unsolvable step is reported explicitly |
| `episode` | `Episode.advance` | An unsolvable step ends the episode without a balance |
| `summary` | `summarise` | The summary follows from the step records only |
| `training` | `TrainingPlan.select` | No group appears in two partitions |
| `run_case` | `run_case` and `EpisodeLog` | A restart continues with the first tick without a record |

Interfaces are Python protocols with typed inputs and results. A new strategy gets an approved [entry point](https://packaging.python.org/en/latest/specifications/entry-points/), an immutable ID, a version and a contract test. Nothing is imported from user text.

## Target layout

Directories are created by the feature that fills them. The names are set in [ADR-004](../adr/ADR-004-layout-and-protocol-name.md), and [ADR-007](../adr/ADR-007-observation-reward-and-end-of-an-episode.md) adds the folder `episode/`. The folder `jsonl/` was added by DT-01-04 and `synthetic/` by DT-02-05. DT-03-01 added `training/` to the domain. The guide calls the first workflow `ci.yml`, which already exists here as `checks.yml`. The folders `apps/api/` and `apps/cli/` have no feature yet and are listed as [ideas](../planning/ideas.md).

```text
DigitalTwinRL/
  apps/{cli/,api/,web/}
  src/digitaltwinrl/
    domain/{plant/,tariff/,controller/,constraints/,episode/,training/}
    application/{run_case.py,compare.py,regret.py,training.py,export_report.py}
    ports/
    adapters/{gymnasium/,jsonl/,synthetic/,highs/,stable_baselines3/,citylearn/,boptest/}
    bootstrap/
  protocols/twin.battery/v1/{protocol.yaml,metrics.yaml,splits.json}
  data/{manifests/,fixtures/}
  research/{papers/,hypotheses/,ablations/,findings/}
  tests/{unit/,contracts/,integration/,regression/,e2e/}
  reports/{figures/,tables/,limitations.md}
  .github/workflows/{checks.yml,benchmark.yml,release.yml}
```

## Control loop

```mermaid
sequenceDiagram
    participant E as Environment
    participant F as Forecast
    participant P as Policy
    participant S as Limits
    participant R as Recorder
    E->>F: Time and state of the data
    F->>P: Only the forecast available at that time
    E->>P: Observation
    P->>S: Requested power
    S->>E: Permitted action
    E->>R: Next state and cost
    S->>R: Deviation and reason
```

The records of this loop are described in the [data contracts](data-contracts.md).

## Model and units

Positive battery power $p$ means charging at the AC connection. With time step $\Delta t$ in hours, energy $E$ in kWh and power in kW,

$$
E_{t+1}=E_t+\Delta t\left(\eta_c\max(p_t,0)-\frac{\max(-p_t,0)}{\eta_d}\right)
$$

$$
g_t=L_t-PV_t+p_t,\quad
C_t=\Delta t\left(c^{buy}_t\max(g_t,0)-c^{sell}_t\max(-g_t,0)+c^{wear}|p_t|\right).
$$

A tariff can also contain a peak charge. Each step then costs $c^{peak}\max(g_t-z_t,0)$ in addition, where $z_t$ is the highest import of the billing period before the step.

$g_t$ is the grid power, and a negative sign means feed-in. The wear term is a linear substitute model. The physical limits have to hold before the step. The permitted charging power is at most $(E_{max}-E_t)/(\eta_c\Delta t)$ and the permitted discharge at most $(E_t-E_{min})\eta_d/\Delta t$. Device and grid limits are intersected with these. If the intersection is empty, the step is reported as unsolvable and raises a defined simulation error. Energy is never corrected silently at the end.

## Episode and environment

`Episode` in `src/digitaltwinrl/domain/episode/` keeps the state between the decisions. It returns the observation, projects the request, executes the step and calculates its cost with `step_cost` from `src/digitaltwinrl/domain/tariff/`. Every strategy can use it directly with a power in kW.

`BatteryEnv` in `src/digitaltwinrl/adapters/gymnasium/` offers the same episode through [Gymnasium](https://gymnasium.farama.org/api/env/). It scales the action in $[-1,1]$ to kW and returns the negative total cost as reward. The adapter needs the optional dependency `digitaltwinrl[gymnasium]`, and the rest of the package works without it. The meaning of observation, reward and end is defined in [ADR-007](../adr/ADR-007-observation-reward-and-end-of-an-episode.md).

| End of the episode | `terminated` | `truncated` | Bootstrap from the last observation |
|---|---|---|---|
| Truly finite horizon | true | false | no |
| Episode is cut off | false | true | yes |
| Unsolvable step | true | false | no |

## Run and replay

`run_case` in `src/digitaltwinrl/application/` runs one scenario to its end. It creates the strategy, asks it once per tick, executes the request and appends a `StepRecord` to the log. If the log already contains a part of the episode, `replay` first calculates the recorded requests again and compares every value. The run then continues with the first tick without a record.

[replay_demo.py](../../examples/replay_demo.py) interrupts an episode, continues it, compares the file with the stored one byte by byte and prints the metrics of the episode. The rules are defined in [ADR-008](../adr/ADR-008-scenario-format-and-replay.md).

## Strategies

`Controller` in `src/digitaltwinrl/domain/controller/` is the interface of all strategies. `act` returns the requested battery power for an observation and a seed. Before the episode a strategy only knows a `Setting` with the limits, the cost parameters and the step length.

| ID | Strategy | Decision |
|---|---|---|
| `idle@1` | D0 | Always requests zero |
| `rule@1` | D1 | Charges at a low price, stores a surplus and covers the net load at a high price |
| `mpc@1` | D2 | Plans all predicted steps again for each decision and requests the first one |

`fit_thresholds` determines the price limits of D1 from training scenarios. `load_controllers` in `src/digitaltwinrl/bootstrap/` checks the installed entry points against the approved catalogue before it imports a strategy. Every strategy has to pass `contract_problems` in `tests/contracts/controllers.py`. [reference_demo.py](../../examples/reference_demo.py) runs both strategies on a constructed day. The rules are defined in [ADR-010](../adr/ADR-010-controller-interface-and-price-rule.md).

## MPC

`MpcController` in `src/digitaltwinrl/adapters/highs/` writes the [planning problem](../research/experiments.md) as a mixed-integer linear problem with Pyomo and solves it with HiGHS. It needs the optional dependency `digitaltwinrl[highs]`. `load_controllers` imports only the strategies that are named in its call, so the others work without these packages. `MpcController.plan` returns the whole plan for a figure or a test.

The MPC sees the forecast in its observation and nothing else about the future. Without a forecast it requests zero. The rules, including those for the peak charge, are defined in [ADR-013](../adr/ADR-013-peak-charge-and-mpc.md).

## Oracle and regret

`Oracle` in `src/digitaltwinrl/adapters/highs/` solves the same planning problem once for the whole episode with all true values. It is an optimistic bound under the limits of the strategies and is missing in the catalogue of `load_controllers`. `calculate_regrets` in `src/digitaltwinrl/application/` replays the records of all strategies under the limits of the scenario and returns the additional cost of each one. The rules are defined in [ADR-014](../adr/ADR-014-oracle-and-regret.md).

[reference_report.py](../../scripts/reference_report.py) runs D0, D1, D2 and the oracle on a constructed day and writes the [report](../../reports/reference-controllers.md). The report shows the regret apart from the comparison.

## Forecasts

`ForecastPort.predict` returns the newest `ForecastVintage` that is available at the time of a decision, or `None`. `with_forecasts` in `src/digitaltwinrl/application/` asks the port for each decision of a scenario before the first run. A vintage that is available too late is rejected there. Every strategy then finds the same vintage in its `Observation`, and `BatteryEnv` returns it as the arrays `forecast` and `forecast_mask`.

`SyntheticForecast` in `src/digitaltwinrl/adapters/synthetic/` is the first implementation. It adds an adjustable error to the true values of the scenario. An error of zero is perfect foresight, and `compare_costs` rejects a strategy with such a forecast. The rules are defined in [ADR-012](../adr/ADR-012-forecast-vintages.md).

## Training and test periods

`TrainingPlan` in `src/digitaltwinrl/domain/training/` contains the origin of each scenario and the split into training, validation and test. It cannot be created if a block, a building, a weather or a scenario belongs to two partitions or if a gap is shorter than the largest window. `load_training_plan` in `src/digitaltwinrl/bootstrap/` reads it from [splits.json](../../protocols/twin.battery/v1/splits.json).

`train` in `src/digitaltwinrl/application/` gives a `Trainer` nothing but training scenarios and a `Scaling` that was determined from them. `evaluate` runs the trained policy and stops if its state changes. `cost_scores` returns one score per episode for the paired evaluation. No learning method is connected yet. The rules are defined in [ADR-015](../adr/ADR-015-training-protocol.md).

## Equal terminal energy

`ReturnController` in `src/digitaltwinrl/domain/controller/` is a shell around any strategy. It changes a request only if the battery could otherwise not return to the target before the end of the episode. It needs a finite horizon.

`compare_costs` in `src/digitaltwinrl/application/` returns the total costs of two strategies in the same scenarios. It first checks the stored energy at the start and at the end of each episode against the rule in [protocol.yaml](../../protocols/twin.battery/v1/protocol.yaml). One episode that misses the target, failed, has no real end or belongs to an oracle blocks the whole comparison. The rules are defined in [ADR-011](../adr/ADR-011-terminal-energy-and-return.md).

## Worked step

[scenario.json](../../examples/scenario.json) contains a step without further grid limits. The battery delivers 1 kWh AC, loses about 1.05263 kWh internally and ends at 3.94737 kWh. The feed-in is 0.8 kW. If the experiment prohibits export, the discharge has to be limited to 3.2 kW beforehand.

[battery_step.py](../../examples/battery_step.py) is the reference function, and `Plant.step` in `src/digitaltwinrl/domain/plant/` is the tested module. Both check the battery only. `ConstraintSet.project` in `src/digitaltwinrl/domain/constraints/` applies the grid limits, export rules, ramps and outages before the step. Every strategy passes it ([ADR-001](../adr/ADR-001-same-information.md)). The meaning of ramps and outages is defined in [ADR-006](../adr/ADR-006-ramp-and-outage-limits.md). The account balance always uses the executed action, and the intervention rate needs both the requested and the executed value.

## Grid coupling

[coupled_step.py](../../examples/coupled_step.py) adds the grid limits to the battery function. Both limits are in kW and are positive amounts for their direction. With $n_t=L_t-PV_t$, the permitted battery power satisfies

$$
-g^{export}_{max}-n_t\leq p_t\leq g^{import}_{max}-n_t
$$

in addition to the battery limits. In the worked step without export, the discharge is limited to 3.2 kW and the grid power is zero. An empty battery with 10 kW net load and an import limit of 5 kW has no solution.

The function repeats the device limit of 4 kW. The package reads it once from a validated `BatterySpec`. An unsolvable step books no invented power balance, and the episode counts as failed with its time and cause ([ADR-005](../adr/ADR-005-infeasible-step-fails-the-episode.md)). Load shedding and curtailment of photovoltaics would be additional explicit actuators with a cost model of their own.

## User interface

One shared cursor connects stored energy, grid power, forecast and actual prices. The requested and the executed action are separate lines.

## Operation

The demo, the reference controllers and all contract tests use the local CPU profile with Python 3.12, uv, JSONL or SQLite and small fixtures. Training may use a single GPU. The two available cards, a Quadro RTX 4000 and an RTX 3050, are profiled separately, and their memory is never planned as one. An out-of-memory error stays in the result as a resource failure.

The [operating rules of ResearchKit](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/architecture/operations-and-security.md) contain the other profiles, the threat model, CI stages, observability and recovery. These points matter most here.

- Test weeks stay in an isolated volume that only the scorer reads. A deliberately overlapping ID blocks the run.
- Trained policies are loaded from permitted sources after a hash check, with Safetensors preferred.
- An unavailable strategy is never replaced silently. A fallback strategy is a variant of its own.
- CPU contract tests run on Windows and Ubuntu. Runtime is compared within one machine class only.
- GitHub Actions are pinned to full commit SHAs with `contents: read` as the default permission.

## Later components

State estimation, identification, thermal extensions and further learning methods are listed as [ideas](../planning/ideas.md).
