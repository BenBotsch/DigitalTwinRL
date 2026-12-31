---
id: DT-01-04
title: "Scenario format, deterministic reset and replay"
epic: DT-01
status: done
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

- [x] The same seeds yield the same trajectory
- [x] A restart in the middle of an episode continues correctly
- [x] Each tick has exactly one execution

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
- 2026-12-31: `load_scenario`, `StepRecord`, `JsonlEpisodeLog`, `run_case` and `replay` were added. The tests were written first and failed because the modules were missing. In a fresh environment with the built package, `python -m unittest discover -s tests` then passed on Windows 11 with Python 3.12.7. It ran 147 tests, and 13 of them were skipped because ResearchKit is not installed. ruff and `mypy --strict` reported no findings.
- 2026-12-31: `deterministic_reset` compares two runs byte by byte. `restart` interrupts the episode before each of its 8 ticks and gets the same file as without an interruption. `one_execution_per_tick` counts the decisions of the policy, and the log rejects a missing or repeated tick. `dst_import` covers the German days of the clock changes in 2026 with 92 and 100 quarter hours.
- 2026-12-31: `data/fixtures/doubled-hour/` contains a constructed scenario and its recorded episode. `uv run python examples/replay_demo.py` creates the episode again and compares it byte by byte. This command was added to the CI.
- 2026-12-31: The Gymnasium environment gives the same reward, power and energy as the records of the use case.
- 2026-12-31: Negative finding. A trial with 29 deliberate faults in a copy of the code showed that the first tests did not notice three of them, which were the rest of a longer incomplete line, a lost ramp limit and NaN in the parser. Tests were added, and all 29 faults are now noticed.
- 2026-12-31: Negative finding. A very large number in a scenario first ended in an `OverflowError` instead of a `ValueError`. It is now rejected, and a step may have at most 24 hours.
- 2026-12-31: The guide leaves the format of several steps, the meaning of the seeds, the restart and the record of an unsolvable step open. The assumptions are written down in [ADR-008](../../adr/ADR-008-scenario-format-and-replay.md) with the status `proposed`.
- 2026-12-31: Known limits. The scenario seed is recorded and changes no result, because disturbances are the scope of [DT-04-02](DT-04-02-disturbance-suite.md). A strategy with a memory between the ticks cannot continue after a restart. The log is made for one writer at a time. The import of real series is the scope of [DT-04-01](DT-04-01-market-and-weather-import.md), and local times without an offset are rejected. No strategy was evaluated. There is no effect on ResearchKit.
- 2026-12-31: The points of the definition of done about baselines, results, model terms and model card do not apply, because nothing is trained or measured. There is no older format, so no migration is needed. The CI has not run yet, so the status is `review`.
- 2026-12-31: Negative finding. The first form of the record did not contain the length of the step, so the energy of an episode with one step could not be calculated from its row. `step_hours` was added before the format was published, and the stored episode was created again. No other value changed.
- 2026-12-31: The maintainer accepted [ADR-008](../../adr/ADR-008-scenario-format-and-replay.md). The rule for strategies with a memory stays open for [DT-02-01](DT-02-01-idle-and-rule.md).
- 2026-12-31: [CI run 53043552108](https://github.com/BenBotsch/DigitalTwinRL/actions/runs/53043552108) passed on Ubuntu 24.04 and Windows Server 2025. It ran 148 tests on each system, and 13 of them were skipped because ResearchKit is not installed. The status is `done`.
