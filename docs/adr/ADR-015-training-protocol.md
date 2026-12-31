# ADR-015 Training protocol and constructed weeks

Status: proposed

Date: 2027-01-01

## Context

The guide demands chronological blocks with a gap as long as the largest window, scaling on training data only, three pilot seeds and several weeks without overlap. It splits by weather block, building and period. It does not say which data the blocks contain, how long they are, how many of them each partition gets and how the rules are enforced. The repository has no data that covers several weeks yet.

## Decision

### Data

- The pilot data is constructed. `synthetic_weeks` returns 32 scenarios, which are 16 consecutive weeks of quarter hours with two buildings each. The first week starts on 3 March 2025. Load, generation and tariff are invented.
- The repository stores an index with origin, period and digest of each scenario, and not the scenarios themselves. The calculation returns the same bytes on every platform.
- All prices are positive. A negative price belongs to the disturbance catalogue.

### Split

- A block is one calendar week in UTC. All buildings of a week have the same weather and the same tariff, so they form one group. The block is the unit of the evaluation.
- The first eight weeks are the training, two weeks are the validation and four weeks are the test. The largest window is the horizon of 24 hours. The first week after the training and the first one after the validation are left out as gaps, because the weeks follow each other directly.
- No block, building, weather or scenario belongs to two partitions. `TrainingPlan` checks this together with the gaps, and an invalid plan cannot be created.
- `splits.json` contains the `SplitManifest` of ResearchKit under `split`. The largest window and the pilot seeds stand next to it, because the contract has no field for them.

### Training and evaluation

- `train` accepts scenarios of the training partition and seeds of the plan only. The validation partition serves the choice of settings through `evaluate`.
- `evaluate` compares the digest of the policy, its normaliser and its buffer before and after each episode with the one after the training. The records of an episode are stored after this check. The ID of the strategy contains the digest, so two trained states never share records.
- Training steps are updates of the parameters. Simulation steps are the simulated steps from which the policy learned. Offline time is the elapsed time of scaling and training. There is no total.
- `cost_scores` returns one score per episode with its block as group. All test cases have to be present.

## Alternatives

The scenario files could be stored. They would add about 3 MB that nobody reads, and the digests already show every change.

The gap could be 24 hours within a week. The remaining days would form a shorter episode, which is not comparable with the others.

Training and test could contain the same buildings. The result would then say nothing about a new building.

The policy could be copied before the test. A hidden update would then stay unnoticed instead of stopping the run.

## Consequences

Results on these weeks show the mechanics and support no statement about a real household. Real data needs a new index, a new split and a new version of the protocol.

The test weeks lie later in the year than the training weeks, so they have more sun. This belongs to the question whether a policy transfers to a later period.

Four test blocks give a wide interval. The single results have to be shown next to it.

The digest depends on the honesty of the adapter. A learning library that hides a part of its state from `state_sha256` could still learn unnoticed. The adapter of DT-03-02 needs a test for this.

The records of an interrupted episode of a trained policy are lost, and the episode starts again.

`fit_thresholds` of the price rule takes any scenario. A study has to select its training scenarios through the plan.

## Origin

The decision is an assumption that was made for DT-03-01. The maintainer has not confirmed it yet.
