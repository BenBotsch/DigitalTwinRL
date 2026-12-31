# Data contracts

The shared objects such as `RunSpec`, `Score` and `Artifact`, the entity diagram, the states of a run, the API and the SQL core are defined in the [data contracts of ResearchKit](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/architecture/data-contracts.md). This file describes the records that belong to DigitalTwinRL. `ForecastVintage`, `ConstraintEvent`, `StepRecord` and `EpisodeSummary` are implemented so far.

## Records

| Object | Fields | Invariant |
|---|---|---|
| ForecastVintage | issued_at, available_at, targets, horizon, units, model_hash | The available time is not later than the decision time |
| StepRecord | episode, tick, observation, request, executed, reward, energy_before, energy_after, scenario digest, step length, grid power, cost, event | Exactly one execution per tick |
| ConstraintEvent | tick, bound, requested, projected, cause, conflict, violation, infeasible | An intervention and a physical violation are different quantities |
| EpisodeSummary | terminal_kwh, cost_eur, energy_cost_eur, peak_cost_eur, imports_kwh, max_kw, throughput_kwh, load_factor, ramp_kw, interventions, violations, failure, worst_week, steps, step length, episode, scenario digest | Can be rebuilt completely from the single rows |
| TwinCalibration | plant_rev, identification_window, parameter_bounds, residuals | Identification uses the training period only |

`ConstraintEvent` belongs to `src/digitaltwinrl/domain/constraints/`. An intervention is the difference between the projected and the requested power of a solvable step. A violation is the power that is missing to meet a grid limit, and it exists only for an unsolvable step. `conflict` names the limit of the battery that contradicts the cause.

Timestamps are in UTC and follow RFC 3339. Every physical value has a unit. Money is stored in minor units or as decimal, and a rounded display value is never an input. During the simulation a cost is an unrounded number in EUR.

`TwinCalibration` is needed when the plant model is identified from data. That step is an [idea](../planning/ideas.md) and has no feature.

## Forecast vintage

`ForecastVintage` in `src/digitaltwinrl/domain/tariff/` is one release of a forecast. `targets` contains one series for each measured value with its name, its unit and its values. The horizon is the number of these values, and `step_hours` is their distance. The first value belongs to the step that starts at `issued_at`. `None` marks a value that does not exist.

A price may be negative. A predicted power is a positive amount like the measured one. `model_hash` is a SHA-256 digest of the model with all of its settings.

## Step record

`StepRecord` in `src/digitaltwinrl/domain/episode/` belongs to one decision. `JsonlEpisodeLog` in `src/digitaltwinrl/adapters/jsonl/` stores one record per line, and one file can contain several episodes. The log rejects a tick that is missing or repeated. It is made for one writer at a time. The schema is `step-record@3`. The observation contains the forecast and the peak of the billing period, which are `null` if there is none. The cost contains the peak charge of the step.

Amounts of money are decimal strings, and all other values are JSON numbers. An unsolvable step has a record without executed power, grid power, energy after the step and cost. [episodes.jsonl](../../data/fixtures/doubled-hour/episodes.jsonl) is an example.

## Episode summary

`summarise` in `src/digitaltwinrl/domain/episode/` calculates an `EpisodeSummary` from the records of one episode and from nothing else. `EpisodeSummary.metrics` returns the values under the names in [metrics.yaml](../../protocols/twin.battery/v1/metrics.yaml). Each entry of this file has the fields of the `MetricSpec` of ResearchKit.

`EpisodeSummary.metrics` rejects an episode with a peak charge, because `twin.battery@1` has no metric that contains it ([ADR-013](../adr/ADR-013-peak-charge-and-mpc.md)).

A value that does not exist is `None` and never zero. This applies to the load factor without import, to the worst week of a short episode and to the totals of a failed one. The rules are defined in [ADR-009](../adr/ADR-009-summary-of-an-episode.md).

## Scenario

[scenario.json](../../examples/scenario.json) is the example of the guide. It shows one step with battery, observation, action and separate seeds for scenario and policy. The format `scenario@1` extends it to several steps, and [this file](../../data/fixtures/doubled-hour/scenario.json) is an example. `load_scenario` in `src/digitaltwinrl/bootstrap/` reads it. The rules are defined in [ADR-008](../adr/ADR-008-scenario-format-and-replay.md).

| Field | Content |
|---|---|
| `schema_rev` | `scenario@1`, or `scenario@2` for a tariff with a peak charge |
| `scenario_id` | Lower-case name |
| `clock_utc` | Start of the first step in UTC |
| `step_hours` | Length of every step, at most 24 hours |
| `battery` | Limits and efficiencies of the battery and `initial_kwh` |
| `limits` | `max_import_kw`, `max_export_kw` and `max_ramp_kw_per_h`, which is `null` without a ramp limit |
| `costs` | `wear_eur_kwh`, `intervention_eur_kwh` and `failure_eur`. In `scenario@2` also `peak_charge` with `eur_kw` and `previous_kw` |
| `ticks` | One entry per step with `time`, `load_kw`, `pv_kw`, `buy_eur_kwh` and `sell_eur_kwh` |
| `following` | Entry after the last step if the episode is only cut off, or `null` if the horizon is truly finite |
| `scenario_seed`, `policy_seed` | Whole numbers that are not negative |

`time` is a time stamp with an offset from UTC as in RFC 3339. A step can also contain `battery_available`, `grid_available` and `missing`, a list of the values that the strategy does not receive.

## Scenario index and split

[cases.json](../../data/fixtures/synthetic-weeks/cases.json) has the schema `scenario-index@1`. Each case has the fields `id`, `block`, `building`, `weather`, `start_utc`, `end_utc` and `sha256`. The digest belongs to the scenario file that `synthetic_weeks` in `src/digitaltwinrl/adapters/synthetic/` returns.

[splits.json](../../protocols/twin.battery/v1/splits.json) contains a `SplitManifest` of ResearchKit under `split`. Its groups are the blocks, and its `dataset_digest` is the digest of the index. `largest_window_hours` and `pilot_seeds` are values of this repository. `uv run python scripts/training_protocol.py` writes both files again. The rules are defined in [ADR-015](../adr/ADR-015-training-protocol.md).

## Study plan

[study-plan.json](../../examples/study-plan.json) follows the `StudyPlan` of ResearchKit. The template in the detailed guide does not fit this contract, so four points were changed.

| Guide | Study plan | Reason |
|---|---|---|
| `"group_key": "scenario_block"` | `"resampling_unit": "scenario_block"` | Name of the field in the contract |
| `"revision": "1"` per variant | `"controller": "mpc@1"` and `"controller": "sac@1"` | A variant refers to its component by role |
| `"direction": "min"` | omitted | The direction belongs to the metric in the protocol |
| no rule for failures | `"failure_policy": "keep_in_denominator"` | Required field, and the guide keeps planned cases in the denominator |

The role name `controller` was chosen here. The guide does not name it.
