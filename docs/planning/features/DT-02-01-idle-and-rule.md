---
id: DT-02-01
title: "D0 and D1: idle battery and price rule"
epic: DT-02
status: done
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

- [x] The rule uses no test prices
- [x] Both strategies pass the same contract test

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
- 2026-12-31: `Controller`, `Setting`, `IdleController`, `PriceRule` and `fit_thresholds` were added in `src/digitaltwinrl/domain/controller/`, and `load_controllers` in `src/digitaltwinrl/bootstrap/`. The tests were written first and failed because the module was missing. In a fresh environment with the built package, `python -m unittest discover -s tests` then passed on Windows 11 with Python 3.12.7. It ran 190 tests, and 13 of them were skipped because ResearchKit is not installed. ruff and `mypy --strict` reported no findings.
- 2026-12-31: `thresholds_from_train_only` changes every price of the test day and shows that the price limits stay the same. The rule also refuses to decide for a step in the training period. `controller_contract` runs both strategies through the same checks. The answers must be finite, must not depend on earlier questions or later values and must leave the observation unchanged. Deliberately broken strategies show that each check works.
- 2026-12-31: `run_case` now takes the strategy itself and uses its ID as the name of the episode. The function type `Policy` was removed. The stored episode of the doubled hour is still reproduced byte by byte.
- 2026-12-31: `uv run python examples/reference_demo.py` runs both strategies on two constructed days and prints their costs. The values are invented, and the strategies end with different stored energy. The goal of measuring the cost therefore needs the equal terminal energy of [DT-02-02](DT-02-02-terminal-energy.md) and real data. Nothing has been measured yet.
- 2026-12-31: Negative finding. With the ID `rule@1` alone, two rules with different price limits would share one episode in the log, and the second one would get the results of the first. The ID of the episode now contains both limits.
- 2026-12-31: Negative finding. The first contract test copied the observations too late and did not notice a strategy that changes them. A trial with 44 deliberate faults in a copy of the code then showed three that no test noticed. They concerned the ramp limit and the step length. Tests were added, and these three are now noticed as well.
- 2026-12-31: The guide leaves the memory of a strategy, the shares for the price limits and the order of the rules open. The assumptions are written down in [ADR-010](../../adr/ADR-010-controller-interface-and-price-rule.md) with the status `proposed`.
- 2026-12-31: `load_strategies` of the local ResearchKit accepted and loaded both entry points in a single trial. This check is not part of the tests. ResearchKit needs no change, but its `ComponentSpec` stores the version as a number and the price limits have to be passed as `params`.
- 2026-12-31: Known limits. The shares for the price limits are not fixed. The gap between training and test is not checked. A constant tariff has no price limits. The contract test shows a dependence on later values only for its two scenarios.
- 2026-12-31: The points of the definition of done about results, model terms and model card do not apply, because nothing is trained or measured. The CI has not run yet, so the status is `review`.
- 2026-12-31: The maintainer accepted [ADR-010](../../adr/ADR-010-controller-interface-and-price-rule.md). The two shares for the price limits stay open and have to be fixed before the first test run.
- 2026-12-31: [CI run 53046153024](https://github.com/BenBotsch/DigitalTwinRL/actions/runs/53046153024) passed on Ubuntu 24.04 and Windows Server 2025. It ran 190 tests on each system, and 13 of them were skipped because ResearchKit is not installed. The status is `done`.
