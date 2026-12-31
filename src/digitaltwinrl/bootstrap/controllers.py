"""Loading of the approved strategies, which are checked before anything is imported."""

import re
import sys
from collections import Counter
from collections.abc import Callable
from importlib.metadata import distributions

from ..domain.controller import Controller

GROUP = "bb_research.strategies.v1"
PACKAGE = "digitaltwinrl"
# A new version of a strategy gets a new entry. An existing one never changes its meaning.
APPROVED = {
    "idle@1": ("idle.v1", "digitaltwinrl.domain.controller:IdleController"),
    "rule@1": ("rule.v1", "digitaltwinrl.domain.controller:PriceRule"),
    "mpc@1": ("mpc.v1", "digitaltwinrl.adapters.highs:MpcController"),
}


def load_controllers(*names: str) -> dict[str, Callable[..., Controller]]:
    """Return approved strategies by name and version. No object is created.

    The announcements of all strategies are checked. Only the named ones are imported, because
    another one may need an optional package. Without a name, all of them are imported.

    The version of the package is not compared, because this list belongs to the same
    package as the strategies.

    Raises:
        ValueError: If a name is unknown, if an installed package announces a strategy that is
            not approved, or if an approved one is missing or appears twice. Nothing was
            imported in this case.
    """
    if unknown := sorted(set(names) - APPROVED.keys()):
        raise ValueError(f"unknown strategies: {unknown}")
    # `entry_points()` would hide a second copy of a package, so each package is read.
    installed = [
        ((_normalized(package.name), entry.name, entry.value), entry)
        for package in distributions(path=list(dict.fromkeys(sys.path)))
        for entry in package.entry_points
        if entry.group == GROUP
    ]
    expected = {(PACKAGE, *entry): name for name, entry in APPROVED.items()}
    counts = Counter(key for key, _ in installed)
    problems = [
        f"{package} announces {name} for {target}, which is not approved"
        for package, name, target in counts.keys() - expected.keys()
    ]
    problems += [f"{key[1]} is not installed" for key in expected.keys() - counts.keys()]
    problems += [f"{key[1]} is installed twice" for key, count in counts.items() if count > 1]
    if problems:
        raise ValueError(f"strategies were not loaded: {'; '.join(sorted(problems))}")
    entries = dict(installed)
    return {
        name: entries[key].load() for key, name in expected.items() if not names or name in names
    }


def _normalized(name: str) -> str:
    """Return the name of a package in the form that PyPA defines for comparisons."""
    return re.sub(r"[-_.]+", "-", name).lower()
