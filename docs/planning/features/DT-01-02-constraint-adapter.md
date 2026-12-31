---
id: DT-01-02
title: "Grid, export, ramp and outage limits"
epic: DT-01
status: in_progress
priority: p0
owner: unassigned
depends_on: [DT-01-01]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-01-02 Grid, export, ramp and outage limits

Epic [DT-01](../epics/DT-01-battery-environment.md) Battery environment and replay

## Goal

Intersect all limits before an action is executed.

## Scope

- Device and grid limits, export rules, ramps and outages
- Explicit unsolvable state when the intersection is empty
- `ConstraintSet.project` with import and export limits in kW as positive amounts
- `ConstraintEvent` with bound, requested and projected power, cause and solvability
- Reference case from `examples/coupled_step.py`

## Not in scope

Load shedding and curtailment of photovoltaics. The limits of the epic apply as well.

## Acceptance

- [ ] Prohibited export limits the discharge in the worked step to 3.2 kW
- [ ] An empty intersection raises a defined simulation error
- [ ] An unsolvable step books no power balance, and the episode fails with its time and cause
- [ ] Interventions and physical violations are recorded as different quantities

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `no_export_limits_discharge`
- `empty_intersection`
- `infeasible_grid`

## Expected artifacts

- `src/digitaltwinrl/domain/constraints/`

## Depends on

- [DT-01-01](DT-01-01-battery-step.md) Battery step with physical limits

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide. Sections 2, 3 and 7 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
- 2026-12-31: Compared with the detailed guide. Scope, acceptance and tests extended and planned paths changed as proposed in [ADR-004](../../adr/ADR-004-layout-and-protocol-name.md).
