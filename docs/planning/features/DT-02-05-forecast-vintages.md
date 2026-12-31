---
id: DT-02-05
title: "Forecast port with vintages"
epic: DT-02
status: done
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

- [x] A vintage with an available time after the decision time is rejected
- [x] Negative prices are not clipped
- [x] A missing forecast is marked and never filled silently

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
- 2026-12-31: `ForecastVintage` was added in `src/digitaltwinrl/domain/tariff/`, `ForecastPort` in `src/digitaltwinrl/ports/`, `with_forecasts` in `src/digitaltwinrl/application/` and `SyntheticForecast` in `src/digitaltwinrl/adapters/synthetic/`. The three named tests and further ones are in `tests/unit/test_forecast.py`. They were written first and failed.
- 2026-12-31: `future_vintage_rejected` uses vintages that are one microsecond or one hour too late, at each tick. `negative_price_not_clipped` checks negative true prices and a change of the sign through the error. `missing_forecast_marked` checks the observation, the log and the arrays of Gymnasium.
- 2026-12-31: The forecast is part of the observation, so MPC and learned strategies get the same vintage. The contract of the strategies now runs with and without a forecast, and `compare_costs` rejects different forecasts. These choices and the error model are written down in [ADR-012](../../adr/ADR-012-forecast-vintages.md) with the status `proposed`.
- 2026-12-31: The schema of the step record changed to `step-record@2`. The stored episode was written again with `examples/replay_demo.py`. Apart from the schema and the new field `forecast`, which is `null`, all eight records are equal to the old ones.
- 2026-12-31: Negative finding. The log grows from about 0.8 kB to 8.2 kB per step with a horizon of 96 steps. A week of quarter hours took 5.5 MB in a single trial with random data, which is not part of the tests. A study with many episodes should use one file per episode or a shorter horizon.
- 2026-12-31: A trial with 56 deliberate faults in copies of the code showed three that the first tests did not notice. They concerned a short hash, the rounding of the time and a constant bias of the error. Tests for them were added, and all three are noticed now.
- 2026-12-31: Known limits. The error is invented and has not been compared with real forecasts. An error of zero is perfect foresight. In a cut-off episode the gaps at the end of the data show the coming end. No strategy uses the forecast yet. A late forecast can be represented, but the port for it belongs to [DT-04-02](DT-04-02-disturbance-suite.md).
- 2026-12-31: ResearchKit is not affected, and nothing was changed there. The points of the definition of done about results, model terms and model card do not apply, because nothing is trained or measured. The CI has not run yet, so the status is `review`.
- 2026-12-31: The maintainer accepted [ADR-012](../../adr/ADR-012-forecast-vintages.md).
- 2026-12-31: [CI run 53050614540](https://github.com/BenBotsch/DigitalTwinRL/actions/runs/53050614540) passed on Ubuntu 24.04 and Windows Server 2025. It ran 256 tests on each system, and 13 of them were skipped because ResearchKit is not installed. The status is `done`.
