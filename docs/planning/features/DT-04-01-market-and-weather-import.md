---
id: DT-04-01
title: "Import of SMARD and DWD data"
epic: DT-04
status: planned
priority: p2
owner: unassigned
depends_on: [DT-03-03]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-04-01 Import of SMARD and DWD data

Epic [DT-04](../epics/DT-04-external-scenarios.md) External scenario adapter

## Goal

Use real prices and weather with a versioned origin.

## Scope

- Manifests for both sources with terms of use
- Documented conversion from wholesale price to tariff

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] Tariff and weather carry the time at which they were known
- [ ] Missing hours are marked and not filled silently

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `known_at_respected`
- `missing_hours_marked`

## Expected artifacts

- `data/manifests/`

## Depends on

- [DT-03-03](DT-03-03-safety-projection.md) Projection and intervention log

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide.

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
