---
id: DT-01
title: "Battery environment and replay"
status: planned
priority: p0
depends_on: [RK-02]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-01 Battery environment and replay

## Goal

Simulate a building with photovoltaics, dynamic prices and a battery so that each step can be recalculated.

## Acceptance

Balance tests pass and the reset is deterministic.

## Not in scope

No connection to real actuators. The first version is a simulation model and not a digital twin of a real plant.

## Depends on

- [RK-02](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/planning/epics/RK-02-offline-runner.md)

## Features

| Feature | Title | Depends on |
|---|---|---|
| [DT-01-01](../features/DT-01-01-battery-step.md) | Battery step with physical limits | [RK-01-06](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/planning/features/RK-01-06-schema-export-and-compatibility.md) |
| [DT-01-02](../features/DT-01-02-constraint-adapter.md) | Grid, export, ramp and outage limits | [DT-01-01](../features/DT-01-01-battery-step.md) |
| [DT-01-03](../features/DT-01-03-gymnasium-environment.md) | Gymnasium environment with cost balance | [DT-01-02](../features/DT-01-02-constraint-adapter.md), [DT-01-05](../features/DT-01-05-package-scaffold.md) |
| [DT-01-04](../features/DT-01-04-replay-and-scenarios.md) | Scenario format, deterministic reset and replay | [DT-01-03](../features/DT-01-03-gymnasium-environment.md), [RK-02-06](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/planning/features/RK-02-06-cli.md) |
| [DT-01-05](../features/DT-01-05-package-scaffold.md) | Package with import boundaries and CI | [DT-01-01](../features/DT-01-01-battery-step.md) |
| [DT-01-06](../features/DT-01-06-episode-summary.md) | Episode summary and grid metrics | [DT-01-04](../features/DT-01-04-replay-and-scenarios.md) |
| [DT-01-07](../features/DT-01-07-researchkit-packages.md) | ResearchKit as published packages | [DT-01-05](../features/DT-01-05-package-scaffold.md), [RK-07-02](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/planning/features/RK-07-02-first-release.md) |

## Source

The epic comes from [chapter 12](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/source/12-backlog.md) of the guide. The deliverable and the acceptance are repeated in section 7 of the [detailed guide](../../source/DigitalTwinRL.md).
