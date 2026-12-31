# Data contracts

The shared objects such as `RunSpec`, `Score` and `Artifact`, the entity diagram, the states of a run, the API and the SQL core are defined in the [data contracts of ResearchKit](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/architecture/data-contracts.md). This file describes the records that belong to DigitalTwinRL. Only `ConstraintEvent` is implemented so far. `Transition` in `src/digitaltwinrl/domain/episode/` already contains the values of one executed step, but there is no stored `StepRecord` yet.

## Records

| Object | Fields | Invariant |
|---|---|---|
| ForecastVintage | issued_at, available_at, targets, horizon, units, model_hash | The available time is not later than the decision time |
| StepRecord | episode, tick, observation, request, executed, reward, energy_before, energy_after | Exactly one execution per tick |
| ConstraintEvent | tick, bound, requested, projected, cause, conflict, violation, infeasible | An intervention and a physical violation are different quantities |
| EpisodeSummary | terminal_kwh, cost_eur, imports_kwh, max_kw, interventions, violations | Can be rebuilt completely from the single rows |
| TwinCalibration | plant_rev, identification_window, parameter_bounds, residuals | Identification uses the training period only |

`ConstraintEvent` belongs to `src/digitaltwinrl/domain/constraints/`. An intervention is the difference between the projected and the requested power of a solvable step. A violation is the power that is missing to meet a grid limit, and it exists only for an unsolvable step. `conflict` names the limit of the battery that contradicts the cause.

Timestamps are in UTC and follow RFC 3339. Every physical value has a unit. Money is stored in minor units or as decimal, and a rounded display value is never an input. During the simulation a cost is an unrounded number in EUR.

`TwinCalibration` is needed when the plant model is identified from data. That step is an [idea](../planning/ideas.md) and has no feature.

## Scenario

[scenario.json](../../examples/scenario.json) shows one step with battery, observation, action and separate seeds for scenario and policy.

## Study plan

[study-plan.json](../../examples/study-plan.json) follows the `StudyPlan` of ResearchKit. The template in the detailed guide does not fit this contract, so four points were changed.

| Guide | Study plan | Reason |
|---|---|---|
| `"group_key": "scenario_block"` | `"resampling_unit": "scenario_block"` | Name of the field in the contract |
| `"revision": "1"` per variant | `"controller": "mpc@1"` and `"controller": "sac@1"` | A variant refers to its component by role |
| `"direction": "min"` | omitted | The direction belongs to the metric in the protocol |
| no rule for failures | `"failure_policy": "keep_in_denominator"` | Required field, and the guide keeps planned cases in the denominator |

The role name `controller` was chosen here. The guide does not name it.
