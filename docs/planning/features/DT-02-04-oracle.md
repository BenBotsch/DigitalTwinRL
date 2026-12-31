---
id: DT-02-04
title: "Oracle with full knowledge"
epic: DT-02
status: done
priority: p1
owner: unassigned
depends_on: [DT-02-03]
created_at: 2026-12-31
updated_at: 2027-01-01
---

# DT-02-04 Oracle with full knowledge

Epic [DT-02](../epics/DT-02-reference-controllers.md) Price rule, MPC and oracle

## Goal

Show the optimistic bound under the same physical limits.

## Scope

- Same model and limits as D2
- Separate label in each report
- Regret of each strategy against the oracle

## Not in scope

The limits of the epic apply.

## Acceptance

- [x] No other strategy can request future data
- [x] The oracle never appears in the ranking
- [x] Regret is calculated under identical limits and reported separately

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `future_access_denied`
- `oracle_not_ranked`
- `oracle_uses_identical_limits`

## Expected artifacts

- `reports/reference-controllers.md`

## Depends on

- [DT-02-03](DT-02-03-mpc.md) D2: rolling MPC

## Source

[Chapter 7](../../source/07-digitaltwinrl.md) of the guide. Section 2 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
- 2026-12-31: Compared with the detailed guide. Scope, acceptance and tests extended.
- 2027-01-01: `Oracle` was added in `src/digitaltwinrl/adapters/highs/`. It solves the planning problem of D2 once for the whole episode with the true values, every outage, hard grid limits and a fixed terminal energy. The shared problem moved from `controller.py` to `problem.py`. A trial with 231 decisions in 30 constructed cases returned exactly the same decisions of the MPC before and after this change. The trial is not part of the tests.
- 2027-01-01: The three named tests and further ones are in `tests/integration/test_oracle.py`. They were written first and failed. `future_access_denied` checks that the catalogue does not offer the oracle and that no object given to a strategy leads to the data of the scenario. `oracle_not_ranked` checks both sides of `compare_costs`. `oracle_uses_identical_limits` rejects records that were made under other limits or costs. A further test compares the oracle with every schedule on a grid of 1 kW, which is never cheaper.
- 2027-01-01: `calculate_regrets` returns the regret apart from the comparison. `compare_costs` now also rejects a strategy with a perfect forecast of load and generation. The MPC test that compared such a strategy was changed to use the costs directly. These choices are written down in [ADR-014](../../adr/ADR-014-oracle-and-regret.md) with the status `proposed`.
- 2027-01-01: `uv run python scripts/reference_report.py` writes the [report](../../../reports/reference-controllers.md) and its values. On one constructed day the regret is 2.2786 EUR for D0, 1.2448 EUR for D1 and 0.0190 EUR for D2. The data is invented, so these values show only that the calculation works. A test calculates them again. It passed on Windows 11 and on Ubuntu under WSL.
- 2027-01-01: Negative finding. In a single trial with invented data and seven processes at the same time, the oracle solved a day of quarter hours in 0.46 s to 1.05 s. A week of quarter hours took between 1.9 s and 21.4 s with four tariffs. With negative prices at midday it was not finished after 80 s. The trial is not part of the tests. The oracle has no time limit, so a study has to check this case before it plans weeks with negative prices.
- 2027-01-01: A trial with 37 deliberate faults in copies of the code showed eight faults that the first tests did not notice. Tests for five of them were added. They concerned a missing measurement, another energy at the start and the check of the perfect forecast. Three faults are still not noticed. They remove the correction of the tolerance of the solver in the last step, in the projection and in the regret.
- 2027-01-01: Known limits. An episode without a permitted schedule has no regret and has to be reported separately. The check finds only a perfect forecast and not a nearly perfect one. An episode with a peak charge still has no metrics under `twin.battery@1`. The terminal weight of D2 and the shares of D1 in the report are chosen for the demonstration only.
- 2027-01-01: ResearchKit is not affected, and nothing was changed there. The points of the definition of done about model terms and model card do not apply, because no model is trained. The CI has not run yet, so the status is `review`.
- 2027-01-01: The maintainer accepted [ADR-014](../../adr/ADR-014-oracle-and-regret.md).
- 2027-01-01: [CI run 53055523379](https://github.com/BenBotsch/DigitalTwinRL/actions/runs/53055523379) passed on Ubuntu 24.04 and Windows Server 2025. It ran 320 tests on each system, and 13 of them were skipped because ResearchKit is not installed. The status is `done`.
