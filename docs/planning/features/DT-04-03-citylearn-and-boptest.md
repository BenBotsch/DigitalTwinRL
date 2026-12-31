---
id: DT-04-03
title: "Adapters for CityLearn and BOPTEST"
epic: DT-04
status: planned
priority: p2
owner: unassigned
depends_on: [DT-04-02]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-04-03 Adapters for CityLearn and BOPTEST

Epic [DT-04](../epics/DT-04-external-scenarios.md) External scenario adapter

## Goal

Compare results on established simulators.

## Scope

- Adapter for initialisation, forecast, step and KPI query
- KPIs for cost, grid load and self-consumption kept apart

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] The domain layer imports neither simulator
- [ ] Differences in units and sign are tested
- [ ] Simulator formats are translated in the adapter only

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `adapter_contract`
- `unit_conversion`
- `kpi_mapping`

## Expected artifacts

- `src/digitaltwinrl/adapters/citylearn/`
- `src/digitaltwinrl/adapters/boptest/`

## Depends on

- [DT-04-02](DT-04-02-disturbance-suite.md) New weather block, sensor outage and model error

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide. Sections 2 and 3 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
- 2026-12-31: Compared with the detailed guide. Scope, acceptance and tests extended and planned paths changed as proposed in [ADR-004](../../adr/ADR-004-layout-and-protocol-name.md).
