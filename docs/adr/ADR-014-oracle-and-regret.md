# ADR-014 Oracle, regret and perfect forecasts

Status: accepted

Date: 2027-01-01

## Context

The guide demands an oracle with a fully known future and identical physical limits, and it reports the regret separately. [ADR-001](ADR-001-same-information.md) says that the oracle is no competitor. The guide does not define what the oracle knows, which energy it has at the end, how the regret is calculated and what happens to a strategy whose forecast is perfect.

## Decision

### Oracle

- `Oracle` solves the planning problem of the MPC once for the whole episode, with the true values of the scenario and with every outage. It has the same battery, limits, costs and peak charge as the strategies.
- All grid limits are hard. The energy at the end equals the target of the comparison exactly. The oracle therefore has no terminal weight.
- It needs a finite horizon. If no schedule meets all limits and the target, there is an error and no bound for this episode.
- It passes the same simulation and projection as every strategy. Its cost comes from the step records and not from the solver.
- Its ID starts with `oracle@`. It is not in the catalogue of the strategies, because its constructor needs the scenario. A strategy receives a `Setting` and its observations only.

### Ranking

- `compare_costs` rejects an episode of an oracle on both sides.
- It also rejects a strategy whose forecast predicted every later load and every later photovoltaic power of the episode exactly. Such a strategy has the knowledge of an oracle. Prices are not checked, because they can be published in advance. A power of zero is no evidence, because there is no generation at night.

### Regret

- The regret is the total cost of a strategy minus the total cost of the oracle in the same scenario. `calculate_regrets` returns it apart from the comparison.
- All records are replayed with the limits, the costs and the data of the scenario. A record that was made under other limits is rejected.
- The rule for the energy at the start and at the end is the one of the comparison ([ADR-011](ADR-011-terminal-energy-and-return.md)).
- A strategy that is cheaper than the oracle by more than 0.0001 EUR blocks the calculation. The oracle is then no bound.

## Alternatives

The MPC with a perfect forecast could serve as the oracle. It knows no later outage, its later limits are soft and its horizon can be shorter than the episode. Its cost is then no bound.

The cost of the solver could be used directly. An error in the planning problem would then change the regret without being noticed.

The oracle could be an entry in the catalogue with a mark. A study could then start it like a strategy, and the interface of all strategies would need the scenario.

The digest of the limits could be stored in each step record. The replay checks more and does not change the schema.

## Consequences

The regret contains the missing knowledge of the future. It is no saving that a better strategy could reach.

An episode without a schedule that meets all limits has no regret. A study has to report these episodes separately, because they are missing in the mean of the regret.

A variant with a forecast error of zero cannot take part in a comparison. The disturbance suite needs a positive smallest error or has to report this variant next to the oracle.

The check of the forecast finds only a perfect one. A forecast with a very small error passes, so the study has to state its error.

The energy at the end may differ from the target within the tolerance of the protocol. A strategy could save a small amount this way, which the tolerance of 0.0001 EUR covers only for a small energy tolerance and usual prices.

The whole episode is one mixed-integer problem. Its solution time grows with the length of the episode and depends strongly on the tariff.

## Origin

The decision is an assumption that was made for DT-02-04. The maintainer accepted it on 2027-01-01.
