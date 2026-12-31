# ADR-005 An unsolvable step fails the episode

Status: accepted

Date: 2026-12-31

## Context

Battery, device and grid limits can exclude each other. An empty battery cannot cover a load above the import limit.

## Decision

The step raises a defined simulation error and books no power balance. The episode counts as failed with its time and cause, and it stays in the denominator of the study.

## Consequences

A strategy cannot hide an unsolvable state behind a corrected balance. Load shedding and curtailment of photovoltaics would be new actuators with their own cost model and need a separate decision.

## Origin

The decision was derived from section 2 and section 5 of the guide. The maintainer accepted it on 2026-12-31.
