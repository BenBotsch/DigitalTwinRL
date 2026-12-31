# DigitalTwinRL

**Reproducible comparisons of rule-based control, model predictive control and reinforcement learning in simulated energy systems.**

DigitalTwinRL examines when a learned strategy saves cost compared with model predictive control. All strategies get the same information, obey the same physical limits and finish with the same stored energy.

> **Status.** This repository contains the plan, an installable package with a tested battery model, constraint adapter, Gymnasium environment, replay of recorded episodes, episode metrics, two simple strategies, model predictive control, an oracle as optimistic bound and a training protocol with separate periods, reference functions for the battery and the grid limits and constructed example scenarios. There is no trained policy yet, and no strategies have been compared in a study.

## Try the battery step and the replay

The demos need [uv](https://docs.astral.sh/uv/) and neither a GPU nor a key.

```sh
uv run python examples/plant_demo.py
uv run python examples/replay_demo.py
uv run python examples/reference_demo.py
uv run python -m unittest discover -s tests
```

The first demo executes the worked step of the example scenario and prints the requested power, the executed power and the stored energy. The second demo interrupts an episode with random requests, continues it, replays it from its record and prints its metrics. The third demo runs an idle battery and a price rule on a constructed day. It shows that a comparison is blocked if the rule uses up the initial energy, and it repeats both runs with a return to this energy. Its costs are no result, because the data is invented. The [report of the reference strategies](reports/reference-controllers.md) compares them with model predictive control and the oracle on the same day, and `uv run python scripts/reference_report.py` writes it again. The reference functions `examples/battery_step.py` and `examples/coupled_step.py` run their assertions and print nothing when they hold.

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
- [Backlog](docs/planning/backlog.md) with 4 epics and 23 features
- [Decisions](docs/adr/README.md)
- [All documents](docs/README.md)

Contracts, benchmark rules and the roadmap across all repositories live in [ResearchKit](https://github.com/BenBotsch/ResearchKit).

## Licence

The code is available under the [MIT licence](LICENSE). Datasets, models and papers keep their own terms.
