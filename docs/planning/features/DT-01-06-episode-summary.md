---
id: DT-01-06
title: "Episode summary and grid metrics"
epic: DT-01
status: in_progress
priority: p0
owner: unassigned
depends_on: [DT-01-04]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-01-06 Episode summary and grid metrics

Epic [DT-01](../epics/DT-01-battery-environment.md) Battery environment and replay

## Goal

Calculate every reported value of an episode from its single steps.

## Scope

- `EpisodeSummary` with terminal energy, cost, import, peak, interventions and violations
- Energy cost, total cost, throughput and remaining energy as separate values
- Load factor and mean absolute change of load for the import
- Worst week next to each total value

## Not in scope

Statistics across episodes, which come from ResearchKit. The limits of the epic apply as well.

## Acceptance

- [ ] The summary can be rebuilt completely from the step records
- [ ] Interventions and physical violations are counted separately
- [ ] The load factor is undefined without import and never zero
- [ ] Series with different sampling rates are harmonised or rejected

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `summary_rebuilt_from_steps`
- `load_factor_undefined_without_import`
- `ramp_requires_fixed_interval`
- `worst_week_reported`

## Expected artifacts

- `protocols/twin.battery/v1/metrics.yaml`

## Depends on

- [DT-01-04](DT-01-04-replay-and-scenarios.md) Scenario format, deterministic reset and replay

## Source

Section 2 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the detailed guide. No implementation and no measurement yet.
