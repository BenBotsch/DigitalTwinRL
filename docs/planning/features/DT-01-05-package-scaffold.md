---
id: DT-01-05
title: "Package with import boundaries and CI"
epic: DT-01
status: in_progress
priority: p0
owner: unassigned
depends_on: [DT-01-01]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-01-05 Package with import boundaries and CI

Epic [DT-01](../epics/DT-01-battery-environment.md) Battery environment and replay

## Goal

Make the package installable and protect the boundaries of the domain before external libraries are added.

## Scope

- `pyproject.toml` and `uv.lock` for Python 3.12, ResearchKit as published wheels and no relative paths
- Local test doubles for the ResearchKit contracts, the runner and the paired evaluation until these packages are released
- Composition root in `bootstrap/`, ports as typed protocols
- Checks for format, lint, types and import boundaries before the tests
- CPU tests on Windows and Ubuntu with the built package in a fresh environment
- Actions pinned to full commit SHAs with `contents: read`

## Not in scope

Container image and GPU jobs. The release and benchmark workflows belong to [DT-03-07](DT-03-07-release-and-benchmark-workflows.md). The limits of the epic apply as well.

## Acceptance

- [ ] The domain imports no vendor SDK, no user interface and no network library
- [ ] The tests run against the installed wheel and not against the source folder
- [ ] A fresh clone starts the CPU demo without a private key
- [ ] The same contract tests run against the local test doubles and, after their release, against the ResearchKit packages
- [ ] A test double is never part of the built wheel

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `domain_import_boundaries`
- `wheel_install_smoke`
- `researchkit_contract_parity`

## Expected artifacts

- `pyproject.toml`
- `uv.lock`
- `src/digitaltwinrl/bootstrap/`
- `.github/workflows/`
- `tests/contracts/`

## Depends on

- [DT-01-01](DT-01-01-battery-step.md) Battery step with physical limits

## Source

Sections 3, 6 and 7 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the detailed guide. No implementation and no measurement yet.
- 2026-12-31: Scope extended by the local test doubles for ResearchKit, which section 7 of the guide asks for.
