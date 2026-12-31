---
id: DT-01-03
title: "Gymnasium environment with cost balance"
epic: DT-01
status: in_progress
priority: p0
owner: unassigned
depends_on: [DT-01-02, DT-01-05]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-01-03 Gymnasium environment with cost balance

Epic [DT-01](../epics/DT-01-battery-environment.md) Battery environment and replay

## Goal

Offer the simulator through a standard interface.

## Scope

- Observation, action, reward and costs in fixed units
- Termination distinguished from an external time limit
- Reward from operating cost, wear and intervention cost fixed in advance
- Normalised action in [-1, 1] that is mapped to kW and then projected
- Observation with state of charge, last permitted measurement, time as sine and cosine and a mask for missing values
- Remaining time in the observation when the horizon is truly finite

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] Costs are calculated from the executed action
- [ ] The bootstrap target treats a time limit differently from a real end of the episode
- [ ] Each episode reproduces its energy and cost balance
- [ ] A missing measurement is visible in the mask and never replaced silently
- [ ] An unsolvable step ends the episode, which counts as failed with its time and cause ([ADR-005](../../adr/ADR-005-infeasible-step-fails-the-episode.md))

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `cost_uses_executed_action`
- `truncation_vs_termination`
- `negative_price`
- `balance_reproduced`
- `action_scaling`
- `missing_measurement_mask`
- `infeasible_step_fails_episode`

## Expected artifacts

- `src/digitaltwinrl/adapters/gymnasium/`

## Depends on

- [DT-01-02](DT-01-02-constraint-adapter.md) Grid, export, ramp and outage limits
- [DT-01-05](DT-01-05-package-scaffold.md) Package with import boundaries and CI

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide. Section 2 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
- 2026-12-31: Compared with the detailed guide. Scope, acceptance and tests extended, planned paths changed as proposed in [ADR-004](../../adr/ADR-004-layout-and-protocol-name.md) and dependency on DT-01-05 added.
- 2026-12-31: The maintainer moved the criterion about the failed episode from [DT-01-02](DT-01-02-constraint-adapter.md) to this feature.
