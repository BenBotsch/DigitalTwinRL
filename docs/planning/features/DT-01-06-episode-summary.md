---
id: DT-01-06
title: "Episode summary and grid metrics"
epic: DT-01
status: done
priority: p0
owner: unassigned
depends_on: [DT-01-04]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-01-06 Episode summary and grid metrics

Epic [DT-01](../epics/DT-01-battery-environment.md) Battery environment and replay

## Goal

Calculate every reported value of an episode from its single steps.

## Scope

- `EpisodeSummary` with terminal energy, cost, import, peak, interventions and violations
- Energy cost, total cost, throughput and remaining energy as separate values
- Load factor and mean absolute change of load for the import
- Worst week next to each total value

## Not in scope

Statistics across episodes, which come from ResearchKit. The limits of the epic apply as well.

## Acceptance

- [x] The summary can be rebuilt completely from the step records
- [x] Interventions and physical violations are counted separately
- [x] The load factor is undefined without import and never zero
- [x] Series with different sampling rates are harmonised or rejected

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `summary_rebuilt_from_steps`
- `load_factor_undefined_without_import`
- `ramp_requires_fixed_interval`
- `worst_week_reported`

## Expected artifacts

- `protocols/twin.battery/v1/metrics.yaml`

## Depends on

- [DT-01-04](DT-01-04-replay-and-scenarios.md) Scenario format, deterministic reset and replay

## Source

Section 2 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the detailed guide. No implementation and no measurement yet.
- 2026-12-31: `summarise`, `EpisodeSummary` and `protocols/twin.battery/v1/metrics.yaml` with 14 metrics were added. The tests were written first and failed because the names were missing. In a fresh environment with the built package, `python -m unittest discover -s tests` then passed on Windows 11 with Python 3.12.7. It ran 165 tests, and 13 of them were skipped because ResearchKit is not installed. ruff and `mypy --strict` reported no findings.
- 2026-12-31: `summary_rebuilt_from_steps` writes an episode, reads it again and compares the summary with sums from the text of the stored rows. `ramp_requires_fixed_interval` rejects another step length and a gap. Series with different sampling rates are rejected and not converted.
- 2026-12-31: `uv run python examples/replay_demo.py` prints the metrics of the constructed episode. They come from random requests and are no result of a strategy.
- 2026-12-31: `metrics.yaml` was read once with PyYAML, and `MetricSpec` of the local ResearchKit accepted all 14 entries. This check is not part of the tests, because ResearchKit is not installed.
- 2026-12-31: Negative finding. A trial with 42 deliberate faults in a copy of the code showed that the first tests did not notice four of them. One of them rejected every episode that fails before its planned end. Tests were added, and all 42 faults are now noticed.
- 2026-12-31: Negative finding. The study plan keeps a failed episode in the denominator of the total cost, and ResearchKit needs a number for it. The guide does not name this number. It has to be fixed for [DT-03-06](DT-03-06-pilot-study.md) before the first result.
- 2026-12-31: The guide leaves the meaning of a week, the throughput and the values of a failed episode open. The assumptions are written down in [ADR-009](../../adr/ADR-009-summary-of-an-episode.md) with the status `proposed`.
- 2026-12-31: Known limits. An interrupted episode is detected only if its horizon is finite. The summary trusts the records, and `replay` checks them against the scenario. The protocol is not complete before `protocol.yaml` of [DT-02-02](DT-02-02-terminal-energy.md) exists. ResearchKit needs no change.
- 2026-12-31: The points of the definition of done about baselines, results, model terms and model card do not apply, because nothing is trained or measured. The CI has not run yet, so the status is `review`.
- 2026-12-31: The maintainer accepted [ADR-009](../../adr/ADR-009-summary-of-an-episode.md). The number that stands for the total cost of a failed episode stays open for [DT-03-06](DT-03-06-pilot-study.md).
- 2026-12-31: [CI run 53044925515](https://github.com/BenBotsch/DigitalTwinRL/actions/runs/53044925515) passed on Ubuntu 24.04 and Windows Server 2025. It ran 165 tests on each system, and 13 of them were skipped because ResearchKit is not installed. The status is `done`.
