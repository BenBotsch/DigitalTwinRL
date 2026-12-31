# ADR-006 Meaning of ramp and outage limits

Status: accepted

Date: 2026-12-31

## Context

The guide names ramps and outages as limits but does not define them. A strict ramp limit in both directions contradicts the energy limit. A battery that discharges with 4 kW and is empty at the next step would have to stop at once, although the ramp limit forbids it. The step would be unsolvable and the episode would fail under [ADR-005](ADR-005-infeasible-step-fails-the-episode.md).

## Decision

- The ramp limit is given in kW per hour and applies to the battery power. It is measured from the power that was executed in the previous step. The first step has no ramp limit.
- The ramp limit slows down an increase of the power. A decrease to zero is always permitted, also when the strategy requests the opposite direction.
- During an outage of the battery its power is zero at once.
- During an outage of the grid the import and the export are zero. The battery has to balance the net load exactly.
- An outage applies to a whole step.

## Consequences

The limits of the battery always permit zero power. A step is therefore unsolvable only if a grid limit cannot be met. A photovoltaic surplus during an outage of the grid is unsolvable when the battery is full, because curtailment is not part of the model.

Plants with a strict ramp limit in both directions are not represented. Such a rule would need a strategy that looks ahead, and it would need a new decision.

## Origin

The decision is an assumption that was made for DT-01-02. The maintainer accepted it on 2026-12-31.
