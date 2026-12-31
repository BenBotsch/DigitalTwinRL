---
id: DT-02-02
title: "Equal terminal energy for all strategies"
epic: DT-02
status: done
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
- Target of 5 kWh at the start and at the end in the pilot study

## Not in scope

The limits of the epic apply.

## Acceptance

- [x] A comparison with unequal terminal treatment is blocked
- [x] A soft terminal term in a planning horizon does not count as an equal terminal state

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `unequal_terminal_blocked`
- `soft_term_is_not_terminal_condition`

## Expected artifacts

- `protocols/twin.battery/v1/protocol.yaml`

## Depends on

- [DT-01-04](DT-01-04-replay-and-scenarios.md) Scenario format, deterministic reset and replay

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide. Sections 2 and 4 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
- 2026-12-31: Compared with the detailed guide. Scope, acceptance and tests extended and planned paths changed as proposed in [ADR-004](../../adr/ADR-004-layout-and-protocol-name.md).
- 2026-12-31: `TerminalRule`, `ReturnController`, `compare_costs` and `protocols/twin.battery/v1/protocol.yaml` were added. The tests were written first and failed because the names were missing. In a fresh environment with the built package, all 216 tests then passed on Windows 11 with Python 3.12.7, and 13 of them were skipped because ResearchKit is not installed. They were run in five parallel parts. ruff and `mypy --strict` reported no findings.
- 2026-12-31: `unequal_terminal_blocked` rejects a strategy that empties the battery on either side, and also two strategies that miss the target by the same amount. `soft_term_is_not_terminal_condition` runs a strategy with a soft penalty for the distance to 5 kWh. It ends below the target and is rejected. The same strategy is accepted with the return.
- 2026-12-31: The scope names the target but not how a strategy reaches it. The price rule ends with 1 kWh on the constructed day, so every comparison with it would be blocked. `ReturnController` was therefore added as a shell for all strategies. This choice and the accuracy are written down in [ADR-011](../../adr/ADR-011-terminal-energy-and-return.md) with the status `proposed`. A residual value is not implemented.
- 2026-12-31: `uv run python examples/reference_demo.py` shows the effect on the invented day. Without the return the price rule seems to save 2.2591 EUR, and the comparison is blocked. With the return it saves 1.0338 EUR. More than half of the apparent saving came from the initial energy. Both numbers describe constructed data and are no result.
- 2026-12-31: Negative finding. A trial with 52 deliberate faults in a copy of the code showed 14 that the first tests did not notice. They used hourly steps only and did not detect a return that starts too early. A comparison with the plant was added. Two faults remain unnoticed. They concern exact equality and do not change a decision by more than rounding.
- 2026-12-31: A single trial ran 5579 episodes with random batteries, ramp limits, step lengths and requests, without outages and with wide grid limits. The largest distance to the target was below 1e-13 kWh. This trial is not part of the tests.
- 2026-12-31: `Protocol` of the local ResearchKit accepted the block `protocol` together with `metrics.yaml` in a single trial, which is not part of the tests. Its format has no field for the terminal energy, so its digest covers the 5 kWh only through the text of the task. A field for such conditions would be useful in ResearchKit. Nothing was changed there.
- 2026-12-31: Known limits. The return does not know future outages and grid limits, so an episode can still miss the target and block the comparison. The check does not ask whether both strategies used the shell. A failed episode blocks the comparison until its number is fixed for [DT-03-06](DT-03-06-pilot-study.md). The function returns pairs, and the block bootstrap belongs to the study.
- 2026-12-31: The points of the definition of done about results, model terms and model card do not apply, because nothing is trained or measured. The CI has not run yet, so the status is `review`.
- 2026-12-31: The maintainer accepted [ADR-011](../../adr/ADR-011-terminal-energy-and-return.md).
- 2026-12-31: [CI run 53047959098](https://github.com/BenBotsch/DigitalTwinRL/actions/runs/53047959098) passed on Ubuntu 24.04 and Windows Server 2025. It ran 216 tests on each system, and 13 of them were skipped because ResearchKit is not installed. The status is `done`.
