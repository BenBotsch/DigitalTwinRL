---
id: DT-04
title: "External scenario adapter"
status: planned
priority: p2
depends_on: [DT-03]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-04 External scenario adapter

## Goal

Test the frozen strategies outside the conditions they were tuned for.

## Acceptance

A new weather block and a sensor outage run without hidden data leaks.

## Not in scope

A wholesale price is not a household tariff.

## Depends on

- [DT-03](DT-03-learned-control.md)

## Features

| Feature | Title | Depends on |
|---|---|---|
| [DT-04-01](../features/DT-04-01-market-and-weather-import.md) | Import of SMARD and DWD data | [DT-03-03](../features/DT-03-03-safety-projection.md) |
| [DT-04-02](../features/DT-04-02-disturbance-suite.md) | New weather block, sensor outage and model error | [DT-04-01](../features/DT-04-01-market-and-weather-import.md) |
| [DT-04-03](../features/DT-04-03-citylearn-and-boptest.md) | Adapters for CityLearn and BOPTEST | [DT-04-02](../features/DT-04-02-disturbance-suite.md) |
| [DT-04-04](../features/DT-04-04-forecast-comparison.md) | Forecast models and their economic effect | [DT-04-01](../features/DT-04-01-market-and-weather-import.md) |

## Source

The epic comes from [chapter 12](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/source/12-backlog.md) of the guide. The deliverable and the acceptance are repeated in section 7 of the [detailed guide](../../source/DigitalTwinRL.md).
