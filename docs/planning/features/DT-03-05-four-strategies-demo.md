---
id: DT-03-05
title: "Demo with four strategies in the same week"
epic: DT-03
status: planned
priority: p1
owner: unassigned
depends_on: [DT-03-03]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-03-05 Demo with four strategies in the same week

Epic [DT-03](../epics/DT-03-learned-control.md) SAC, PPO and projection

## Goal

Let visitors change the forecast error and compare the strategies.

## Scope

- Synchronised time series of stored energy, grid power, price, interventions and total cost
- Slider for the forecast error
- Selection of one time step in all strategies
- Shared cursor for stored energy, grid power, forecast and actual prices
- Requested and executed action as separate lines

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] The demo replays stored episodes on a CPU
- [ ] Energy cost and total cost are shown separately
- [ ] The demo calls itself a simulation model

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `demo_smoke`
- `synchronised_selection`
- `requested_and_executed_visible`

## Expected artifacts

- `apps/web/`
- `README.md`

## Depends on

- [DT-03-03](DT-03-03-safety-projection.md) Projection and intervention log

## Source

[Chapter 7](../../source/07-digitaltwinrl.md), [chapter 11](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/source/11-operations.md) of the guide. Sections 1 and 3 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
- 2026-12-31: Compared with the detailed guide. Scope, acceptance and tests extended.
