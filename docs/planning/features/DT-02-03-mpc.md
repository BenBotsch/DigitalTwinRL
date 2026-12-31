---
id: DT-02-03
title: "D2: rolling MPC"
epic: DT-02
status: in_progress
priority: p1
owner: unassigned
depends_on: [DT-02-01, DT-02-02, DT-02-05]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-02-03 D2: rolling MPC

Epic [DT-02](../epics/DT-02-reference-controllers.md) Price rule, MPC and oracle

## Goal

Provide the primary reference.

## Scope

- LP or MILP with Pyomo or CVXPY and HiGHS
- Only the first action is executed
- Binary mode that prevents simultaneous charging and discharging
- Objective with step cost, optional peak charge and soft terminal term as described in the [experiments](../../research/experiments.md)
- Absolute value of the terminal term through an auxiliary variable and two linear inequalities
- New solution with new measurements after each step, 96 steps of 15 minutes in the pilot study

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] The controller sees the released forecast only
- [ ] Simultaneous charging and discharging is impossible under negative prices
- [ ] The peak term is active only when the tariff scenario contains a peak charge
- [ ] A charge per billing period bills only the increase above the previous peak

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `no_simultaneous_modes`
- `forecast_scope`
- `only_first_action_executed`
- `peak_increase_only`

## Expected artifacts

- `src/digitaltwinrl/adapters/highs/`

## Depends on

- [DT-02-01](DT-02-01-idle-and-rule.md) D0 and D1: idle battery and price rule
- [DT-02-02](DT-02-02-terminal-energy.md) Equal terminal energy for all strategies
- [DT-02-05](DT-02-05-forecast-vintages.md) Forecast port with vintages

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide. Section 2 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
- 2026-12-31: Compared with the detailed guide. Scope, acceptance and tests extended, planned paths changed as proposed in [ADR-004](../../adr/ADR-004-layout-and-protocol-name.md) and dependency on DT-02-05 added.
