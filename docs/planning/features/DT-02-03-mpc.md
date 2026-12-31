---
id: DT-02-03
title: "D2: rolling MPC"
epic: DT-02
status: planned
priority: p1
owner: unassigned
depends_on: [DT-02-01, DT-02-02]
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

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] The controller sees the released forecast only
- [ ] Simultaneous charging and discharging is impossible under negative prices

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `no_simultaneous_modes`
- `forecast_scope`

## Expected artifacts

- `src/digitaltwinrl/adapters/mpc.py`

## Depends on

- [DT-02-01](DT-02-01-idle-and-rule.md) D0 and D1: idle battery and price rule
- [DT-02-02](DT-02-02-terminal-energy.md) Equal terminal energy for all strategies

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide.

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
