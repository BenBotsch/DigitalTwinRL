# Guide coverage

This table shows where the content of the [detailed guide](../source/DigitalTwinRL.md) is used. Content that applies to all labs is maintained in ResearchKit and is linked instead of copied.

| Section of the guide | Place | Features |
|---|---|---|
| Main question, description and first demo | [README](../../README.md) | [DT-03-05](features/DT-03-05-four-strategies-demo.md), [DT-03-06](features/DT-03-06-pilot-study.md) |
| 1 Model and units, example step | [Architecture](../architecture/overview.md), [scenario.json](../../examples/scenario.json) | [DT-01-01](features/DT-01-01-battery-step.md), [DT-01-04](features/DT-01-04-replay-and-scenarios.md) |
| 1 Battery reference function | [battery_step.py](../../examples/battery_step.py) | [DT-01-01](features/DT-01-01-battery-step.md) |
| 1 Comparison plan D0 to D4 and oracle | [Experiments](../research/experiments.md) | [DT-02-01](features/DT-02-01-idle-and-rule.md), [DT-02-03](features/DT-02-03-mpc.md), [DT-02-04](features/DT-02-04-oracle.md), [DT-03-02](features/DT-03-02-sac-and-ppo.md), [DT-03-04](features/DT-03-04-hierarchical-control.md) |
| 1 Equal information and terminal energy | [ADR-001](../adr/ADR-001-same-information.md), [ADR-002](../adr/ADR-002-equal-terminal-energy.md) | [DT-02-02](features/DT-02-02-terminal-energy.md), [DT-02-05](features/DT-02-05-forecast-vintages.md) |
| 1 Reward and training protocol | [Experiments](../research/experiments.md) | [DT-01-03](features/DT-01-03-gymnasium-environment.md), [DT-03-01](features/DT-03-01-training-protocol.md) |
| 1 Extension with external data and forecasts | [Experiments](../research/experiments.md), [data card](../../DATA_CARD.md) | [DT-04-01](features/DT-04-01-market-and-weather-import.md), [DT-04-03](features/DT-04-03-citylearn-and-boptest.md), [DT-04-04](features/DT-04-04-forecast-comparison.md) |
| 1 Further components | [Ideas](ideas.md) | none |
| 2 Control loop and records | [Architecture](../architecture/overview.md), [data contracts](../architecture/data-contracts.md) | [DT-01-02](features/DT-01-02-constraint-adapter.md), [DT-01-04](features/DT-01-04-replay-and-scenarios.md), [DT-01-06](features/DT-01-06-episode-summary.md), [DT-02-05](features/DT-02-05-forecast-vintages.md) |
| 2 Optimisation problem | [Experiments](../research/experiments.md) | [DT-02-03](features/DT-02-03-mpc.md) |
| 2 Interface of reinforcement learning | [Experiments](../research/experiments.md) | [DT-01-03](features/DT-01-03-gymnasium-environment.md), [DT-03-02](features/DT-03-02-sac-and-ppo.md) |
| 2 Grid metrics | [Experiments](../research/experiments.md) | [DT-01-06](features/DT-01-06-episode-summary.md) |
| 2 Test of the grid coupling | [coupled_step.py](../../examples/coupled_step.py), [ADR-005](../adr/ADR-005-infeasible-step-fails-the-episode.md) | [DT-01-02](features/DT-01-02-constraint-adapter.md) |
| 2 Disturbance catalogue | [Experiments](../research/experiments.md) | [DT-04-02](features/DT-04-02-disturbance-suite.md) |
| 3 Boundaries, layout and modules | [Architecture](../architecture/overview.md), [ADR-004](../adr/ADR-004-layout-and-protocol-name.md) | [DT-01-05](features/DT-01-05-package-scaffold.md), [DT-03-07](features/DT-03-07-release-and-benchmark-workflows.md) |
| 3 Design patterns | [ResearchKit architecture](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/architecture/overview.md) | [DT-01-05](features/DT-01-05-package-scaffold.md) |
| 4 Shared data model, metric format, API, CLI, MCP, run states and SQL | [ResearchKit data contracts](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/architecture/data-contracts.md), [ideas](ideas.md) for an own API and CLI | RK-01, RK-02, RK-06 |
| 4 Study plan | [study-plan.json](../../examples/study-plan.json), [data contracts](../architecture/data-contracts.md) | [DT-03-06](features/DT-03-06-pilot-study.md) |
| 5 Fair comparison, suites, statistics, new methods and versions | [Experiments](../research/experiments.md), [ResearchKit benchmarks](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/architecture/benchmarking.md) | [DT-03-01](features/DT-03-01-training-protocol.md), [DT-03-06](features/DT-03-06-pilot-study.md) |
| 5 Monthly update and register fields | [Research register](../research/register.md), [register process](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/research/register-process.md) | none |
| 6 Operating profiles, threat model, CI, observability and recovery | [Architecture](../architecture/overview.md), [ResearchKit operations](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/architecture/operations-and-security.md) | [DT-01-05](features/DT-01-05-package-scaffold.md), [DT-03-07](features/DT-03-07-release-and-benchmark-workflows.md) |
| 7 First four epics | [Backlog](backlog.md) | DT-01 to DT-04 |
| 7 Test doubles until the release of ResearchKit | Scope of the package feature | [DT-01-05](features/DT-01-05-package-scaffold.md), [DT-01-07](features/DT-01-07-researchkit-packages.md) |
| 7 First issue | The test `infeasible_grid` belongs to the grid limits, the other tests to the battery step | [DT-01-01](features/DT-01-01-battery-step.md), [DT-01-02](features/DT-01-02-constraint-adapter.md) |
| 7 Instructions for coding agents | [AGENTS.md](../../AGENTS.md) | none |
| 7 Definition of done | [Definition of done](definition-of-done.md) | all |
| 7 Release report | [Report template](../research/report-template.md) | [DT-03-06](features/DT-03-06-pilot-study.md), [DT-03-07](features/DT-03-07-release-and-benchmark-workflows.md) |

The guide proposes the labels `type:feature`, `scope:digitaltwinrl` and `priority:high` for the first issue. They did not exist on GitHub on 2026-12-31. Creating them is a decision of the maintainer.

RK-04, the shared interview logic, is mentioned in section 7 but has no use in this repository.
