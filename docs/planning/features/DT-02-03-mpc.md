---
id: DT-02-03
title: "D2: rolling MPC"
epic: DT-02
status: done
priority: p1
owner: unassigned
depends_on: [DT-02-01, DT-02-02, DT-02-05]
created_at: 2026-12-31
updated_at: 2027-01-01
---

# DT-02-03 D2: rolling MPC

Epic [DT-02](../epics/DT-02-reference-controllers.md) Price rule, MPC and oracle

## Goal

Provide the primary reference.

## Scope

- LP or MILP with Pyomo or CVXPY and HiGHS
- Only the first action is executed
- Binary mode that prevents simultaneous charging and discharging
- Objective with step cost, optional peak charge and soft terminal term as described in the [experiments](../../research/experiments.md)
- Absolute value of the terminal term through an auxiliary variable and two linear inequalities
- New solution with new measurements after each step, 96 steps of 15 minutes in the pilot study

## Not in scope

The limits of the epic apply.

## Acceptance

- [x] The controller sees the released forecast only
- [x] Simultaneous charging and discharging is impossible under negative prices
- [x] The peak term is active only when the tariff scenario contains a peak charge
- [x] A charge per billing period bills only the increase above the previous peak

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `no_simultaneous_modes`
- `forecast_scope`
- `only_first_action_executed`
- `peak_increase_only`

## Expected artifacts

- `src/digitaltwinrl/adapters/highs/`

## Depends on

- [DT-02-01](DT-02-01-idle-and-rule.md) D0 and D1: idle battery and price rule
- [DT-02-02](DT-02-02-terminal-energy.md) Equal terminal energy for all strategies
- [DT-02-05](DT-02-05-forecast-vintages.md) Forecast port with vintages

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide. Section 2 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
- 2026-12-31: Compared with the detailed guide. Scope, acceptance and tests extended, planned paths changed as proposed in [ADR-004](../../adr/ADR-004-layout-and-protocol-name.md) and dependency on DT-02-05 added.
- 2027-01-01: `MpcController` was added in `src/digitaltwinrl/adapters/highs/` with Pyomo and HiGHS and approved as `mpc@1`. The four named tests and further ones are in `tests/integration/test_mpc.py` and `tests/unit/test_peak.py`. They were written first and failed.
- 2027-01-01: `forecast_scope` changes the true future and shows that the decisions stay the same. `no_simultaneous_modes` executes the plan with the battery model under negative prices and under a feed-in that is worth more than the import. `only_first_action_executed` compares each request with a new plan. `peak_increase_only` checks the previous peak in the plan. A further test bills the plan with the simulator and compares it with every schedule on a grid of 0.5 kW, which is never cheaper.
- 2027-01-01: The peak charge did not exist in the tariff yet. It was added to `CostSpec`, the step cost, the observation, the summary and the environment, together with the scenario format `scenario@2`. These choices and the rules of the planning problem are written down in [ADR-013](../../adr/ADR-013-peak-charge-and-mpc.md) with the status `proposed`.
- 2027-01-01: The schema of the step record changed to `step-record@3`. The stored episode was written again with `examples/replay_demo.py`. Apart from the schema and the new fields `peak_kw`, which is `null`, and `peak_eur`, which is zero, all eight records are equal to the old ones.
- 2027-01-01: `load_controllers` now takes the names of the strategies and imports only these, because `mpc@1` needs an optional package. The announcements of all strategies are still checked.
- 2027-01-01: Error found during the work. The first version could exceed the grid limit of the current step on purpose to avoid a larger predicted excess later. The projection would have cut this request. The current step may now exceed a limit only if no battery power meets it, and `test_plan_starts_with_a_permitted_step` covers the case.
- 2027-01-01: Negative finding. A decision with 96 predicted steps took between 0.12 s and 0.21 s on average and at most 0.67 s in a single trial with five invented tariffs, 96 decisions each and five processes at the same time. The trial is not part of the tests. A week of quarter hours would take about one and a half to two and a half minutes. A study with many episodes has to plan this time.
- 2027-01-01: A trial with 59 deliberate faults in copies of the code showed faults that the first tests did not notice. They concerned outages in the plan and the rounding of the stored energy. Tests for them were added. One fault is still not noticed. It removes the projection of the request, which only corrects the tolerance of the solver.
- 2027-01-01: Known limits. The plan treats the forecast as certain and expects no later outage. The weight of the terminal term has not been chosen, and it has to be fixed before the first test run. An episode with a peak charge has no metrics under `twin.battery@1`. The frozen protocol still names `step-record@1` and `scenario@1`, although the records have a newer schema. A correction needs a new version of the protocol.
- 2027-01-01: ResearchKit is not affected, and nothing was changed there. The points of the definition of done about results, model terms and model card do not apply, because no model is trained and no strategies are compared. The CI has not run yet, so the status is `review`.
- 2027-01-01: The maintainer accepted [ADR-013](../../adr/ADR-013-peak-charge-and-mpc.md).
- 2027-01-01: [CI run 53053531715](https://github.com/BenBotsch/DigitalTwinRL/actions/runs/53053531715) passed on Ubuntu 24.04 and Windows Server 2025. It ran 295 tests on each system, and 13 of them were skipped because ResearchKit is not installed. The status is `done`.
