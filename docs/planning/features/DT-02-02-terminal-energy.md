---
id: DT-02-02
title: "Equal terminal energy for all strategies"
epic: DT-02
status: planned
priority: p1
owner: unassigned
depends_on: [DT-01-04]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-02-02 Equal terminal energy for all strategies

Epic [DT-02](../epics/DT-02-reference-controllers.md) Price rule, MPC and oracle

## Goal

Prevent a strategy from winning by using up the initial charge.

## Scope

- Fixed terminal energy or a residual value defined in advance

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] A comparison with unequal terminal treatment is blocked

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `unequal_terminal_blocked`

## Expected artifacts

- `protocols/dispatch/v1/protocol.yaml`

## Depends on

- [DT-01-04](DT-01-04-replay-and-scenarios.md) Scenario format, deterministic reset and replay

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide.

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
