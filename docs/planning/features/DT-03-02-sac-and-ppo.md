---
id: DT-03-02
title: "D3: SAC and PPO"
epic: DT-03
status: planned
priority: p1
owner: unassigned
depends_on: [DT-03-01]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-03-02 D3: SAC and PPO

Epic [DT-03](../epics/DT-03-learned-control.md) SAC, PPO and projection

## Goal

Train two learned policies with the same information as MPC.

## Scope

- Stable-Baselines3 with continuous action
- Same observation and same forecast as D2
- PPO as on-policy reference and SAC with a replay buffer, trained separately

## Not in scope

The limits of the epic apply.

## Acceptance

- [ ] SAC and PPO have separate results
- [ ] Results are shown per seed with interquartile mean and performance profile
- [ ] The comparison uses the unscaled cost account
- [ ] A damaged or unknown policy file is rejected before it is loaded

The [definition of done](../definition-of-done.md) applies as well.

## Tests

- `same_observation`
- `seed_reporting`
- `unscaled_cost_account`
- `damaged_policy_rejected`

## Expected artifacts

- `src/digitaltwinrl/adapters/stable_baselines3/`
- `MODEL_CARD.md`

## Depends on

- [DT-03-01](DT-03-01-training-protocol.md) Training protocol with chronological blocks

## Source

[Chapter 4](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/source/04-benchmarks.md), [chapter 7](../../source/07-digitaltwinrl.md) of the guide. Sections 2, 5 and 6 of the [detailed guide](../../source/DigitalTwinRL.md).

## History

- 2026-12-31: Created from the guide. No implementation and no measurement yet.
- 2026-12-31: Compared with the detailed guide. Scope, acceptance and tests extended and planned paths changed as proposed in [ADR-004](../../adr/ADR-004-layout-and-protocol-name.md).
