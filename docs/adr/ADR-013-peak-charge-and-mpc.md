# ADR-013 Peak charge and planning problem of the MPC

Status: accepted

Date: 2027-01-01

## Context

The guide describes the objective of the MPC with step cost, optional peak charge and a soft terminal term. A charge per billing period bills only the increase above the previous peak. The guide does not say how a tariff contains such a charge, what a strategy knows about it, and what the MPC does if a predicted step has no solution or a forecast is missing. It leaves the choice between Pyomo and CVXPY open.

## Decision

### Peak charge

- `CostSpec` can contain a `PeakCharge` with a price in EUR per kW and the highest import of the billing period before the episode. The whole episode belongs to one billing period.
- The peak is the highest mean import of one step. Feed-in never counts.
- `step_cost` bills the increase in the step in which it happens. The sum over the episode is the price times the total increase. The charge is part of the reward.
- The previous peak is part of the observation of every strategy. It is `None` if the tariff has no charge.
- The format `scenario@2` adds the required field `peak_charge` to the costs. A tariff without a charge stays in the format `scenario@1`.
- `EpisodeSummary` reports the charge separately. `EpisodeSummary.metrics` stops with an error for such an episode, because the frozen metric `total_cost_eur@1` does not contain this cost. A study with a peak charge needs a new version of the protocol.

### Planning problem

- `mpc@1` plans with the forecast in its observation and with the values that were measured now. It solves the problem again for each decision, executes the first step only and keeps nothing in between.
- A binary mode for each step prevents simultaneous charging and discharging under every price. A second one prevents simultaneous import and export, and it is added only where the feed-in is worth more than the import.
- The plan contains the ramp limit and an outage that is visible now. A later outage is unknown, so battery and grid count as available after the current step.
- The grid limits of later steps are soft, with a price of 1000 EUR per kW. The current step may exceed them only if no battery power meets them. The projection still applies to the request of the MPC as to every other one.
- The plan ends at the end of a finite horizon or at the first step without a predicted value. Without a value for the current step the MPC requests zero.
- The target and the weight of the terminal term have no default. They are part of the ID and have to be fixed before a test run. The term applies to the end of the plan and does not guarantee the energy at the end of the episode. The comparison needs `ReturnController` as for every other strategy ([ADR-011](ADR-011-terminal-energy-and-return.md)).
- HiGHS uses one thread, no relative gap and no time limit. The decision then does not depend on the load of the computer.
- The problem is written with Pyomo. The packages are the optional dependency `digitaltwinrl[highs]`.

## Alternatives

The charge could be billed once at the end of the episode. A learned strategy would get the cost long after its cause, and a failed episode would never pay it.

Hard grid limits for the predicted steps would be simpler. One predicted load above the limits would then leave no plan at all, although the forecast can be wrong.

A linear problem without binary modes would be faster. It is wrong with a ramp limit and with a feed-in that is worth more than the import, and it burns energy under negative prices.

A time limit would bound the slowest decision. Two computers could then reach different decisions for the same episode.

CVXPY would describe the problem as well. It installs several other solvers and SciPy, while Pyomo needs no further package.

## Consequences

The schema of the step record changes to `step-record@3`, because the observation contains the peak and the cost contains the charge. Records in the old schema are rejected.

An episode that crosses the end of a billing period cannot be represented. An episode has to start with a peak that is chosen before the experiment, and a low one makes the charge more important than it would be in a real month.

The MPC treats the forecast as certain. It has no reserve for a forecast error, so an unexpected load can still set a new peak.

The Pyomo interface to HiGHS belongs to its `contrib` packages and can change with a minor version. The version is therefore limited to 6.11.

## Origin

The decision is an assumption that was made for DT-02-03. The maintainer accepted it on 2027-01-01.
