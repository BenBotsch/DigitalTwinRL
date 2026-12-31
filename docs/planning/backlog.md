# Backlog

This file lists all features of DigitalTwinRL. The feature files contain scope, acceptance criteria and tests. The first feature, [DT-01-01](features/DT-01-01-battery-step.md), is done. It depends on [RK-01-06](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/planning/features/RK-01-06-schema-export-and-compatibility.md) in ResearchKit, which is done.

`ready` means that all dependencies are done. `idea` means that the feature needs a separate decision before it is planned. The dependencies give the order within an epic, because later features get the next free number. Dependencies between features are binding, those between epics give orientation. The [roadmap](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/planning/roadmap.md) shows the order across all repositories.

## [DT-01](epics/DT-01-battery-environment.md) Battery environment and replay

Simulate a building with photovoltaics, dynamic prices and a battery so that each step can be recalculated.

| Feature | Title | Status | Priority | Depends on |
|---|---|---|---|---|
| [DT-01-01](features/DT-01-01-battery-step.md) | Battery step with physical limits | done | p0 | RK-01-06 |
| [DT-01-02](features/DT-01-02-constraint-adapter.md) | Grid, export, ramp and outage limits | done | p0 | DT-01-01 |
| [DT-01-03](features/DT-01-03-gymnasium-environment.md) | Gymnasium environment with cost balance | in_progress | p0 | DT-01-02, DT-01-05 |
| [DT-01-04](features/DT-01-04-replay-and-scenarios.md) | Scenario format, deterministic reset and replay | planned | p0 | DT-01-03, RK-02-06 |
| [DT-01-05](features/DT-01-05-package-scaffold.md) | Package with import boundaries and CI | done | p0 | DT-01-01 |
| [DT-01-06](features/DT-01-06-episode-summary.md) | Episode summary and grid metrics | planned | p0 | DT-01-04 |
| [DT-01-07](features/DT-01-07-researchkit-packages.md) | ResearchKit as published packages | planned | p1 | DT-01-05, RK-07-02 |

## [DT-02](epics/DT-02-reference-controllers.md) Price rule, MPC and oracle

Establish strong references before any learned policy.

| Feature | Title | Status | Priority | Depends on |
|---|---|---|---|---|
| [DT-02-01](features/DT-02-01-idle-and-rule.md) | D0 and D1: idle battery and price rule | planned | p1 | DT-01-04 |
| [DT-02-02](features/DT-02-02-terminal-energy.md) | Equal terminal energy for all strategies | planned | p1 | DT-01-04 |
| [DT-02-03](features/DT-02-03-mpc.md) | D2: rolling MPC | planned | p1 | DT-02-01, DT-02-02, DT-02-05 |
| [DT-02-04](features/DT-02-04-oracle.md) | Oracle with full knowledge | planned | p1 | DT-02-03 |
| [DT-02-05](features/DT-02-05-forecast-vintages.md) | Forecast port with vintages | planned | p1 | DT-01-04 |

## [DT-03](epics/DT-03-learned-control.md) SAC, PPO and projection

Find out when a learned strategy saves cost compared with MPC.

| Feature | Title | Status | Priority | Depends on |
|---|---|---|---|---|
| [DT-03-01](features/DT-03-01-training-protocol.md) | Training protocol with chronological blocks | planned | p1 | DT-02-04 |
| [DT-03-02](features/DT-03-02-sac-and-ppo.md) | D3: SAC and PPO | planned | p1 | DT-03-01 |
| [DT-03-03](features/DT-03-03-safety-projection.md) | Projection and intervention log | planned | p1 | DT-03-02 |
| [DT-03-04](features/DT-03-04-hierarchical-control.md) | D4: MPC set point with learned corrections | planned | p1 | DT-03-03 |
| [DT-03-05](features/DT-03-05-four-strategies-demo.md) | Demo with four strategies in the same week | planned | p1 | DT-03-03 |
| [DT-03-06](features/DT-03-06-pilot-study.md) | Pilot study of MPC against SAC | planned | p1 | DT-01-06, DT-01-07, DT-03-03 |
| [DT-03-07](features/DT-03-07-release-and-benchmark-workflows.md) | Release and scheduled benchmark workflows | planned | p1 | DT-01-05, DT-03-06 |

## [DT-04](epics/DT-04-external-scenarios.md) External scenario adapter

Test the frozen strategies outside the conditions they were tuned for.

| Feature | Title | Status | Priority | Depends on |
|---|---|---|---|---|
| [DT-04-01](features/DT-04-01-market-and-weather-import.md) | Import of SMARD and DWD data | planned | p2 | DT-03-03 |
| [DT-04-02](features/DT-04-02-disturbance-suite.md) | New weather block, sensor outage and model error | planned | p2 | DT-04-01 |
| [DT-04-03](features/DT-04-03-citylearn-and-boptest.md) | Adapters for CityLearn and BOPTEST | planned | p2 | DT-04-02 |
| [DT-04-04](features/DT-04-04-forecast-comparison.md) | Forecast models and their economic effect | planned | p2 | DT-04-01 |

Unplanned extensions are in the list of [ideas](ideas.md). The [guide coverage](guide-coverage.md) shows the origin of each entry.

## Dependencies on other repositories

| Feature | Repository | Title |
|---|---|---|
| [RK-01-06](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/planning/features/RK-01-06-schema-export-and-compatibility.md) | ResearchKit | Schema export with valid, invalid and older examples |
| [RK-02-06](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/planning/features/RK-02-06-cli.md) | ResearchKit | Command line for validate, run and compare |
| [RK-07-02](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/planning/features/RK-07-02-first-release.md) | ResearchKit | First release of contracts and bench |
