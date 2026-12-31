# Data card

The repository contains one constructed scenario, `examples/scenario.json`. Its values are invented and describe no real building. The manifest `data/manifests/worked-step.json` records its digest and permitted use.

| Source | Planned use | Open before use |
|---|---|---|
| SMARD | Market prices | Terms of use, conversion to a tariff, digest |
| DWD open data | Weather | Terms of use, station and period, digest |
| CityLearn | Buildings | Licence, revision, digest |
| BOPTEST | External test cases | Licence, version of the container |

A source stays blocked until its manifest records origin, licence, permitted use and digest.
