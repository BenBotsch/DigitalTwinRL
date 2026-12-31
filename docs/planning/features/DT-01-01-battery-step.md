---
id: DT-01-01
title: "Battery step with physical limits"
epic: DT-01
status: ready
priority: p0
owner: unassigned
depends_on: [RK-01-06]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-01-01 Battery step with physical limits

Epic [DT-01](../epics/DT-01-battery-environment.md) Battery environment and replay

## Goal

Move the reference function into a tested domain module.

## Scope

- Function from `examples/battery_step.py`
- Positive power means charging at the AC connection
- Limits applied before the step
- Validated `BatterySpec` as the only source of the battery limits
- `Plant.step` as the interface of the module

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] The worked step ends at about 3.94737 kWh and feeds 0.8 kW into the grid
- [ ] NaN and an invalid efficiency are rejected
- [ ] Energy is never corrected silently at the end
- [ ] The energy stays constant without an action

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `full_battery`
- `empty_battery`
- `nan_rejected`
- `invalid_efficiency`
- `worked_step`
- `idle_keeps_energy`

## Expected artifacts

- `src/digitaltwinrl/domain/plant/`
- Test report, fixture manifest and known limits

## Depends on

- [RK-01-06](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/planning/features/RK-01-06-schema-export-and-compatibility.md) Schema export with valid, invalid and older examples

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide. Sections 3 and 7 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
- 2026-12-31: Compared with the detailed guide. Scope, acceptance and tests extended and planned paths changed as proposed in [ADR-004](../../adr/ADR-004-layout-and-protocol-name.md).
- 2026-12-31: Set to ready, because RK-01-06 is done in ResearchKit.
