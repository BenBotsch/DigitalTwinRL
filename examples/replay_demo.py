"""CPU demo that interrupts, continues and replays an episode and prints its metrics.

The requests are random. They only show the mechanics and say nothing about a strategy.
"""

import sys
import tempfile
from pathlib import Path
from random import Random

from digitaltwinrl.adapters.jsonl import JsonlEpisodeLog
from digitaltwinrl.application import replay, run_case
from digitaltwinrl.bootstrap import load_scenario
from digitaltwinrl.domain.episode import Observation, summarise

FIXTURE = Path(__file__).resolve().parents[1] / "data/fixtures/doubled-hour"
STRATEGY = "random@1"


def request(observation: Observation, seed: int) -> float:
    """Request a random power that may exceed the limits."""
    return Random(seed).uniform(-5.0, 5.0)


def interrupted(observation: Observation, seed: int) -> float:
    """Stop before the fifth tick, like a process that is ended."""
    if observation.tick == 4:
        raise KeyboardInterrupt
    return request(observation, seed)


def main(path: Path) -> None:
    """Write the episode to a new file and compare it with the stored one."""
    scenario = load_scenario(FIXTURE / "scenario.json")
    try:
        run_case(scenario, interrupted, JsonlEpisodeLog(path), strategy=STRATEGY)
    except KeyboardInterrupt:
        print("Interrupted before tick 4")
    records = run_case(scenario, request, JsonlEpisodeLog(path), strategy=STRATEGY)
    for record in records:
        print(
            f"Tick {record.tick}  requested {record.requested_kw:5.2f} kW, "
            f"executed {record.executed_kw:5.2f} kW, stored {record.energy_after_kwh:.3f} kWh"
        )
    episode = replay(scenario, records)
    print(f"The replay ends at {episode.energy_kwh:.3f} kWh as recorded")
    print("Metrics of the episode, which a random policy produced")
    for name, value in summarise(records).metrics().items():
        print(f"  {name:37}{'undefined' if value is None else f'{value:.4f}'}")
    stored = FIXTURE / "episodes.jsonl"
    if path.resolve() != stored and path.read_bytes() != stored.read_bytes():
        raise SystemExit("the episode differs from the stored one")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        main(Path(sys.argv[1]))
    else:
        with tempfile.TemporaryDirectory() as folder:
            main(Path(folder) / "episodes.jsonl")
