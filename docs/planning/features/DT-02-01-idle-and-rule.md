---
id: DT-02-01
title: "D0 and D1: idle battery and price rule"
epic: DT-02
status: in_progress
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
- `Controller.act` as the common interface of all strategies
- Registration as an approved entry point with an immutable ID and a version

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] The rule uses no test prices
- [ ] Both strategies pass the same contract test

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `thresholds_from_train_only`
- `controller_contract`

## Expected artifacts

- `src/digitaltwinrl/domain/controller/`

## Depends on

- [DT-01-04](DT-01-04-replay-and-scenarios.md) Scenario format, deterministic reset and replay

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide. Section 3 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
- 2026-12-31: Compared with the detailed guide. Scope, acceptance and tests extended and planned paths changed as proposed in [ADR-004](../../adr/ADR-004-layout-and-protocol-name.md).
