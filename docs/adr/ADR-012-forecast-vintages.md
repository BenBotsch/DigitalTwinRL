# ADR-012 Forecast vintages and the simulated error

Status: accepted

Date: 2026-12-31

## Context

[ADR-001](ADR-001-same-information.md) demands the same forecast for MPC and learned strategies. The guide names the fields of a `ForecastVintage` and the rule that it is available not later than the decision. It does not say how a forecast reaches a strategy, how a missing one looks or how the adjustable error is made.

## Decision

- The forecast is part of the `Observation`. A strategy has no access to the port, so it cannot ask for another vintage.
- `with_forecasts` asks the port once per decision before the first run and stores the vintages in the scenario. All strategies and the Gymnasium environment read them from there.
- A vintage that is available after its decision stops the preparation with an error. It is not replaced by an older one, because the port has to answer with what was available.
- A vintage has one series for each of the four measured values, with its unit. The first value belongs to the step that starts at the issue time. The horizon is the number of values.
- `None` marks a decision without a vintage and a step without a value. Nothing is filled in. In the arrays for Gymnasium a mask is 0 at these places.
- An older vintage may be used. `window` moves it to the time of the decision, and the steps after its end are `None`.
- All vintages of an episode have the same horizon, step length and model hash. The name of an episode contains the start of the hash, and `compare_costs` rejects two strategies with different forecasts.
- Prices may be negative and are never clipped. A predicted power must not be negative.
- `SyntheticForecast` adds an error to the true values. The error is the sum of one random change per step, so it grows with the root of the lead time and the next vintage corrects a part of it. One number sets its standard deviation after 24 hours. For a power it is relative to the true value, and for a price it is relative to the standard deviation of the price in the episode.
- Both prices share their random changes. The seed of the scenario determines them, and the seed of the strategy has no influence.

## Alternatives

`Controller.act` could receive the forecast as a separate argument. The step record would then not show what the strategy knew, and the strategies D0 and D1 would need a changed interface.

The strategy could ask the port. A test would then have to prove for each strategy that it asked at the right time only.

An independent error for each step would be simpler. Its errors would cancel out over several hours, and a planner would hardly suffer from them. Two consecutive vintages would also contradict each other without a reason.

The record could contain only a digest of the vintage. The log would be smaller, but the forecast could not be shown or checked without the program that made it.

## Consequences

The simulated forecast is made from the future. With an error of zero it is perfect foresight within its horizon, and a strategy that uses it has to be reported like an oracle.

The error is invented and has not been compared with real forecasts. Results over the forecast error describe this error model only. A clipped power raises the mean of the forecast if the error is large. Night hours without photovoltaic power and constant prices are always predicted exactly.

Steps after the end of the data have no forecast. In an episode that is only cut off, a strategy can recognise the coming end by these gaps, although the observation hides the remaining time. Training on such episodes needs data that is longer than the episode or a report of this effect.

The schema of the step record changes to `step-record@2`, because each observation contains the forecast or `null`. Records in the old schema are rejected. A record grows considerably with a long horizon.

A strategy that needs a forecast has to define what it does without one.

## Origin

The decision is an assumption that was made for DT-02-05. The maintainer accepted it on 2026-12-31.
