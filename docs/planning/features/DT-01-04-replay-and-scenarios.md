---
id: DT-01-04
title: "Scenario format, deterministic reset and replay"
epic: DT-01
status: in_progress
priority: p0
owner: unassigned
depends_on: [DT-01-03, RK-02-06]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-01-04 Scenario format, deterministic reset and replay

Epic [DT-01](../epics/DT-01-battery-environment.md) Battery environment and replay

## Goal

Replay any episode from its record.

## Scope

- Scenario format from `examples/scenario.json`
- Separate scenario seed and policy seed
- Import tests for UTC, daylight saving time and doubled hours
- `StepRecord` with observation, requested and executed action, reward and energy before and after the step
- Use case that runs one scenario

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] The same seeds yield the same trajectory
- [ ] A restart in the middle of an episode continues correctly
- [ ] Each tick has exactly one execution

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `deterministic_reset`
- `restart`
- `dst_import`
- `one_execution_per_tick`

## Expected artifacts

- `data/fixtures/`
- `episodes.jsonl`
- `src/digitaltwinrl/application/run_case.py`

## Depends on

- [DT-01-03](DT-01-03-gymnasium-environment.md) Gymnasium environment with cost balance
- [RK-02-06](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/planning/features/RK-02-06-cli.md) Command line for validate, run and compare

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide. Sections 2 and 3 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
- 2026-12-31: Compared with the detailed guide. Scope, acceptance and tests extended and planned paths changed as proposed in [ADR-004](../../adr/ADR-004-layout-and-protocol-name.md).
