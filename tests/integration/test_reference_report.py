"""The stored report has to follow from its command."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from reference_report import measure, render  # noqa: E402

REPORT = ROOT / "reports/reference-controllers.md"


class ReferenceReportTest(unittest.TestCase):
    def setUp(self) -> None:
        self.stored = json.loads(REPORT.with_suffix(".json").read_text(encoding="utf-8"))

    def test_text_follows_from_the_result_file(self) -> None:
        self.assertEqual(REPORT.read_text(encoding="utf-8"), render(self.stored))

    def test_command_gives_the_stored_values(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            again = measure(Path(name))
        self.assertEqual(flat(again).keys(), flat(self.stored).keys())
        for name, value in flat(again).items():
            with self.subTest(name):
                stored = flat(self.stored)[name]
                if isinstance(value, float):
                    self.assertAlmostEqual(value, stored, places=5)
                else:
                    self.assertEqual(value, stored)

    def test_oracle_has_its_own_section(self) -> None:
        ranked, bound = render(self.stored).split("\n## Oracle\n")
        self.assertNotIn("oracle@", ranked)
        self.assertIn(self.stored["oracle"]["id"], bound)
        self.assertEqual(list(self.stored["strategies"]), ["D0", "D1", "D2"])
        self.assertEqual(self.stored["regret_eur"].keys(), self.stored["strategies"].keys())
        self.assertGreater(min(self.stored["regret_eur"].values()), 0.0)


def flat(value: dict, prefix: str = "") -> dict[str, object]:
    """Return the nested values under joined names."""
    result: dict[str, object] = {}
    for name, entry in value.items():
        if isinstance(entry, dict):
            result |= flat(entry, f"{prefix}{name}.")
        else:
            result[prefix + name] = entry
    return result


if __name__ == "__main__":
    unittest.main()
