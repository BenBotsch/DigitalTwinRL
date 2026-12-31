---
id: DT-01-03
title: "Gymnasium environment with cost balance"
epic: DT-01
status: planned
priority: p0
owner: unassigned
depends_on: [DT-01-02]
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

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] Costs are calculated from the executed action
- [ ] The bootstrap target treats a time limit differently from a real end of the episode
- [ ] Each episode reproduces its energy and cost balance

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `cost_uses_executed_action`
- `truncation_vs_termination`
- `negative_price`
- `balance_reproduced`

## Expected artifacts

- `src/digitaltwinrl/adapters/gym_env.py`

## Depends on

- [DT-01-02](DT-01-02-constraint-adapter.md) Grid, export, ramp and outage limits

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide.

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
