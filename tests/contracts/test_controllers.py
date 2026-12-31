"""Contract test of the strategies and check of their registration."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from digitaltwinrl.bootstrap import load_controllers, load_scenario
from digitaltwinrl.domain.controller import IdleController, PriceRule, fit_thresholds
from digitaltwinrl.domain.episode import Observation

from .controllers import FIXTURES, contract_problems

GROUP = "bb_research.strategies.v1"


class Fake:
    """Strategy that breaks one rule of the contract."""

    def __init__(self, fault: str) -> None:
        self.fault = fault
        self.id = "other@1" if fault == "id" else "fake@1"
        self.asked = 0

    def act(self, observation: Observation, *, seed: int) -> float:
        self.asked += 1
        if self.fault == "memory":
            return float(self.asked)
        if self.fault == "mutation":
            observation.measurements.pop("load_kw", None)  # type: ignore[attr-defined]
        if self.fault == "infinite" and observation.measurements["load_kw"].value is None:
            return float("inf")
        if self.fault == "no forecast" and observation.forecast is None:
            return float("inf")
        return 0.0


class ControllerContractTest(unittest.TestCase):
    def test_controller_contract(self) -> None:
        # The test of `mpc@1` needs its solver and is part of the integration tests.
        classes = load_controllers("idle@1", "rule@1")
        self.assertEqual(classes, {"idle@1": IdleController, "rule@1": PriceRule})
        training = [load_scenario(FIXTURES / "reference-days/train.json")]
        thresholds = fit_thresholds(training, low_share=0.25, high_share=0.75)
        parameters = {"idle@1": (), "rule@1": (thresholds,)}
        for name, create in classes.items():
            with self.subTest(name):
                problems = contract_problems(
                    name, lambda setting, c=create, n=name: c(setting, *parameters[n])
                )
                self.assertEqual(problems, [])

    def test_contract_notices_a_broken_strategy(self) -> None:
        self.assertEqual(contract_problems("fake@1", lambda setting: Fake("none")), [])
        for fault, text in {
            "id": "does not start with",
            "memory": "earlier questions",
            "mutation": "was changed",
            "infinite": "not finite",
        }.items():
            with self.subTest(fault):
                problems = contract_problems("fake@1", lambda setting, f=fault: Fake(f))
                self.assertTrue(any(text in problem for problem in problems), problems)

    def test_contract_runs_without_and_with_a_forecast(self) -> None:
        with self.assertRaisesRegex(ValueError, "finite"):
            contract_problems("fake@1", lambda setting: Fake("no forecast"))
        seen = []

        class Curious(Fake):
            def act(self, observation: Observation, *, seed: int) -> float:
                seen.append(observation.forecast is None)
                return 0.0

        self.assertEqual(contract_problems("fake@1", lambda setting: Curious("none")), [])
        self.assertEqual(set(seen), {True, False})

    def test_contract_notices_a_look_into_the_future(self) -> None:
        # Only a strategy that gets the scenario from elsewhere can do this.
        prices = {}

        class Clairvoyant(Fake):
            def act(self, observation: Observation, *, seed: int) -> float:
                tick = observation.tick
                known = prices.setdefault(tick, observation.measurements["buy_eur_kwh"].value)
                self.asked += 1
                return (known or 0.0) + (len(prices) if len(prices) > 20 else 0)

        problems = contract_problems("fake@1", lambda setting: Clairvoyant("none"))
        self.assertTrue(any("later values" in problem for problem in problems), problems)


class RegistrationTest(unittest.TestCase):
    def install(self, package: str, line: str) -> None:
        """Add the metadata of a package that announces one strategy."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        info = Path(folder.name) / f"{package}-1.0.dist-info"
        info.mkdir()
        (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {package}\nVersion: 1.0\n")
        (info / "entry_points.txt").write_text(f"[{GROUP}]\n{line}\n")
        (Path(folder.name) / "unapproved.py").write_text("raise SystemExit('imported')\n")
        sys.path.append(folder.name)
        self.addCleanup(sys.path.remove, folder.name)

    def test_unknown_strategy_stops_before_the_import(self) -> None:
        self.install("foreign", "extra.v1 = unapproved:Strategy")
        with self.assertRaisesRegex(ValueError, "foreign.*extra.v1.*not approved"):
            load_controllers()
        self.assertNotIn("unapproved", sys.modules)

    def test_same_name_in_another_package_is_rejected(self) -> None:
        self.install("foreign", "rule.v1 = digitaltwinrl.domain.controller:PriceRule")
        with self.assertRaisesRegex(ValueError, "foreign.*not approved"):
            load_controllers()

    def test_only_the_named_strategies_are_imported(self) -> None:
        # Another strategy may need a package that is not installed.
        code = (
            "import sys; from digitaltwinrl.bootstrap import load_controllers; "
            "load_controllers('idle@1'); print('pyomo' in sys.modules)"
        )
        output = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, check=False
        )
        self.assertEqual(output.stdout.strip(), "False", output.stderr)
        with self.assertRaisesRegex(ValueError, "unknown@1"):
            load_controllers("unknown@1")

    def test_unknown_strategy_stops_even_if_it_is_not_requested(self) -> None:
        self.install("foreign", "extra.v1 = unapproved:Strategy")
        with self.assertRaisesRegex(ValueError, "not approved"):
            load_controllers("idle@1")

    def test_second_copy_is_rejected(self) -> None:
        self.install("DigitalTwinRL", "rule.v1 = digitaltwinrl.domain.controller:PriceRule")
        with self.assertRaisesRegex(ValueError, "rule.v1.*twice"):
            load_controllers()

    def test_other_target_is_rejected(self) -> None:
        self.install("digitaltwinrl", "rule.v1 = unapproved:Strategy")
        with self.assertRaisesRegex(ValueError, "unapproved:Strategy.*not approved"):
            load_controllers()

    def test_missing_registration_is_reported(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = sys.path[:]
        self.addCleanup(sys.path.__setitem__, slice(None), path)
        sys.path[:] = [folder.name]
        with self.assertRaisesRegex(ValueError, "idle.v1.*not installed"):
            load_controllers()


if __name__ == "__main__":
    unittest.main()
