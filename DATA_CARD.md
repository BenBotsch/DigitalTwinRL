# Data card

The repository contains constructed data only. Its values are invented and describe no real building and no real tariff. Every file has a manifest with its origin, licence, permitted use and digest.

| File | Content | Manifest |
|---|---|---|
| `examples/scenario.json` | One step of the guide | `data/manifests/worked-step.json` |
| `data/fixtures/doubled-hour/scenario.json` | Eight steps in the doubled hour of 25 October 2026, with negative prices, a missing measurement and an outage of the battery | `data/manifests/doubled-hour-scenario.json` |
| `data/fixtures/doubled-hour/episodes.jsonl` | The recorded episode of this scenario with random requests | `data/manifests/doubled-hour-episodes.json` |
| `data/fixtures/reference-days/train.json` | 24 hourly steps of 1 June 2026 with load, photovoltaics and prices, from which the demo determines the price limits | `data/manifests/reference-days-train.json` |
| `data/fixtures/reference-days/test.json` | 24 hourly steps of 3 June 2026 for the same building, with one negative price | `data/manifests/reference-days-test.json` |
| `data/fixtures/synthetic-weeks/cases.json` | Index of 32 constructed weeks of quarter hours from 3 March to 22 June 2025 for eight buildings, of which 28 belong to the split of the protocol | `data/manifests/synthetic-weeks.json` |

The recorded episode checks the mechanics and is no result of a strategy. The command `uv run python examples/replay_demo.py` creates it again and compares it with the stored file.

The constructed weeks are calculated and not stored. The index contains the digest of each one, and `uv run python scripts/training_protocol.py` writes the index, its manifest and the split again.

The following sources are planned.

| Source | Planned use | Open before use |
|---|---|---|
| SMARD | Market prices | Terms of use, conversion to a tariff, digest |
| DWD open data | Weather | Terms of use, station and period, digest |
| CityLearn | Buildings | Licence, revision, digest |
| BOPTEST | External test cases | Licence, version of the container |

A source stays blocked until its manifest records origin, licence, permitted use and digest.
