# ADR-002 Equal terminal energy

Status: accepted

Date: 2026-12-31

## Context

A strategy can lower its cost by using up the energy that was stored at the start.

## Decision

All strategies end with the same stored energy, or a residual value is defined before the first run.

## Consequences

A run that misses the terminal state is no valid comparison.

## Origin

The decision was derived from the guide. The maintainer accepted it on 2026-12-31.
