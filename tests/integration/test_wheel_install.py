"""The package must work as a wheel, without the source folder."""

import os
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def run(*command: str | Path, cwd: Path) -> str:
    """Run a command outside the current environment and return its output."""
    env = {k: v for k, v in os.environ.items() if k not in {"VIRTUAL_ENV", "PYTHONPATH"}}
    result = subprocess.run(
        [str(part) for part in command],
        cwd=cwd, env=env, capture_output=True, text=True, check=False, timeout=180,
    )  # fmt: skip
    if result.returncode:
        raise AssertionError(f"{command} failed\n{result.stdout}\n{result.stderr}")
    return result.stdout.strip()


class WheelInstallTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        uv = shutil.which("uv")
        assert uv, "uv is required to build the wheel"
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.folder = Path(folder.name).resolve()
        run(uv, "build", "--wheel", "--no-sources", "--out-dir", cls.folder, ROOT, cwd=cls.folder)
        (cls.wheel,) = cls.folder.glob("digitaltwinrl-*.whl")
        venv = cls.folder / "venv"
        run(uv, "venv", "--no-project", "--python", "3.12", venv, cwd=cls.folder)
        cls.python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        run(
            uv, "pip", "install", "--no-cache", "--no-index", "--python", cls.python, cls.wheel,
            cwd=cls.folder,
        )  # fmt: skip

    def test_wheel_install_smoke(self) -> None:
        location = run(
            self.python, "-c", "import digitaltwinrl; print(digitaltwinrl.__file__)", cwd=ROOT
        )
        self.assertTrue(Path(location).resolve().is_relative_to(self.folder / "venv"))
        output = run(self.python, ROOT / "examples/plant_demo.py", cwd=self.folder)
        self.assertIn("3.94737 kWh", output)

    def test_other_tests_pass_against_the_wheel(self) -> None:
        for name in ("unit", "contracts"):
            with self.subTest(name):
                run(
                    self.python, "-m", "unittest", "discover", "-s", f"tests/{name}", "-t", "tests",
                    cwd=ROOT,
                )  # fmt: skip

    def test_wheel_contains_only_the_package(self) -> None:
        names = zipfile.ZipFile(self.wheel).namelist()
        source = ROOT / "src"
        expected = {
            path.relative_to(source).as_posix()
            for path in (source / "digitaltwinrl").rglob("*")
            if path.is_file() and "__pycache__" not in path.parts
        }
        content = {name for name in names if ".dist-info/" not in name and not name.endswith("/")}
        self.assertEqual(content, expected)
        self.assertIn("digitaltwinrl/py.typed", content)
        self.assertFalse([name for name in names if "double" in name or "test" in name])


if __name__ == "__main__":
    unittest.main()
