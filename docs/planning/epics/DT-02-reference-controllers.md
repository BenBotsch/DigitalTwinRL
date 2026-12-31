---
id: DT-02
title: "Price rule, MPC and oracle"
status: planned
priority: p1
depends_on: [DT-01]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-02 Price rule, MPC and oracle

## Goal

Establish strong references before any learned policy.

## Acceptance

All strategies end with the same stored energy. Only the oracle has access to the future.

## Not in scope

The oracle is an optimistic bound and no competitor.

## Depends on

- [DT-01](DT-01-battery-environment.md)

## Features

| Feature | Title | Depends on |
|---|---|---|
| [DT-02-01](../features/DT-02-01-idle-and-rule.md) | D0 and D1: idle battery and price rule | [DT-01-04](../features/DT-01-04-replay-and-scenarios.md) |
| [DT-02-02](../features/DT-02-02-terminal-energy.md) | Equal terminal energy for all strategies | [DT-01-04](../features/DT-01-04-replay-and-scenarios.md) |
| [DT-02-03](../features/DT-02-03-mpc.md) | D2: rolling MPC | [DT-02-01](../features/DT-02-01-idle-and-rule.md), [DT-02-02](../features/DT-02-02-terminal-energy.md), [DT-02-05](../features/DT-02-05-forecast-vintages.md) |
| [DT-02-04](../features/DT-02-04-oracle.md) | Oracle with full knowledge | [DT-02-03](../features/DT-02-03-mpc.md) |
| [DT-02-05](../features/DT-02-05-forecast-vintages.md) | Forecast port with vintages | [DT-01-04](../features/DT-01-04-replay-and-scenarios.md) |

## Source

The epic comes from [chapter 12](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/source/12-backlog.md) of the guide. The deliverable and the acceptance are repeated in section 7 of the [detailed guide](../../source/DigitalTwinRL.md).
