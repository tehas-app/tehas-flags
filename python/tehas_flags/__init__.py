"""Feature flags for tehas programs (tehas-standard v3, contracts C11).

A repository records its features in .tehas/features.toml and generates
its registry from it (python3 -m tehas_flags generate). A program parses
its own settings and hands its [flags] setting, with that registry, to
Flags.from_setting; this package reads no file at run time.
"""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Literal, Mapping

from tehas_flags._model import Declared, Registry, State

__all__ = ["Build", "Declared", "Flags", "MalformedFlags", "Registry", "SetFlag", "State"]


Build = Literal["release", "test"]
"""A test build (debug or lab) may turn a building feature on; a release never."""


class MalformedFlags(ValueError):
    """The [flags] setting is malformed: the shell prints it and exits 78."""


@dataclass(frozen=True)
class SetFlag:
    name: str
    state: State
    value: bool


class Flags:
    """The flags a program runs with. Build it with Flags.from_setting."""

    __slots__ = ("_values", "_set")

    def __init__(self, values: Mapping[str, bool], set_: tuple[SetFlag, ...]):
        self._values = MappingProxyType(dict(values))
        self._set = set_

    @staticmethod
    def from_setting(setting: Any, registry: Registry, build: Build = "release") -> tuple["Flags", list[str]]:
        """Builds the flags from a program's [flags] setting.

        `setting` is the parsed [flags] value, None when absent. Returns the
        flags and the warnings, which go to stderr after "<program>: ".
        Raises MalformedFlags when a value is not a boolean or the setting
        is not a table.
        """
        declared = {f.name: f for f in registry.features}
        values = {f.name: f.default for f in registry.features}
        if setting is None:
            setting = {}
        if not isinstance(setting, Mapping):
            raise MalformedFlags("malformed settings: flags must be a table")
        set_: list[SetFlag] = []
        warnings: list[str] = []
        for name in sorted(setting):
            value = setting[name]
            f = declared.get(name)
            if f is None:
                gone = f" (removed in {registry.removed[name]})" if name in registry.removed else ""
                warnings.append(f"warning: unknown flag {name}{gone}, ignored")
                continue
            if type(value) is not bool:
                raise MalformedFlags(f"malformed settings: flag {name} must be true or false")
            if f.state == "building" and value and build != "test":
                raise MalformedFlags(f"malformed settings: flag {name} is still being built; "
                                     "only a test build turns it on")
            if f.state == "retired":
                warnings.append(f"warning: flag {name} is retired and always "
                                f"{'true' if f.default else 'false'}; remove it from settings")
                value = f.default
            elif f.state == "retiring":
                warnings.append(f"warning: flag {name} is retiring and goes in {f.removal}; "
                                "remove it from settings")
            values[name] = value
            set_.append(SetFlag(name, f.state, value))
        return Flags(values, tuple(set_)), warnings

    def on(self, name: str) -> bool:
        """Whether a feature is on. A name not in the registry is a bug: KeyError."""
        if name not in self._values:
            raise KeyError(f"flag {name} is not in the registry")
        return self._values[name]

    def set(self) -> tuple[SetFlag, ...]:
        """The flags the setting set, in name order, with state and value: for doctor."""
        return self._set
