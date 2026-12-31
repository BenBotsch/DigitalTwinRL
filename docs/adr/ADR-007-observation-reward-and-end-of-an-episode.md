# ADR-007 Observation, reward and end of an episode

Status: accepted

Date: 2026-12-31

## Context

The guide names the parts of the observation and of the reward but leaves several points open. It does not say when a value is measured, what a strategy sees instead of a missing value, how an intervention is billed and which reward an unsolvable step gets. [ADR-005](ADR-005-infeasible-step-fails-the-episode.md) defines only that such a step fails the episode.

## Decision

- Load, photovoltaic power and prices are measured at the start of a step and stay constant during the step. A strategy sees them before its decision.
- A missing value is replaced by the last received value, and the mask marks it as not current. A value that never arrived is reported as zero with the same mark. The simulation continues with the true value. The stored energy is always known.
- The observation also contains the executed power of the previous step and the availability of battery and grid, because they determine the limits of the next step. The first step is marked as a step without a previous power.
- The time is the sine and cosine of the time of day in UTC.
- Wear is billed per kWh that the battery charges or discharges at the AC connection. An intervention is billed per kWh by which the limits changed the request.
- The reward is the negative sum of energy cost, wear and intervention cost in EUR without scaling. The operating cost is reported without the intervention cost.
- An unsolvable step terminates the episode with a penalty instead of a cost. The penalty belongs to the reward and never to the cost balance. Without a penalty, a learned strategy could avoid future cost by failing.
- The cost parameters and the penalty have no default. An experiment has to fix them in advance.
- An episode with a truly finite horizon terminates and shows the remaining time. An episode that is cut off is truncated, hides the remaining time and needs the values that follow the last step, so that the last observation can be used for a bootstrap.

## Consequences

The course of an episode belongs to `domain/episode/`, which is added to the layout of [ADR-004](ADR-004-layout-and-protocol-name.md). A strategy without Gymnasium therefore gets the same observation and the same limits.

A measured mean of an interval is known only after the interval. An import of such series has to shift them, otherwise the strategy sees the future.

The previous power and the availability are not in the list of the guide. A strategy knows an outage at the start of the step and never in advance.

## Origin

The decision is an assumption that was made for DT-01-03. The maintainer accepted it on 2026-12-31 and added the previous power and the availability to the observation.
