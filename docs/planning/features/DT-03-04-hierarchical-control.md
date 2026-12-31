---
id: DT-03-04
title: "D4: MPC set point with learned corrections"
epic: DT-03
status: planned
priority: p1
owner: unassigned
depends_on: [DT-03-03]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-03-04 D4: MPC set point with learned corrections

Epic [DT-03](../epics/DT-03-learned-control.md) SAC, PPO and projection

## Goal

Measure the additional value of a hierarchy.

## Scope

- MPC set point and a learned policy for fast deviations

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] D4 is compared with D2 and D3 under equal information

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `equal_information`

## Expected artifacts

- `reports/hierarchical-control.md`

## Depends on

- [DT-03-03](DT-03-03-safety-projection.md) Projection and intervention log

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide.

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
