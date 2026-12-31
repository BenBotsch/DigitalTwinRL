# ADR-008 Scenario format, seeds and replay

Status: accepted

Date: 2026-12-31

## Context

The guide shows a scenario with one step and lists the fields of a `StepRecord`. It does not say how a scenario with several steps looks, what the two seeds control, how an interrupted episode continues or how an unsolvable step is recorded.

## Decision

- A scenario is one JSON file with the schema `scenario@1`. It contains the data of every step, the limits, the cost parameters and both seeds. Unknown and missing fields are rejected.
- Every step has a time stamp with an offset from UTC. It has to follow the previous one without a gap. A local time without an offset is rejected, because it is ambiguous in the doubled hour in autumn.
- The scenario seed names the draw from which the data came. The data is already part of the file, so the simulation draws nothing and the seed changes no result. The policy seed controls the random decisions of a strategy.
- A strategy gets a new seed for each tick, which follows from the policy seed and the tick. It must decide from the observation and this seed only. A restart does not ask it again about recorded ticks.
- The name of an episode consists of the scenario, the strategy with its version and both seeds. Each record also contains the digest of the scenario file.
- A restart calculates all recorded requests again and compares every value exactly. It stops if one of them differs. The first tick without a record comes next.
- A record is added in one line per tick and never changed. A line without its end counts as not written and is replaced.
- An unsolvable step is recorded with its request, its event and the penalty. Executed power, grid power, energy after the step and cost stay empty, because nothing was executed.
- The record has more fields than the guide lists, namely the digest, the length of the step, the grid power, the parts of the cost and the event. Without them, the `EpisodeSummary` could not be rebuilt from the single rows.
- Amounts of money are stored as decimal strings without rounding. Prices per kWh and physical values are JSON numbers.

## Consequences

A strategy with a memory between the ticks, such as a recurrent network or an MPC with a warm start, cannot continue after a restart under this rule. It would have to store its state or repeat its decisions. The `Controller` interface in [DT-02-01](../planning/features/DT-02-01-idle-and-rule.md) has to settle this.

The exact comparison is strict. A change of the simulation that alters the last digit makes older records invalid, which is intended.

The records do not show whether the code of a strategy changed under the same name and version. The digest of a component belongs to the `RunSpec` of ResearchKit.

## Origin

The decision is an assumption that was made for DT-01-04. The maintainer accepted it on 2026-12-31.
