---
id: DT-03-01
title: "Training protocol with chronological blocks"
epic: DT-03
status: review
priority: p1
owner: unassigned
depends_on: [DT-02-04]
created_at: 2026-12-31
updated_at: 2027-01-01
---

# DT-03-01 Training protocol with chronological blocks

Epic [DT-03](../epics/DT-03-learned-control.md) SAC, PPO and projection

## Goal

Prevent leakage between training and test periods.

## Scope

- Chronological blocks with a gap as long as the largest window
- Scaling on training data only
- Three pilot seeds and several weeks without overlap
- Pilot seeds 17, 29 and 43
- Split by complete weather block, building and period

## Not in scope

The limits of the epic apply.

## Acceptance

- [x] Quarter hours are never treated as independent cases
- [x] Training steps, simulation steps and offline time are reported separately
- [x] Neither the normaliser nor the replay buffer is updated on test days
- [x] No group appears in two partitions

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `gap_between_blocks`
- `scaling_train_only`
- `no_update_on_test_days`
- `no_group_overlap`

## Expected artifacts

- `protocols/twin.battery/v1/splits.json`

## Depends on

- [DT-02-04](DT-02-04-oracle.md) Oracle with full knowledge

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide. Sections 2, 4 and 5 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
- 2026-12-31: Compared with the detailed guide. Scope, acceptance and tests extended and planned paths changed as proposed in [ADR-004](../../adr/ADR-004-layout-and-protocol-name.md).
- 2027-01-01: `TrainingPlan`, `chronological_split` and `fit_scaling` were added in `src/digitaltwinrl/domain/training/`. `train`, `evaluate` and `cost_scores` are in `src/digitaltwinrl/application/training.py`, and the ports `Trainer` and `TrainedPolicy` are in `src/digitaltwinrl/ports/`. `uv run python scripts/training_protocol.py` writes `splits.json`, the index of the constructed weeks and its manifest.
- 2027-01-01: The four named tests are in `tests/unit/test_training.py`. The tests were written before the code. `gap_between_blocks` checks a distance that is exactly long enough and one that is a quarter hour too short. `scaling_train_only` rejects each scenario of validation and test. `no_update_on_test_days` lets a policy change its weights, its normaliser or its buffer during a test episode. The run stops, and no record is stored. `no_group_overlap` checks blocks, buildings, weather, scenarios and periods. `tests/integration/test_training_protocol.py` checks the stored files.
- 2027-01-01: The data is constructed, because the repository has no measured weeks. This choice and the sizes of the partitions are written down in [ADR-015](../../adr/ADR-015-training-protocol.md) with the status `proposed`. The files are identical on Windows 11 and on Ubuntu under WSL.
- 2027-01-01: A trial with 46 deliberate faults in copies of the code showed five faults that the first tests did not notice. Tests for all five were added, and the repeated trial noticed all 46. The trial is not part of the tests.
- 2027-01-01: In a single trial with four processes at the same time, the oracle solved each of four training weeks in 1.4 s to 1.6 s. No strategy was run on a test week. The trial is not part of the tests.
- 2027-01-01: Known limits. No learning method is connected, so the tests use a small substitute that does not learn a strategy. The check of the state is only as complete as the digest that an adapter returns. The study plan still names its dataset with a symbolic ID. A failed episode has no cost, so it blocks `cost_scores` until DT-03-06 defines a rule for it.
- 2027-01-01: ResearchKit was not changed. The port `ManifestCheck` now also checks a split, and the stored split passes the `SplitManifest` of the local ResearchKit packages. `SplitManifest` has no field for the largest window and the seeds, so they stand next to it. The points of the definition of done about model terms and model card do not apply, because no model is trained. The CI has not run for this change yet, so the status is `review`.
