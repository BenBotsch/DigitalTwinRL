"""Write the index of the constructed weeks, its manifest and the split of the protocol.

The scenarios themselves are not stored, because `synthetic_scenarios` returns the same bytes
again. A frozen protocol is not changed. A new choice needs a new version in a new folder.
"""

import json
from datetime import timedelta
from hashlib import sha256
from pathlib import Path

from digitaltwinrl.bootstrap import index_content, plan_content, synthetic_cases
from digitaltwinrl.domain.training import TrainingPlan, chronological_split

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "data/fixtures/synthetic-weeks/cases.json"
MANIFEST = ROOT / "data/manifests/synthetic-weeks.json"
SPLITS = ROOT / "protocols/twin.battery/v1/splits.json"
SOURCE = "https://github.com/BenBotsch/DigitalTwinRL/blob/develop/"
# Number of weeks. The gaps between the partitions are added to them.
SIZES = {"train": 8, "validation": 2, "test": 4}
# The horizon of the study plan, which is the longest look ahead of all strategies.
LARGEST_WINDOW = timedelta(hours=24)
PILOT_SEEDS = (17, 29, 43)


def files() -> dict[Path, str]:
    """Return the content of each file."""
    cases = synthetic_cases()
    partitions, exclusions = chronological_split(cases, SIZES, largest_window=LARGEST_WINDOW)
    plan = TrainingPlan(
        cases=cases,
        partitions=partitions,
        exclusions=exclusions,
        largest_window=LARGEST_WINDOW,
        seeds=PILOT_SEEDS,
    )
    index = _text(index_content(cases))
    digest = sha256(index.encode()).hexdigest()
    manifest = {
        "id": "synthetic-weeks",
        "revision": "1",
        "sha256": digest,
        "source_uri": SOURCE + CASES.relative_to(ROOT).as_posix(),
        "license_ref": "MIT",
        "allowed_uses": ["demo", "testing", "training"],
        "sensitivity": "public",
        "group_key": "scenario_block",
        "schema_rev": "scenario-index@1",
    }
    return {CASES: index, MANIFEST: _text(manifest), SPLITS: _text(plan_content(plan, digest))}


def _text(content: object) -> str:
    return json.dumps(content, indent=2) + "\n"


if __name__ == "__main__":
    for path, text in files().items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        print(path.relative_to(ROOT).as_posix())
