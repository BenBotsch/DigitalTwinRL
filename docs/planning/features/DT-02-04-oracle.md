---
id: DT-02-04
title: "Oracle with full knowledge"
epic: DT-02
status: planned
priority: p1
owner: unassigned
depends_on: [DT-02-03]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-02-04 Oracle with full knowledge

Epic [DT-02](../epics/DT-02-reference-controllers.md) Price rule, MPC and oracle

## Goal

Show the optimistic bound under the same physical limits.

## Scope

- Same model and limits as D2
- Separate label in each report

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] No other strategy can request future data
- [ ] The oracle never appears in the ranking

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `future_access_denied`
- `oracle_not_ranked`

## Expected artifacts

- `reports/reference-controllers.md`

## Depends on

- [DT-02-03](DT-02-03-mpc.md) D2: rolling MPC

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide.

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
