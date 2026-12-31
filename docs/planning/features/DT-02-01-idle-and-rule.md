---
id: DT-02-01
title: "D0 and D1: idle battery and price rule"
epic: DT-02
status: planned
priority: p1
owner: unassigned
depends_on: [DT-01-04]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-02-01 D0 and D1: idle battery and price rule

Epic [DT-02](../epics/DT-02-reference-controllers.md) Price rule, MPC and oracle

## Goal

Measure the cost without control and with a simple rule.

## Scope

- Price limits determined on training data
- Rule for photovoltaic surplus

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] The rule uses no test prices

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `thresholds_from_train_only`

## Expected artifacts

- `plugins/baseline/`

## Depends on

- [DT-01-04](DT-01-04-replay-and-scenarios.md) Scenario format, deterministic reset and replay

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide.

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
