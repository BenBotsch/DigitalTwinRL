---
id: DT-01-05
title: "Package with import boundaries and CI"
epic: DT-01
status: done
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

Container image and GPU jobs. The switch to the published ResearchKit packages is part of [DT-01-07](DT-01-07-researchkit-packages.md). The release and benchmark workflows belong to [DT-03-07](DT-03-07-release-and-benchmark-workflows.md). The limits of the epic apply as well.

## Acceptance

- [x] The domain imports no vendor SDK, no user interface and no network library
- [x] The tests run against the installed wheel and not against the source folder
- [x] A fresh clone starts the CPU demo without a private key
- [x] The contract tests run against the local test doubles
- [x] A test double is never part of the built wheel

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
- 2026-12-31: Package, ports, composition root, test doubles, demo and CI matrix were added. The tests were written first and failed because the ports, the composition root and `pyproject.toml` were missing. `uv run --frozen python -m unittest discover -s tests` with `UV_NO_EDITABLE=1` then passed on Windows 11 with Python 3.12.7. It ran 63 tests, and 13 of them were skipped because ResearchKit is not installed. ruff and `mypy --strict` reported no findings.
- 2026-12-31: `wheel_install_smoke` builds the wheel, installs it without an index into a fresh environment and runs the demo, the unit tests and the contract tests with it. The content of the wheel equals the package folder, so that a test double cannot get into it.
- 2026-12-31: `domain_import_boundaries` permits a short list of standard modules in the domain. An `import socket` that was added to the battery module for a trial was reported, and the trial was undone. The test reads import statements and does not see a dynamic import with `importlib`.
- 2026-12-31: `researchkit_contract_parity` passed for the test doubles. The same 13 tests also passed for wheels of `bb-research-contracts` and `bb-research-bench` 0.2.0.dev0, which were built locally from ResearchKit commit `03fd9ef3f23b1a433a46b0edb95c9024e8cbba84`. This was a single local run and is not part of the CI.
- 2026-12-31: Negative finding. The ResearchKit packages are not published on PyPI, so they are not a dependency and `uv.lock` does not contain them. The criterion about the contract tests stays open until their release. The binding in `tests/contracts/researchkit.py` then moves to `adapters/`, and the skipped tests become mandatory.
- 2026-12-31: Known limits. The doubles cover only the behaviour that the contract tests describe. They have no abstention, no time limit, no training and no run record, and they must not produce results of a study. The build backend is pinned to `hatchling` 1.27.0, but its own dependencies are not locked.
- 2026-12-31: Effect on ResearchKit. Nothing changes there. This repository needs a release of `bb-research-contracts` and `bb-research-bench`. The points of the definition of done about baselines, results, model terms, model card and migration do not apply, because nothing is trained, measured or released.
- 2026-12-31: The run of the CI on Ubuntu and Windows is still missing, so the status is `review`.
- 2026-12-31: The CI succeeded on Ubuntu and Windows for commit `332fb20` in [run 53039705251](https://github.com/BenBotsch/DigitalTwinRL/actions/runs/53039705251). Both systems ran 81 tests with the built package, and 13 of them were skipped because ResearchKit is not installed. The feature stays in `review`, because the criterion about the ResearchKit packages is open.
- 2026-12-31: The maintainer moved the part of the criterion that needs the published ResearchKit packages to [DT-01-07](DT-01-07-researchkit-packages.md). The remaining criteria are met, so the feature is done.
