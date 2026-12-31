---
id: DT-03-07
title: "Release and scheduled benchmark workflows"
epic: DT-03
status: planned
priority: p1
owner: unassigned
depends_on: [DT-01-05, DT-03-06]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-03-07 Release and scheduled benchmark workflows

Epic [DT-03](../epics/DT-03-learned-control.md) SAC, PPO and projection

## Goal

Make benchmark runs and releases repeatable without exposing the protected holdout.

## Scope

- `benchmark.yml` runs on a schedule with approved development data, on a controlled runner, and only when inputs or components have changed
- Expensive unchanged features come from validated caches
- `release.yml` is started manually, evaluates the protected holdout and waits for a review of the results
- Each release contains an SBOM, an attestation of the artifacts, a changelog and a report that is generated reproducibly
- Both workflows have a limit for cost and runtime
- After a release, the rollback to the previous artifact version is tested
- Changed sources and software versions are treated as new candidates, and a scheduled update run opens a reviewable proposal when needed

## Not in scope

Automatic publication of data, models or confidential files. Every release needs the approval of the maintainer. A container image is built only when a need for it is proven. The limits of the epic apply as well.

## Acceptance

- [ ] The release workflow has no trigger other than the manual start
- [ ] The benchmark workflow cannot read the protected holdout
- [ ] Unreviewed external pull requests never run on a private runner
- [ ] A changed input or component invalidates the cache entry
- [ ] A run that exceeds its limit stops and is reported as a resource failure
- [ ] The report of a release can be generated again from its archived artifacts
- [ ] The rollback to the previous artifact version has been executed and recorded

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `release_requires_manual_start`
- `benchmark_has_no_holdout_access`
- `changed_input_invalidates_cache`
- `report_regenerates_from_artifacts`
- `rollback_to_previous_artifact`

## Expected artifacts

- `.github/workflows/benchmark.yml`
- `.github/workflows/release.yml`
- `CHANGELOG.md`

## Depends on

- [DT-01-05](DT-01-05-package-scaffold.md) Package with import boundaries and CI
- [DT-03-06](DT-03-06-pilot-study.md) Pilot study of MPC against SAC

## Source

Sections 3 and 6 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the detailed guide after a second comparison. No implementation and no measurement yet.
