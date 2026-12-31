"""Every layer must import only what its boundary allows."""

import ast
import sys
import unittest
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "digitaltwinrl"
NAME = PACKAGE.name

# The domain gets a list of permitted modules, because the standard library contains
# network clients and user interfaces as well.
DOMAIN_LIBRARY = {
    "__future__", "abc", "collections", "dataclasses", "datetime", "decimal", "enum",
    "functools", "itertools", "math", "typing",
}  # fmt: skip
LAYERS = {
    "domain": {"domain"},
    "ports": {"domain", "ports"},
    "application": {"domain", "ports", "application"},
    "adapters": {"domain", "ports", "adapters"},
    "bootstrap": {"domain", "ports", "application", "adapters", "bootstrap"},
}
# Only adapters may use third-party packages. Such a package is added here and to pyproject.toml.
THIRD_PARTY = {"gymnasium", "numpy", "pyomo"}


def imported_modules(source: str, package: tuple[str, ...]) -> set[str]:
    """Return the full names of all imported modules. `package` contains the file."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = package[: len(package) - node.level + 1] if node.level else ()
            module = ".".join((*base, *([node.module] if node.module else [])))
            # `from digitaltwinrl import adapters` names the layer only in the alias.
            found |= (
                {f"{module}.{alias.name}" for alias in node.names} if (module == NAME) else {module}
            )
    return found


def violations(layer: str, source: str, package: tuple[str, ...]) -> set[str]:
    """Return the imports that the layer does not permit."""
    wrong = set()
    for module in imported_modules(source, package):
        top, _, rest = module.partition(".")
        if top == NAME:
            allowed = rest.partition(".")[0] in LAYERS[layer]
        elif layer == "domain":
            allowed = top in DOMAIN_LIBRARY
        else:
            allowed = top in sys.stdlib_module_names or (
                layer in {"adapters", "bootstrap"} and top in THIRD_PARTY
            )
        if not allowed:
            wrong.add(module)
    return wrong


class ImportBoundaryTest(unittest.TestCase):
    def test_every_folder_is_a_known_layer(self) -> None:
        folders = {path.parent.relative_to(PACKAGE).parts[0] for path in PACKAGE.glob("*/*.py")}
        self.assertLessEqual({"domain", "ports", "bootstrap"}, folders)
        self.assertLessEqual(folders, LAYERS.keys())
        self.assertEqual([path.name for path in PACKAGE.glob("*.py")], ["__init__.py"])

    def test_domain_import_boundaries(self) -> None:
        for path in sorted(PACKAGE.glob("*/**/*.py")):
            parts = path.relative_to(PACKAGE.parent).parts[:-1]
            with self.subTest(file=path.relative_to(PACKAGE).as_posix()):
                source = path.read_text(encoding="utf-8")
                self.assertEqual(violations(parts[1], source, parts), set())

    def test_forbidden_imports_are_detected(self) -> None:
        plant = (NAME, "domain", "plant")
        for source in (
            "import torch.nn",
            "import socket",
            "from urllib.request import urlopen",
            "import tkinter",
            "import bb_bench",
            f"from {NAME} import adapters",
            f"from {NAME}.ports import Runner",
            "from ...bootstrap import create_plant",
            "def late():\n    import requests",
        ):
            with self.subTest(source=source):
                self.assertEqual(len(violations("domain", source, plant)), 1)

    def test_permitted_imports_are_accepted(self) -> None:
        plant = (NAME, "domain", "plant")
        source = f"import math\nfrom .battery import Plant\nfrom {NAME}.domain import plant\n"
        self.assertEqual(violations("domain", source, plant), set())


if __name__ == "__main__":
    unittest.main()
