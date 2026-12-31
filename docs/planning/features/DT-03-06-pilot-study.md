---
id: DT-03-06
title: "Pilot study of MPC against SAC"
epic: DT-03
status: planned
priority: p1
owner: unassigned
depends_on: [DT-01-06, DT-01-07, DT-03-03]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-03-06 Pilot study of MPC against SAC

Epic [DT-03](../epics/DT-03-learned-control.md) SAC, PPO and projection

## Goal

Answer the main question once under a frozen protocol.

## Scope

- Study `dt-pilot-001` from `examples/study-plan.json` with resolved versions, rights and digests
- Hypothesis, minimum improvement, maximum acceptable harm and budget fixed before the first result
- Use cases for the comparison and the export of the report
- Paired block bootstrap over weather blocks, seeds reported separately
- Release report from the [template](../../research/report-template.md)

## Not in scope

Statements about real buildings or other climates. The limits of the epic apply as well.

## Acceptance

- [ ] Both strategies start and end with 5 kWh and use the same forecast
- [ ] The holdout is used once, after all thresholds are fixed
- [ ] Failed episodes stay in the denominator and are listed with their cause
- [ ] The report contains interval, effect size, number of blocks, hardware and limits
- [ ] A negative result is published in the same form

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `unresolved_reference_blocks_run`
- `overlapping_test_id_blocks_run`
- `failed_episode_in_denominator`
- `protocol_mismatch_rejected`

## Expected artifacts

- `src/digitaltwinrl/application/compare.py`
- `src/digitaltwinrl/application/export_report.py`
- `data/manifests/`
- `reports/pilot.md`

## Depends on

- [DT-01-06](DT-01-06-episode-summary.md) Episode summary and grid metrics
- [DT-01-07](DT-01-07-researchkit-packages.md) ResearchKit as published packages
- [DT-03-03](DT-03-03-safety-projection.md) Projection and intervention log

## Source

Sections 4, 5 and 7 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the detailed guide. No implementation and no measurement yet.
- 2026-12-31: Dependency on DT-01-07 added, because the test doubles must not produce results of a study.
