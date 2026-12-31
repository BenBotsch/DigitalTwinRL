---
id: DT-02-05
title: "Forecast port with vintages"
epic: DT-02
status: in_progress
priority: p1
owner: unassigned
depends_on: [DT-01-04]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-02-05 Forecast port with vintages

Epic [DT-02](../epics/DT-02-reference-controllers.md) Price rule, MPC and oracle

## Goal

Give each strategy only the forecast that was available at the time of the decision.

## Scope

- `ForecastPort.predict` and the record `ForecastVintage` with issue time, available time, horizon, units and model hash
- Simple forecast for load, photovoltaics and prices with an adjustable error
- The same vintage for MPC and learned strategies

## Not in scope

Comparison of forecast models, which is part of [DT-04-04](DT-04-04-forecast-comparison.md). The limits of the epic apply as well.

## Acceptance

- [ ] A vintage with an available time after the decision time is rejected
- [ ] Negative prices are not clipped
- [ ] A missing forecast is marked and never filled silently

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `future_vintage_rejected`
- `negative_price_not_clipped`
- `missing_forecast_marked`

## Expected artifacts

- `src/digitaltwinrl/domain/tariff/`
- `src/digitaltwinrl/ports/`

## Depends on

- [DT-01-04](DT-01-04-replay-and-scenarios.md) Scenario format, deterministic reset and replay

## Source

Sections 2 and 3 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the detailed guide. No implementation and no measurement yet.
