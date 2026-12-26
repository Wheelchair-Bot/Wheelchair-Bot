"""Shared simulation geometry, in meters. No electrical specifications."""

from __future__ import annotations

import json
from dataclasses import dataclass
from importlib.resources import files


@dataclass(frozen=True)
class Footprint:
    """A rectangular simulation envelope, optionally from a published size."""

    name: str
    width: float
    length: float
    wheel: float | None
    source: str | None

    def __post_init__(self) -> None:
        if not (0.4 <= self.width <= 1.2 and 0.6 <= self.length <= 1.8):
            raise ValueError("Dimensions outside simulation bounds")


def load_profiles() -> dict[str, Footprint]:
    """Expand grouped examples without inferring a physical controller."""
    rows = json.loads(files(__package__).joinpath("profiles.json").read_text(encoding="utf-8"))
    profiles = {}
    for row in rows:
        for name in row.get("models", [row["name"]]):
            key = name if "models" in row else row["id"]
            if key in profiles:
                raise ValueError(f"Duplicate profile {key}")
            profiles[key] = Footprint(
                name, row["width"], row["length"], row.get("wheel"), row.get("source")
            )
    return profiles


PROFILES = load_profiles()
