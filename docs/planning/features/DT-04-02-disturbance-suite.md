---
id: DT-04-02
title: "New weather block, sensor outage and model error"
epic: DT-04
status: planned
priority: p2
owner: unassigned
depends_on: [DT-04-01]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-04-02 New weather block, sensor outage and model error

Epic [DT-04](../epics/DT-04-external-scenarios.md) External scenario adapter

## Goal

Measure how the strategies behave under disturbances.

## Scope

- Sensor outage, price change and wrong battery parameters
- Hierarchical evaluation over scenarios and training seeds
- Single disturbances with a change of the price sign, four missing measurements, a forecast that arrives one step late, reduced capacity and a changed efficiency
- Combined stress week after the single disturbances
- Regret against an oracle with identical limits

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] All strategies face the same disturbances
- [ ] Violations and interventions are reported next to the cost
- [ ] The controller state is reset for each variant
- [ ] Training seed and scenario seed are logged for each variant

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `sensor_outage`
- `price_shift`
- `model_mismatch`
- `late_forecast`
- `reduced_capacity`
- `combined_stress_week`
- `controller_reset`

## Expected artifacts

- `reports/disturbances.md`

## Depends on

- [DT-04-01](DT-04-01-market-and-weather-import.md) Import of SMARD and DWD data

## Source

[Chapter 4](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/source/04-benchmarks.md), [chapter 7](../../source/07-digitaltwinrl.md) of the guide. Section 2 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
- 2026-12-31: Compared with the detailed guide. Scope, acceptance and tests extended.
