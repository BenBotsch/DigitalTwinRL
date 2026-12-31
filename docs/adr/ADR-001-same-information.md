# ADR-001 Same information and the same safety projection

Status: accepted

Date: 2026-12-31

## Context

A learned strategy may look better only because it sees more or because its limits are softer.

## Decision

MPC and reinforcement learning get the same forecast that is available at the time of the decision. All strategies pass the same constraint adapter, which logs the requested and the executed action.

## Consequences

The oracle is reported separately, because it knows the future. Interventions are part of every result.

## Origin

The decision was derived from the guide. The maintainer accepted it on 2026-12-31.
