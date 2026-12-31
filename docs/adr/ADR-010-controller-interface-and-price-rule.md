# ADR-010 Controller interface and price rule

Status: accepted

Date: 2026-12-31

## Context

The guide names `Controller.act` and describes D0 as an inactive battery and D1 as fixed price limits from training with a rule for photovoltaic surplus. It does not say what a strategy knows before the episode, whether it may keep a memory, how the price limits follow from the training data or what the rule does when two conditions hold. [ADR-008](ADR-008-scenario-format-and-replay.md) left the question of the memory to this record.

## Decision

- A strategy gets a `Setting` before the episode. It contains the limits, the cost parameters and the step length, and it is the same for every strategy. The data of the steps is not part of it.
- `act` gets the observation and a seed and returns the requested battery power in kW. Every run creates a new object.
- The request depends on the setting, the observation and the seed only. A memory between the steps is not permitted. A state that matters, such as the peak of the billing period, has to become a part of the observation, where every strategy sees it. A solver may keep a warm start only if it does not change the request.
- The ID consists of a name and a version, such as `idle@1`. A strategy with fitted parameters adds them after an underscore. Otherwise two price rules with different limits would share one episode in the log, and the second one would get the results of the first.
- The strategies are announced as entry points in the group of ResearchKit. The catalogue in `bootstrap/` compares package, name and target before the import. An unknown, missing or repeated entry stops the run. A changed strategy gets a new version and a new entry.
- The price limits are two quantiles of the import prices that a strategy would have received in the training period. The shares have no default. The result contains the digests of the training files and the end of the training period, and the rule refuses to decide for an earlier step.
- D1 charges with full power at the low limit and below. Otherwise it stores a photovoltaic surplus. At the high limit and above it discharges as much as the building needs. It never sells stored energy.
- D1 keeps its request within the limits that follow from the observation, so it does not press against them. The projection of the episode still applies. A missing value is replaced by the last received one. Without any value for load or photovoltaics, the rule requests zero.

## Alternatives

A strategy with a memory could store its state in the log or repeat its decisions after a restart. Both would allow a recurrent network. The first needs a format for every kind of state, and the second needs a proof that the repeated decisions are identical. The rule can be replaced by a new record if a strategy with a memory is planned.

A discharge with full power at a high price would earn the payment for the feed-in, but it would mix a trade with the supply of the building.

## Consequences

The hierarchical strategy D4 cannot hide a set point of an earlier step. It has to calculate the set point again, or the observation has to contain it.

The check of the training period compares times only. It assumes the chronological split of the [training protocol](../research/experiments.md#training-protocol) and does not check the gap between the blocks. The shares are a tuning parameter of D1. They have to be fixed before the first test run, like the tuning budget of the other strategies.

A constant tariff has no price limits, so the fit reports an error and D1 does not exist for it. The ID contains the price limits but not the digest of the training files, because equal limits give equal decisions.

## Origin

The decision is an assumption that was made for DT-02-01. The maintainer accepted it on 2026-12-31.
