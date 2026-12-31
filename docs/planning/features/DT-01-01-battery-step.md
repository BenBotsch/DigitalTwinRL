---
id: DT-01-01
title: "Battery step with physical limits"
epic: DT-01
status: done
priority: p0
owner: unassigned
depends_on: [RK-01-06]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-01-01 Battery step with physical limits

Epic [DT-01](../epics/DT-01-battery-environment.md) Battery environment and replay

## Goal

Move the reference function into a tested domain module.

## Scope

- Function from `examples/battery_step.py`
- Positive power means charging at the AC connection
- Limits applied before the step
- Validated `BatterySpec` as the only source of the battery limits
- `Plant.step` as the interface of the module

## Not in scope

The limits of the epic apply.

## Acceptance

- [x] The worked step ends at about 3.94737 kWh and feeds 0.8 kW into the grid
- [x] NaN and an invalid efficiency are rejected
- [x] Energy is never corrected silently at the end
- [x] The energy stays constant without an action

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `full_battery`
- `empty_battery`
- `nan_rejected`
- `invalid_efficiency`
- `worked_step`
- `idle_keeps_energy`
- `rounding_at_the_limit_keeps_the_next_step_valid`

## Expected artifacts

- `src/digitaltwinrl/domain/plant/`
- `tests/unit/test_plant.py`
- `data/manifests/worked-step.json`
- Test report and known limits in the history

## Depends on

- [RK-01-06](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/planning/features/RK-01-06-schema-export-and-compatibility.md) Schema export with valid, invalid and older examples

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide. Sections 3 and 7 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
- 2026-12-31: Compared with the detailed guide. Scope, acceptance and tests extended and planned paths changed as proposed in [ADR-004](../../adr/ADR-004-layout-and-protocol-name.md).
- 2026-12-31: Set to ready, because RK-01-06 is done in ResearchKit.
- 2026-12-31: `BatterySpec`, `Plant` and `PlantStep` were added. The tests were written first and failed because the module was missing. `python -m unittest discover -s tests` then passed with 27 tests on Windows 11 with Python 3.12.7. ruff and `mypy --strict` reported no findings for `src/`. Both tools are not part of the CI before DT-01-05.
- 2026-12-31: Negative finding. The reference function in `examples/battery_step.py` accepts a rounding error in its result but not in its input. A battery that holds 2.9 kWh and is discharged with 4 kW for half an hour ends at 0.9999999999999998 kWh, and the next step is rejected as an invalid state. The module accepts a relative error of 1e-10 at both limits, sets the permitted power in that direction to zero and leaves the energy unchanged. The reference function stays as the guide wrote it and serves as an independent comparison in the tests.
- 2026-12-31: `Plant` is a concrete class and not a protocol, because there is only one implementation. `Plant.power_bounds` is public, so that DT-01-02 can intersect the battery limits with the grid limits.
- 2026-12-31: Known limits. The step reports the grid power but checks no grid limit, which is the scope of DT-01-02. Self-discharge, ageing and efficiency that depends on power are not modelled. The package cannot be installed before DT-01-05, so the tests read the source folder.
- 2026-12-31: The points of the definition of done about baselines, results, model terms and the model card do not apply, because nothing is trained or measured. Migration and rollback do not apply before the first release. The check of the built package on Windows and Linux belongs to DT-01-05.
- 2026-12-31: The feature stays in `review` until the CI has run on GitHub, because the commits have not been pushed.
- 2026-12-31: The CI succeeded on Ubuntu for commit `a859261` in [run 53037156738](https://github.com/BenBotsch/DigitalTwinRL/actions/runs/53037156738). The feature is done.
