import json
from typing import Any


def parse_object(text: str | bytes) -> dict[str, Any]:
    """Parse one JSON object.

    Python accepts NaN and keeps the last of several equal names. Both would hide an error.

    Raises:
        ValueError: If the text is no JSON object or contains NaN or a repeated name.
    """
    value = json.loads(text, object_pairs_hook=_unique, parse_constant=_reject)
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    return value


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError(f"repeated name in {[name for name, _ in pairs]}")
    return result


def _reject(name: str) -> None:
    raise ValueError(f"{name} is not a JSON number")
