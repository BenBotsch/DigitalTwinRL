---
id: DT-01-02
title: "Grid, export, ramp and outage limits"
epic: DT-01
status: done
priority: p0
owner: unassigned
depends_on: [DT-01-01]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-01-02 Grid, export, ramp and outage limits

Epic [DT-01](../epics/DT-01-battery-environment.md) Battery environment and replay

## Goal

Intersect all limits before an action is executed.

## Scope

- Device and grid limits, export rules, ramps and outages
- Explicit unsolvable state when the intersection is empty
- `ConstraintSet.project` with import and export limits in kW as positive amounts
- `ConstraintEvent` with bound, requested and projected power, cause and solvability
- Reference case from `examples/coupled_step.py`

## Not in scope

Load shedding and curtailment of photovoltaics. The limits of the epic apply as well.

## Acceptance

- [x] Prohibited export limits the discharge in the worked step to 3.2 kW
- [x] An empty intersection raises a defined simulation error
- [x] An unsolvable step books no power balance, and the error names its tick and cause
- [x] Interventions and physical violations are recorded as different quantities

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `no_export_limits_discharge`
- `empty_intersection`
- `infeasible_grid`

## Expected artifacts

- `src/digitaltwinrl/domain/constraints/`

## Depends on

- [DT-01-01](DT-01-01-battery-step.md) Battery step with physical limits

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide. Sections 2, 3 and 7 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
- 2026-12-31: Compared with the detailed guide. Scope, acceptance and tests extended and planned paths changed as proposed in [ADR-004](../../adr/ADR-004-layout-and-protocol-name.md).
- 2026-12-31: [ADR-001](../../adr/ADR-001-same-information.md) was accepted before the start. `ConstraintSet`, `ConstraintSpec`, `Conditions`, `ConstraintEvent` and `InfeasibleStepError` were added. The tests were written first and failed because the module was missing. `uv run python -m unittest discover -s tests` then passed on Windows 11 with Python 3.12.7. It ran 81 tests, and 13 of them were skipped because ResearchKit is not installed. ruff and `mypy --strict` reported no findings.
- 2026-12-31: The projection agrees with `examples/coupled_step.py` in 125 combinations of energy, request and net load. Of 5000 random steps with the seed 17, the plant executed the projected power of every solvable step unchanged, and the grid power stayed within its limits up to 1e-9 kW.
- 2026-12-31: Negative finding. Without a tolerance, rounding makes a solvable step unsolvable. A full battery with 0.3 kW load, photovoltaic power of 0.1 kW and 0.2 kW and prohibited export would fail, because the computed surplus is about 6e-17 kW. A contradiction of up to 1e-9 kW therefore counts as rounding, and the battery limit is the one that is kept.
- 2026-12-31: The guide does not define ramps and outages. The assumptions are written down in [ADR-006](../../adr/ADR-006-ramp-and-outage-limits.md) with the status `proposed`.
- 2026-12-31: The criterion about the failed episode is met in part. The error contains the tick and the cause, and a test shows that nothing is booked after the last solvable step. An episode that counts as failed exists only with the environment in [DT-01-03](DT-01-03-gymnasium-environment.md).
- 2026-12-31: Known limits. The adapter uses the true state of the simulated system and no measurement. An outage lasts for whole steps. The values are not yet read from a scenario, which is the scope of [DT-01-04](DT-01-04-replay-and-scenarios.md). There is no effect on ResearchKit.
- 2026-12-31: The points of the definition of done about baselines, results, model terms, model card and migration do not apply, because nothing is trained, measured or released. The CI has not run yet, so the status is `review`.
- 2026-12-31: The maintainer accepted [ADR-006](../../adr/ADR-006-ramp-and-outage-limits.md) and moved the part of the criterion about the failed episode to [DT-01-03](DT-01-03-gymnasium-environment.md), because an episode exists only there.
- 2026-12-31: The CI succeeded on Ubuntu and Windows for commit `332fb20` in [run 53039705251](https://github.com/BenBotsch/DigitalTwinRL/actions/runs/53039705251). Both systems ran 81 tests with the built package, and 13 of them were skipped because ResearchKit is not installed. The feature is done.
