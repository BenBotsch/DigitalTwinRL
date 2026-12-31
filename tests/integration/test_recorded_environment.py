"""The recorded episode and the Gymnasium environment must describe the same steps."""

import tempfile
import unittest
from pathlib import Path

import numpy as np

from digitaltwinrl.adapters.gymnasium import BatteryEnv
from digitaltwinrl.adapters.jsonl import JsonlEpisodeLog
from digitaltwinrl.application import run_case
from digitaltwinrl.bootstrap import load_scenario

FIXTURE = Path(__file__).resolve().parents[2] / "data/fixtures/doubled-hour"
# Exact in 32 bits, so that the scaled action equals the request of the policy.
ACTIONS = (-1.0, 0.5, 1.0, -0.25, 0.0, 0.75, 1.0, -1.0)


class RecordedEnvironmentTest(unittest.TestCase):
    def test_environment_gives_the_recorded_steps(self) -> None:
        scenario = load_scenario(FIXTURE / "scenario.json")
        with tempfile.TemporaryDirectory() as folder:
            records = run_case(
                scenario,
                lambda seen, seed: ACTIONS[seen.tick] * 4,
                JsonlEpisodeLog(Path(folder) / "episodes.jsonl"),
                strategy="fixed@1",
            )
        env = BatteryEnv(scenario.limits, scenario.costs, scenario.spec)
        for _ in range(2):
            seen, _info = env.reset(seed=scenario.scenario_seed)
            for record in records:
                self.assertEqual(seen["energy_kwh"][0], record.observation.energy_kwh)
                action = np.array([ACTIONS[record.tick]], dtype=np.float32)
                seen, reward, terminated, truncated, info = env.step(action)
                self.assertEqual(reward, record.reward_eur)
                self.assertEqual(info["requested_kw"], record.requested_kw)
                self.assertEqual(info["executed_kw"], record.executed_kw)
                self.assertEqual(info["grid_kw"], record.grid_kw)
            self.assertEqual((terminated, truncated), (True, False))


if __name__ == "__main__":
    unittest.main()
