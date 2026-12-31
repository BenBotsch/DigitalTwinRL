---
id: DT-01-02
title: "Grid, export, ramp and outage limits"
epic: DT-01
status: planned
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

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] Prohibited export limits the discharge in the worked step to 3.2 kW
- [ ] An empty intersection raises a defined simulation error

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `no_export_limits_discharge`
- `empty_intersection`

## Expected artifacts

- `src/digitaltwinrl/domain/constraints.py`

## Depends on

- [DT-01-01](DT-01-01-battery-step.md) Battery step with physical limits

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide.

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
