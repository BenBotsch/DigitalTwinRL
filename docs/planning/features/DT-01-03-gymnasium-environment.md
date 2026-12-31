---
id: DT-01-03
title: "Gymnasium environment with cost balance"
epic: DT-01
status: done
priority: p0
owner: unassigned
depends_on: [DT-01-02, DT-01-05]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-01-03 Gymnasium environment with cost balance

Epic [DT-01](../epics/DT-01-battery-environment.md) Battery environment and replay

## Goal

Offer the simulator through a standard interface.

## Scope

- Observation, action, reward and costs in fixed units
- Termination distinguished from an external time limit
- Reward from operating cost, wear and intervention cost fixed in advance
- Normalised action in [-1, 1] that is mapped to kW and then projected
- Observation with state of charge, last permitted measurement, time as sine and cosine and a mask for missing values
- Previous power and availability of battery and grid in the observation ([ADR-007](../../adr/ADR-007-observation-reward-and-end-of-an-episode.md))
- Remaining time in the observation when the horizon is truly finite

## Not in scope

The limits of the epic apply.

## Acceptance

- [x] Costs are calculated from the executed action
- [x] The bootstrap target treats a time limit differently from a real end of the episode
- [x] Each episode reproduces its energy and cost balance
- [x] A missing measurement is visible in the mask and never replaced silently
- [x] An unsolvable step ends the episode, which counts as failed with its time and cause ([ADR-005](../../adr/ADR-005-infeasible-step-fails-the-episode.md))

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `cost_uses_executed_action`
- `truncation_vs_termination`
- `negative_price`
- `balance_reproduced`
- `action_scaling`
- `missing_measurement_mask`
- `infeasible_step_fails_episode`

## Expected artifacts

- `src/digitaltwinrl/adapters/gymnasium/`
- `src/digitaltwinrl/domain/episode/`
- `src/digitaltwinrl/domain/tariff/`

## Depends on

- [DT-01-02](DT-01-02-constraint-adapter.md) Grid, export, ramp and outage limits
- [DT-01-05](DT-01-05-package-scaffold.md) Package with import boundaries and CI

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide. Section 2 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
- 2026-12-31: Compared with the detailed guide. Scope, acceptance and tests extended, planned paths changed as proposed in [ADR-004](../../adr/ADR-004-layout-and-protocol-name.md) and dependency on DT-01-05 added.
- 2026-12-31: The maintainer moved the criterion about the failed episode from [DT-01-02](DT-01-02-constraint-adapter.md) to this feature.
- 2026-12-31: `BatteryEnv`, `Episode` and `step_cost` were added. The tests were written first and failed because the three modules were missing. The course of an episode and the cost belong to the domain, and the adapter only translates, so that MPC and the price rule get the same observation without Gymnasium. In a fresh environment with the built package, `python -m unittest discover -s tests` then passed on Windows 11 with Python 3.12.7. It ran 111 tests, and 13 of them were skipped because ResearchKit is not installed. ruff and `mypy --strict` reported no findings.
- 2026-12-31: `balance_reproduced` recalculates energy and cost of 50 random episodes with 96 steps each from the data and the executed power (seed 17, with a ramp limit, outages of the battery and negative prices). The results agree to 9 decimal places in kWh and EUR. `check_env` of Gymnasium 1.4.0 passes for a finite horizon and for a cut-off episode.
- 2026-12-31: Negative finding. A trial with deliberate faults in a copy of the code showed that the first tests did not notice four of them, which were wear from the requested power, a ramp measured from the requested power and ignored outages of battery and grid. Tests were added, and all 16 faults are now noticed.
- 2026-12-31: Negative finding. mypy 2.5.0 does not finish the analysis of `gymnasium.wrappers` in Gymnasium 1.4.0 and was stopped after several minutes. The modules are skipped in `pyproject.toml`. The package does not use them, and the types of `Env` and `spaces` are still checked.
- 2026-12-31: Gymnasium 1.4.0 and NumPy 2.6.0 are an optional dependency. The simulator without the adapter still runs without any library, which `wheel_install_smoke` shows.
- 2026-12-31: The guide leaves the time of a measurement, the reward of a failed episode and the bill for an intervention open. The assumptions are written down in [ADR-007](../../adr/ADR-007-observation-reward-and-end-of-an-episode.md) with the status `proposed`.
- 2026-12-31: Known limits. The observation contains neither the previous power nor the outages and has no forecast yet, which is the scope of [DT-02-05](DT-02-05-forecast-vintages.md). One environment repeats one episode, and the seed changes nothing. Scenarios, the stored `StepRecord` and a factory in `bootstrap/` belong to [DT-01-04](DT-01-04-replay-and-scenarios.md). No strategy was trained. There is no effect on ResearchKit.
- 2026-12-31: The points of the definition of done about baselines, results, model terms, model card and migration do not apply, because nothing is trained, measured or released. The CI has not run yet, so the status is `review`.
- 2026-12-31: The maintainer accepted [ADR-007](../../adr/ADR-007-observation-reward-and-end-of-an-episode.md) with one addition. The observation now contains the previous power and the availability of battery and grid, which replaces the limit named above. The new tests failed first because `previous_kw` was missing.
- 2026-12-31: The [CI run for commit 66ffc0d](https://github.com/BenBotsch/DigitalTwinRL/actions/runs/53042085861) passed on Ubuntu 24.04 and Windows Server 2025 with 111 tests each, 13 of them skipped. The addition to the observation was made after this run and has been tested on Windows 11 only. All criteria are met, so the status is `done`.
