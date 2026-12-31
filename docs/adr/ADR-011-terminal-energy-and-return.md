# ADR-011 Terminal energy and return to the target

Status: accepted

Date: 2026-12-31

## Context

[ADR-002](ADR-002-equal-terminal-energy.md) demands the same stored energy at the end or a residual value that is defined in advance. The guide names 5 kWh at the start and at the end of the pilot study. It does not say which accuracy counts as equal, how a strategy without a plan reaches the target or what happens to the comparison if one episode misses it.

## Decision

- `twin.battery@1` uses a fixed energy. An episode starts and ends with 5 kWh. The accepted distance is $10^{-6}$ kWh, which covers rounding only. The values are part of [protocol.yaml](../../protocols/twin.battery/v1/protocol.yaml).
- `compare_costs` checks the stored energy in the step records. The target of a planner, a soft term in its objective and the name of a strategy have no influence on the check.
- One rule holds for both sides. Two strategies that end with the same energy but miss the target are rejected as well.
- One invalid episode blocks the whole comparison. It is never left out, because that would favour the strategy that caused it. An episode is also invalid if it failed or has no finite horizon.
- `ReturnController` is a shell around any strategy. A request stays unchanged as long as the target can still be reached afterwards. Otherwise it is moved to the closest power that keeps the target within reach. The shell uses only the setting and the observation, and it has no memory.
- The shell changes the request before the projection. The limits of the episode stay the same and have priority over the target.
- The ID of the strategy gets the version of the shell and the target, such as `idle@1_return@1_5.0`.

## Alternatives

A residual value would permit any energy at the end. It needs a price for the stored energy, and this price decides which strategy wins. It would need a new version of the protocol.

The target could be a limit of the episode, like the ramp limit. Every return would then count as an intervention and cost money, the format of the scenarios would change, and a missed target would have to be solved against the grid limits.

Each strategy could return on its own. The comparison would then also measure how well each return is written.

## Consequences

The shell returns as late as possible and does not look at prices. A strategy that plans its return can therefore be cheaper, and this advantage is a real one. The difference between D1 and a planner contains it.

The shell does not know future outages or grid limits. If they prevent the return, the episode misses the target and the comparison is blocked. The study therefore has to check before its first result that the target can be reached in each scenario. A changed scenario set after a look at the results is not permitted.

A return that contradicts a grid limit at the current step is limited by the projection and costs an intervention.

The number that stands for the total cost of a failed episode is still open. Until [DT-03-06](../planning/features/DT-03-06-pilot-study.md) fixes it, a failed episode blocks the comparison.

A learned strategy that is trained without the shell does not know its effect. The features that train a strategy have to use it in training as well or report the difference.

## Origin

The decision is an assumption that was made for DT-02-02. The maintainer accepted it on 2026-12-31.
