# ADR-004 Layout and protocol name of the detailed guide

Status: accepted

Date: 2026-12-31

## Context

The first planning used the general lab layout with `plugins/`, `data/synthetic_examples/` and the protocol `dispatch`. The detailed guide for this repository names other folders and the protocol `twin.battery@1`. Nothing has been created under either set of names.

## Decision

The planned artifacts use the names of the detailed guide. The domain has the folders `plant/`, `tariff/`, `controller/` and `constraints/`. Each external library has its own folder below `adapters/`. Fixtures are stored in `data/fixtures/`, and the protocol is stored in `protocols/twin.battery/v1/`.

Two points differ from the guide. The backlog stays in `docs/planning/`, as in all repositories of the portfolio. `adapters/stable_baselines3/` is added, because the guide names no folder for the learned strategies.

## Consequences

The layout differs from the general lab layout in ResearchKit, which has a folder `plugins/`. Strategies are found through entry points, so the folder has no effect on ResearchKit.

## Origin

The decision was derived from section 3 and section 4 of the guide. The maintainer accepted it on 2026-12-31.
