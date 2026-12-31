# Reference strategies and oracle

> The data is invented. The report shows that the comparison works and supports no statement about a real building, a tariff or the order of the strategies.

`uv run python scripts/reference_report.py` writes this file and [reference-controllers.json](reference-controllers.json) with all values without rounding. The scenario `building-b-test` has 24 steps and the digest `963236ef4853`. There is one episode, so there is no spread and no interval.

## Strategies

All strategies got the same forecast. Its simulated relative error after 24 hours is 0.2, and it covers 24 steps. The strategies are listed in the order of the study plan and not by their cost.

| Strategy | Total cost in EUR | Energy cost in EUR | Peak import in kW | Throughput in kWh | Interventions | Violations | Energy at the end in kWh | Difference to D0 in EUR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| D0 | 5.0064 | 5.0064 | 2.8300 | 0.0000 | 0 | 0 | 5.0000 | none |
| D1 | 3.9726 | 3.5796 | 4.7000 | 19.6469 | 0 | 0 | 5.0000 | -1.0338 |
| D2 | 2.7468 | 2.2661 | 4.7000 | 24.0316 | 0 | 0 | 5.0000 | -2.2596 |

| Strategy | ID |
|---|---|
| D0 | `idle@1_return@1_5.0` |
| D1 | `rule@1_low_0.24_high_0.34_return@1_5.0` |
| D2 | `mpc@1_target_5.0_weight_0.29_return@1_5.0` |

## Oracle

`oracle@1_target_5.0` knows every value of the episode in advance. It is an optimistic bound under the same limits, costs and terminal energy. It is no strategy and takes no part in the comparison above.

| Total cost in EUR | Energy cost in EUR | Peak import in kW | Throughput in kWh | Interventions | Violations | Energy at the end in kWh |
|---:|---:|---:|---:|---:|---:|---:|
| 2.7278 | 2.2471 | 4.7000 | 24.0316 | 0 | 0 | 5.0000 |

The regret is the total cost of a strategy minus the total cost of the oracle.

| Strategy | Regret in EUR |
|---|---:|
| D0 | 2.2786 |
| D1 | 1.2448 |
| D2 | 0.0190 |

## Limits

- One constructed day is no evidence for a difference between strategies.
- The shares of D1, the terminal weight of D2 and the forecast error were chosen for this demonstration. They are not tuned and not fixed for a study.
- The values were calculated with highspy 1.16.1 and pyomo 6.11.0. The plan of D2 can have several solutions with the same planned cost, so another version of the solver can lead to other costs of D2.
- The regret contains the missing knowledge of the future. It is therefore no saving that a better strategy could reach.
