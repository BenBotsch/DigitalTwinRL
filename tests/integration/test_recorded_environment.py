"""The recorded episode and the Gymnasium environment must describe the same steps."""

import tempfile
import unittest
from pathlib import Path

import numpy as np

from digitaltwinrl.adapters.gymnasium import BatteryEnv
from digitaltwinrl.adapters.jsonl import JsonlEpisodeLog
from digitaltwinrl.adapters.synthetic import SyntheticForecast
from digitaltwinrl.application import run_case, with_forecasts
from digitaltwinrl.bootstrap import load_scenario
from digitaltwinrl.domain.controller import IdleController
from digitaltwinrl.domain.episode import MEASUREMENTS, Observation

FIXTURE = Path(__file__).resolve().parents[2] / "data/fixtures/doubled-hour"
# Exact in 32 bits, so that the scaled action equals the request of the strategy.
ACTIONS = (-1.0, 0.5, 1.0, -0.25, 0.0, 0.75, 1.0, -1.0)


class FixedController(IdleController):
    id = "fixed@1"

    def act(self, observation: Observation, *, seed: int) -> float:
        return ACTIONS[observation.tick] * 4


class RecordedEnvironmentTest(unittest.TestCase):
    def test_environment_gives_the_recorded_steps(self) -> None:
        plain = load_scenario(FIXTURE / "scenario.json")
        port = SyntheticForecast(plain, error=0.2, horizon_steps=4)
        scenario = with_forecasts(plain, port)
        with tempfile.TemporaryDirectory() as folder:
            records = run_case(
                scenario,
                FixedController,
                JsonlEpisodeLog(Path(folder) / "episodes.jsonl"),
            )
        env = BatteryEnv(scenario.limits, scenario.costs, scenario.spec)
        for _ in range(2):
            seen, _info = env.reset(seed=scenario.scenario_seed)
            for record in records:
                self.assertEqual(seen["energy_kwh"][0], record.observation.energy_kwh)
                vintage = record.observation.forecast
                assert vintage is not None
                window = vintage.window(record.observation.time_utc)
                for row, name in enumerate(MEASUREMENTS):
                    given = np.where(seen["forecast_mask"][row], seen["forecast"][row], None)
                    self.assertEqual(tuple(given), window[name])
                action = np.array([ACTIONS[record.tick]], dtype=np.float32)
                seen, reward, terminated, truncated, info = env.step(action)
                self.assertEqual(reward, record.reward_eur)
                self.assertEqual(info["requested_kw"], record.requested_kw)
                self.assertEqual(info["executed_kw"], record.executed_kw)
                self.assertEqual(info["grid_kw"], record.grid_kw)
            self.assertEqual((terminated, truncated), (True, False))


if __name__ == "__main__":
    unittest.main()
