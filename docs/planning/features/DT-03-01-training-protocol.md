---
id: DT-03-01
title: "Training protocol with chronological blocks"
epic: DT-03
status: planned
priority: p1
owner: unassigned
depends_on: [DT-02-04]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-03-01 Training protocol with chronological blocks

Epic [DT-03](../epics/DT-03-learned-control.md) SAC, PPO and projection

## Goal

Prevent leakage between training and test periods.

## Scope

- Chronological blocks with a gap as long as the largest window
- Scaling on training data only
- Three pilot seeds and several weeks without overlap

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] Quarter hours are never treated as independent cases
- [ ] Training steps, simulation steps and offline time are reported separately

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `gap_between_blocks`
- `scaling_train_only`

## Expected artifacts

- `protocols/dispatch/v1/splits.json`

## Depends on

- [DT-02-04](DT-02-04-oracle.md) Oracle with full knowledge

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide.

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
