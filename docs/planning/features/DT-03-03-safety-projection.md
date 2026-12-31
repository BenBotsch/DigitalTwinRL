---
id: DT-03-03
title: "Projection and intervention log"
epic: DT-03
status: planned
priority: p1
owner: unassigned
depends_on: [DT-03-02]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-03-03 Projection and intervention log

Epic [DT-03](../epics/DT-03-learned-control.md) SAC, PPO and projection

## Goal

Enforce hard limits independently of the reward.

## Scope

- Same projection for all strategies
- Requested action, executed action and reason per step

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] No strategy can disable the projection
- [ ] The intervention rate is part of each report

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `projection_always_active`
- `both_actions_logged`

## Expected artifacts

- `episodes.jsonl`

## Depends on

- [DT-03-02](DT-03-02-sac-and-ppo.md) D3: SAC and PPO

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide.

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
