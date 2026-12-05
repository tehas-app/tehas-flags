"""The registry's shape: what a generated features module holds."""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal, Mapping

State = Literal["building", "shipped", "retiring", "retired"]


@dataclass(frozen=True)
class Declared:
    """One feature of a repository's .tehas/features.toml."""

    name: str
    state: State
    default: bool = False
    removal: str | None = None


@dataclass(frozen=True)
class Registry:
    """A repository's features, and the flags it removed with the release of each."""

    features: tuple[Declared, ...]
    removed: Mapping[str, str]

    @staticmethod
    def from_json(obj) -> "Registry":
        return Registry(
            features=tuple(Declared(f["name"], f["state"], f.get("default", False), f.get("removal"))
                           for f in obj["features"]),
            removed=MappingProxyType(dict(obj["removed"])),
        )
