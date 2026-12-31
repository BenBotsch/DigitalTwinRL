# ADR-009 Summary and metrics of an episode

Status: accepted

Date: 2026-12-31

## Context

The guide lists the values of an `EpisodeSummary` and gives formulas for the load factor and the change of load. It does not say what a week is, which week is the worst one, how the throughput is measured, what a failed episode reports or when an import counts as zero.

## Decision

- The summary is calculated from the step records only. Records that are not one complete episode in the right order are rejected.
- A week is any period of seven days in a row within the episode, and it may start at any step. The worst week has the highest sum. Every value that is a sum over the steps has its own worst week. The peak has none, because the highest value of the episode is also the one of its worst week.
- An episode of less than seven days has no worst week, and its value is undefined. The same applies if no whole number of steps fills seven days.
- The throughput is the energy that the battery charged or discharged at the AC connection. The cost of wear uses the same quantity.
- The peak is the highest import, measured as the mean of one step. The feed-in is neither part of the peak nor subtracted from the import.
- The load factor is undefined if the highest import is at most $10^{-9}$ kW. This is the tolerance of the limits, and it keeps rounding errors from looking like an import.
- The change of load is undefined for a single step. Records with different step lengths or a gap are rejected and not converted.
- An intervention is a request that the limits changed. A violation is a step in which a grid limit could not be met. The step is not executed, so an episode has at most one violation.
- A failed episode has no terminal energy, no totals and no grid metrics, because they would cover less time than planned and look too low. The counts and the failure with its cause remain.
- Every metric is undefined if one planned case has no value. There are two exceptions. The violations also have a value for a failed episode, and the total cost keeps the case in the denominator, as the study plan of the guide demands.
- The remaining energy is reported but is no metric with a direction, because all strategies have to end with the same energy.

## Alternatives

Calendar weeks or fixed blocks of seven days are easier to name. They depend on the start of the episode, they can divide an expensive period into two harmless halves, and they leave an incomplete week at the end.

Partial totals of a failed episode could be reported with a mark. They would soon appear in a table next to complete ones.

## Consequences

ResearchKit needs a number that stands for the total cost of a failed episode. The penalty of the reward is no cost under [ADR-007](ADR-007-observation-reward-and-end-of-an-episode.md), and zero would reward a failure. The number therefore has to be fixed for [DT-03-06](../planning/features/DT-03-06-pilot-study.md) before its first result.

The end of an episode that is only cut off is not part of its records. If such an episode was interrupted, the summary cannot notice it.

Worst weeks of the same episode can overlap for different values. They are not independent samples and get no confidence interval.

## Origin

The decision is an assumption that was made for DT-01-06. The maintainer accepted it on 2026-12-31.
