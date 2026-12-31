---
id: DT-01-07
title: "ResearchKit as published packages"
epic: DT-01
status: planned
priority: p1
owner: unassigned
depends_on: [DT-01-05, RK-07-02]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-01-07 ResearchKit as published packages

Epic [DT-01](../epics/DT-01-battery-environment.md) Battery environment and replay

## Goal

Replace the local test doubles by the published packages of ResearchKit before a study uses them.

## Scope

- `bb-research-contracts` and `bb-research-bench` as dependencies from the index with an entry in `uv.lock`
- Binding from `tests/contracts/researchkit.py` moved to `adapters/`
- Contract tests against ResearchKit without the possibility to skip them

## Not in scope

Changes in ResearchKit. The limits of the epic apply as well.

## Acceptance

- [ ] The same contract tests pass against the test doubles and against the published packages
- [ ] A missing ResearchKit package fails the tests and never skips them
- [ ] `uv.lock` pins both packages with version and hash, without a path or a Git reference

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `researchkit_contract_parity`
- `researchkit_binding_not_skipped`

## Expected artifacts

- `src/digitaltwinrl/adapters/researchkit/`
- `uv.lock`

## Depends on

- [DT-01-05](DT-01-05-package-scaffold.md) Package with import boundaries and CI
- [RK-07-02](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/planning/features/RK-07-02-first-release.md) First release of contracts and bench

## Source

Section 7 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: The maintainer separated this feature from [DT-01-05](DT-01-05-package-scaffold.md), because the packages are not published yet. The PyPI JSON interface returned 404 for both names on this day.
