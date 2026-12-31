---
id: DT-03
title: "SAC, PPO and projection"
status: planned
priority: p1
depends_on: [DT-02]
created_at: 2026-12-31
updated_at: 2026-12-31
---

# DT-03 SAC, PPO and projection

## Goal

Find out when a learned strategy saves cost compared with MPC.

## Acceptance

The requested and the executed action are both archived. Seeds are reported separately.

## Not in scope

A policy that constantly presses against the limits is reported as conspicuous even when it is cheap.

## Depends on

- [DT-02](DT-02-reference-controllers.md)

## Features

| Feature | Title | Depends on |
|---|---|---|
| [DT-03-01](../features/DT-03-01-training-protocol.md) | Training protocol with chronological blocks | [DT-02-04](../features/DT-02-04-oracle.md) |
| [DT-03-02](../features/DT-03-02-sac-and-ppo.md) | D3: SAC and PPO | [DT-03-01](../features/DT-03-01-training-protocol.md) |
| [DT-03-03](../features/DT-03-03-safety-projection.md) | Projection and intervention log | [DT-03-02](../features/DT-03-02-sac-and-ppo.md) |
| [DT-03-04](../features/DT-03-04-hierarchical-control.md) | D4: MPC set point with learned corrections | [DT-03-03](../features/DT-03-03-safety-projection.md) |
| [DT-03-05](../features/DT-03-05-four-strategies-demo.md) | Demo with four strategies in the same week | [DT-03-03](../features/DT-03-03-safety-projection.md) |
| [DT-03-06](../features/DT-03-06-pilot-study.md) | Pilot study of MPC against SAC | [DT-01-06](../features/DT-01-06-episode-summary.md), [DT-01-07](../features/DT-01-07-researchkit-packages.md), [DT-03-03](../features/DT-03-03-safety-projection.md) |
| [DT-03-07](../features/DT-03-07-release-and-benchmark-workflows.md) | Release and scheduled benchmark workflows | [DT-01-05](../features/DT-01-05-package-scaffold.md), [DT-03-06](../features/DT-03-06-pilot-study.md) |

## Source

The epic comes from [chapter 12](https://github.com/BenBotsch/ResearchKit/blob/develop/docs/source/12-backlog.md) of the guide. The deliverable and the acceptance are repeated in section 7 of the [detailed guide](../../source/DigitalTwinRL.md).
