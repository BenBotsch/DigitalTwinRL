<div align="center">

# DigitalTwinRL

**Reproducible comparisons of rule-based control, model predictive control and reinforcement learning in simulated energy systems.**

[![CI](https://github.com/BenBotsch/DigitalTwinRL/actions/workflows/checks.yml/badge.svg?branch=develop)](https://github.com/BenBotsch/DigitalTwinRL/actions/workflows/checks.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776ab?logo=python&logoColor=white)
![Simulation only](https://img.shields.io/badge/scope-simulation_only-4b5563)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[Results](#results) · [Limits](#limits) · [Documentation](docs/README.md) · [Portfolio](https://portfolio.bennybotsch.workers.dev/en/)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/banner-dark.svg">
  <img alt="The planned comparison in five steps: a scenario with photovoltaics, prices and a battery, the same observation for all methods, a decision by a rule, MPC or reinforcement learning, physical limits and a score of the cost at equal end energy" src="docs/readme/banner.svg">
</picture>

</div>

DigitalTwinRL examines when a learned strategy saves cost compared with model predictive control. All
strategies get the same information, obey the same physical limits and finish with the same stored
energy.

> **Status.** This repository contains the plan, an installable package with a tested battery model,
> constraint adapter, Gymnasium environment, replay of recorded episodes, episode metrics, two
> simple strategies, model predictive control, an oracle as optimistic bound and a training protocol
> with separate periods, reference functions for the battery and the grid limits and constructed
> example scenarios. There is no trained policy yet, and no strategies have been compared in a
> study.

## Contents

- [Overview](#overview)
- [How it works](#how-it-works)
- [Installation](#installation)
- [Usage](#usage)
- [Results](#results)
- [Limits](#limits)
- [Project layout](#project-layout)
- [Development](#development)
- [License](#license)

## Overview

- **Same information.** Every strategy gets the same observation and forecast. Only the oracle sees
  the future, and it is reported separately.
- **Equal end state.** All strategies finish with the same stored energy, so none of them wins by
  using up the initial charge.
- **Limits before the step.** Physical limits hold before a step is executed. Energy is never
  corrected silently afterwards.
- **Simulation only.** The project never connects to real actuators.

| Part | Where |
|---|---|
| Battery, limits, tariff and episodes | `src/digitaltwinrl/domain/` |
| Runner, comparison and regret | `src/digitaltwinrl/application/` |
| Gymnasium environment, MPC and oracle with HiGHS, episode records and synthetic forecasts | `src/digitaltwinrl/adapters/` |
| Rules and metrics of a comparison | `protocols/twin.battery/v1/` |
| Constructed scenarios with their manifests | `data/` and the [data card](DATA_CARD.md) |
| Training protocol with separate periods | `protocols/twin.battery/v1/splits.json` and [ADR-015](docs/adr/ADR-015-training-protocol.md) |
| Report of the reference strategies and the oracle | [reports/reference-controllers.md](reports/reference-controllers.md) |
| Model, units and boundaries | [docs/architecture/overview.md](docs/architecture/overview.md) |
| Strategies, training protocol and acceptance | [docs/research/experiments.md](docs/research/experiments.md) |

## How it works

### Battery step

Positive power means charging at the AC connection. With a time step of $\Delta t$ hours, the stored
energy $E$ in kWh follows the power $p$ in kW.

$$
E_{t+1}=E_t+\Delta t\left(\eta_c\max(p_t,0)-\frac{\max(-p_t,0)}{\eta_d}\right)
$$

The reference function `battery_step` limits the requested power before it applies the step. The
limits are a device limit of 4 kW, the room left up to 9 kWh and the energy stored above 1 kWh, with
an efficiency of 0.95 in each direction. It returns the new energy and the executed power, and it
raises an error for a value that is not finite, a state outside the bounds or an invalid parameter.

### Grid limits

The constraint adapter also keeps the power within the import and export limits of the grid, a ramp
limit in kW per hour and outages of battery and grid. An outage of the battery sets its power to
zero at once. During an outage of the grid the battery has to balance the net load exactly. An
episode fails at the first step for which no battery power is permitted.
[ADR-006](docs/adr/ADR-006-ramp-and-outage-limits.md) explains the choices for ramps and outages.

### Training protocol

The pilot data is constructed. It consists of 16 consecutive weeks of quarter hours with two
buildings each. Eight weeks are the training, two are the validation and four are the test, and one
week is left out after the training and after the validation. Training accepts only scenarios of the
training weeks and the seeds of the plan. The evaluation checks that a trained policy does not
change during an episode. No policy has been trained yet.

### Planned first demo

A building has photovoltaics, dynamic electricity prices and a battery. Four strategies control the
same simulated week. Visitors change the forecast error with a slider and observe stored energy, grid
power, energy price, interventions and total cost.

```mermaid
flowchart TD
    A["Scenario and time step"] --> B["Simulated plant state"]
    B --> C["Sensor adapter with disturbances"]
    C --> D["State estimation and forecast"]
    D --> E["Rule, MPC or RL"]
    E --> F["Limits and fallback strategy"]
    F --> G["Executed power"]
    G --> B
    F --> H["Cost, interventions and errors"]
```

### Strategies

The research plan lists these strategies. The main metric is the cost difference to the model
predictive controller D2 with an equal terminal state.

| Strategy | Idea | State |
|---|---|---|
| D0 | Inactive battery, which gives the cost without control | implemented |
| D1 | Price limits from training and a rule for the photovoltaic surplus, never sells stored energy | implemented |
| D2 | Rolling model predictive control with released forecasts, only the first action is executed | implemented |
| D3 | PPO and SAC with the same observation and the same safety projection | planned |
| D4 | Set point from model predictive control, reinforcement learning for fast deviations | planned |
| Oracle | Fully known future with the same physical limits, reported separately | implemented |

## Installation

The project needs Python 3.12 and [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/BenBotsch/DigitalTwinRL.git
cd DigitalTwinRL
uv sync --frozen
```

The simulator itself needs no library. The optional extras `gymnasium` and `highs` add the
environment for learned strategies and the model predictive control, and the development group
installs both.

## Usage

**Run the demos.** They need neither a GPU nor a key.

```sh
uv run python examples/plant_demo.py
uv run python examples/replay_demo.py
uv run python examples/reference_demo.py
```

The first demo executes the worked step of the example scenario and prints the requested power, the
executed power and the stored energy. The second demo interrupts an episode with random requests,
continues it, replays it from its record and prints its metrics. The third demo runs an idle battery
and a price rule on a constructed day. It shows that a comparison is blocked if the rule uses up the
initial energy, and it repeats both runs with a return to this energy. Its costs are no result,
because the data is invented.

**Write the report again.** The command runs the reference strategies and the oracle on the same day
and writes the [report](reports/reference-controllers.md) and its JSON file.

```sh
uv run python scripts/reference_report.py
```

**Write the split again.** The command writes the index of the constructed weeks, its manifest and
the split of the protocol.

```sh
uv run python scripts/training_protocol.py
```

**Reference functions.** Both scripts run their assertions and print nothing when they hold.

```sh
uv run python examples/battery_step.py
uv run python examples/coupled_step.py
```

**One step in code.** The battery holds 5 kWh and is asked to discharge with 5 kW for a quarter of an
hour. Run it from the repository root.

```sh
uv run python -c "from examples.battery_step import battery_step; print(battery_step(5, -5))"
```

```text
(3.947368421052632, -4.0)
```

## Results

### Limits of the battery

These values come from the reference function on the example scenario and on a constructed request
profile. They show how the limits act. No control strategy is involved.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/results-dark.svg">
  <img alt="Requested and executed battery power over six hours above the stored energy. Requests of 5 kW and of 6 kW discharge are cut to 4 kW, and the executed power drops to zero once the energy reaches the bound of 9 kWh or 1 kWh" src="docs/readme/results.svg">
</picture>

| Case | Energy before | Requested | Executed | Energy after |
|---|---:|---:|---:|---:|
| Example scenario, power limit | 5.000 kWh | -5.00 kW | -4.00 kW | 3.947 kWh |
| Upper bound within reach | 8.800 kWh | 5.00 kW | 0.84 kW | 9.000 kWh |
| Full battery | 9.000 kWh | 5.00 kW | 0.00 kW | 9.000 kWh |
| Lower bound within reach | 1.632 kWh | -6.00 kW | -2.40 kW | 1.000 kWh |

**What the figure shows.**

- During the first hour the battery takes the limit of 4 kW instead of the requested 5 kW. The same
  limit cuts the later request to discharge with 6 kW.
- Close to a bound the executed power shrinks so that the energy ends exactly on the bound. After that
  the battery executes no further power in that direction.
- Where the dashed line of the request disappears behind the solid line, the request was executed
  unchanged.

The values are stored in [docs/readme/results.json](docs/readme/results.json). This command runs the
profile again and redraws the figure.

```sh
uv run --with "figurekit @ git+https://github.com/BenBotsch/FigureKit@d3040f8" python docs/readme/figures.py
```

### Reference strategies on a constructed day

The data is invented. The table shows that the comparison works and supports no statement about a
real building, a tariff or the order of the strategies. All strategies got the same forecast and end
with 5 kWh. The oracle knows the whole day in advance, is an optimistic bound and takes no part in the
comparison. The regret is the total cost of a strategy minus the total cost of the oracle.

| Strategy | Total cost | Peak import | Throughput | Regret |
|---|---:|---:|---:|---:|
| D0, inactive battery | 5.0064 EUR | 2.83 kW | 0.00 kWh | 2.2786 EUR |
| D1, price rule | 3.9726 EUR | 4.70 kW | 19.65 kWh | 1.2448 EUR |
| D2, model predictive control | 2.7468 EUR | 4.70 kW | 24.03 kWh | 0.0190 EUR |
| Oracle | 2.7278 EUR | 4.70 kW | 24.03 kWh | bound |

All values, including interventions, violations and the stored energy at the end, are in the
[report of the reference strategies](reports/reference-controllers.md).

## Limits

The first version is a simulation model. A digital twin of a real plant also needs continuous
synchronisation, identification and validation against measured data. The public project never
connects to real actuators.

All scenarios are constructed and describe no real building or tariff. There is no trained policy
and no study yet. One constructed day is no evidence for a difference between strategies, and the
quantile shares behind the price limits of D1, the terminal weight of D2 and the forecast error were
chosen for the demonstration and not tuned. Results on the constructed weeks show the mechanics and
support no statement about a real household. Curtailment of photovoltaic power is not part of the
model. The external sources in the [data card](DATA_CARD.md) stay blocked until a manifest records
origin, licence, permitted use and digest.

## Project layout

```text
src/digitaltwinrl/  domain, application, ports, adapters and composition root
protocols/          rules, metrics and split of a comparison under twin.battery@1
data/               constructed scenarios, the index of the weeks and their manifests
examples/           demos, reference functions, example scenario and study plan template
reports/            report of the reference strategies and the oracle
scripts/            reference report, training protocol and planning check
tests/              unit, integration and contract tests
docs/               architecture, decisions, planning, research and this README's figures
```

## Development

```sh
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run python -m unittest discover -s tests
uv run python scripts/validate_planning.py
```

The contract tests against ResearchKit are skipped until its packages are installed. CI runs these
checks and the examples on Ubuntu and Windows. Work happens on `develop`, `main` receives releases,
and [CONTRIBUTING.md](CONTRIBUTING.md) describes the steps. The documentation covers the
[architecture](docs/architecture/overview.md), the [data contracts](docs/architecture/data-contracts.md),
the [experiments](docs/research/experiments.md), the [research register](docs/research/register.md),
the [data card](DATA_CARD.md), the [backlog](docs/planning/backlog.md) with 4 epics and 23 features
and the [decisions](docs/adr/README.md). Contracts, benchmark rules and the roadmap across all
repositories live in [ResearchKit](https://github.com/BenBotsch/ResearchKit). Rules for contributors
and coding agents are in [AGENTS.md](AGENTS.md).

## License

The code is available under the [MIT license](LICENSE). Datasets, models and papers keep their own
terms.
