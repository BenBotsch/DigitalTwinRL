---
id: DT-04-04
title: "Forecast models and their economic effect"
epic: DT-04
status: planned
priority: p2
owner: unassigned
depends_on: [DT-04-01]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-04-04 Forecast models and their economic effect

Epic [DT-04](../epics/DT-04-external-scenarios.md) External scenario adapter

## Goal

Find out whether better forecasts reduce cost.

## Scope

- Seasonal naive forecast, ARIMA, XGBoost, TFT, PatchTST and Chronos-2
- MAE, pinball loss, interval coverage and economic effect

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] Forecast error and cost effect are reported separately

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `walk_forward_split`

## Expected artifacts

- `reports/forecasts.md`

## Depends on

- [DT-04-01](DT-04-01-market-and-weather-import.md) Import of SMARD and DWD data

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide.

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
