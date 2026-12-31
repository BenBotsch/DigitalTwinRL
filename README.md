# DigitalTwinRL

**Reproducible comparisons of rule-based control, model predictive control and reinforcement learning in simulated energy systems.**

DigitalTwinRL examines when a learned strategy saves cost compared with model predictive control. All strategies get the same information, obey the same physical limits and finish with the same stored energy.

> **Status.** This repository contains the plan, a tested battery model in `src/`, reference functions for the battery and the grid limits and an example scenario. There is no environment and no trained policy yet, and nothing has been measured.

## Try the battery step

```sh
python examples/battery_step.py
python examples/coupled_step.py
python -m unittest discover -s tests
```

The first two commands run the assertions of the reference functions and print nothing when they hold.

## First demo

A building has photovoltaics, dynamic electricity prices and a battery. Four strategies control the same simulated week. Visitors change the forecast error with a slider and observe stored energy, grid power, energy price, interventions and total cost.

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

## Limits

The first version is a simulation model. A digital twin of a real plant also needs continuous synchronisation, identification and validation against measured data. The public project never connects to real actuators.

## Documentation

- [Architecture](docs/architecture/overview.md)
- [Experiments](docs/research/experiments.md) and [research register](docs/research/register.md)
- [Data card](DATA_CARD.md)
- [Backlog](docs/planning/backlog.md) with 4 epics and 22 features
- [Decisions](docs/adr/README.md)
- [All documents](docs/README.md)

Contracts, benchmark rules and the roadmap across all repositories live in [ResearchKit](https://github.com/BenBotsch/ResearchKit).

## Licence

The code is available under the [MIT licence](LICENSE). Datasets, models and papers keep their own terms.
