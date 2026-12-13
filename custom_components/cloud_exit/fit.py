"""Tell whether a local way suits the exact model of a device.

Nothing here depends on Home Assistant. The lists come from the knowledge base,
each with the page that published it. A model is only ruled out when that page
says so: a model that is not listed is "unknown", not "no".
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
import re
from typing import Any, Literal

from .engine import Model, Unit

State = Literal["yes", "no", "firmware", "unknown"]


@dataclass(frozen=True, slots=True)
class Fit:
    """What is known about a model and a local way."""

    state: State
    model: str | None = None
    version: str | None = None  # The firmware of the device, if it matters.
    wanted: str | None = None  # The first firmware that works.


def plain(text: str) -> str:
    """Ignore what brands write in several ways: case, spaces and dashes."""
    return re.sub(r"[^a-z0-9+]", "", text.casefold())


def matches(pattern: str, model: Model) -> bool:
    """Compare a model with one of a list, where "*" ends the start of a name."""
    wanted = plain(pattern)
    names = {name for text in (model.name, model.id) if text for name in _names(text)}
    if pattern.endswith("*"):
        return any(name.startswith(wanted) for name in names)
    return wanted in names


def _names(text: str) -> set[str]:
    """Return a model with and without what it is: "RAC_056905_WW (AC)"."""
    return {plain(text), plain(re.sub(r"\s*\([^()]*\)\s*$", "", text))}


def version(text: str | None) -> tuple[int, ...] | None:
    """Read a firmware such as "1.28.0" or "1_28_0". Others cannot be compared."""
    if not re.fullmatch(r"v?\d+([._]\d+)+", (text or "").strip()):
        return None
    return tuple(int(part) for part in re.findall(r"\d+", text or ""))


def _judge(fits: Mapping[str, Any], model: Model) -> Fit | None:
    """Look for a model in the lists of a local way."""
    for pattern, wanted in fits.get("firmware", {}).items():
        if matches(pattern, model):
            current = version(model.version)
            if current and current >= (version(wanted) or ()):
                return Fit("yes", model.label, model.version)
            return Fit(
                "firmware", model.label, model.version if current else None, wanted
            )
    for state in ("no", "yes"):
        if any(matches(pattern, model) for pattern in fits.get(state, ())):
            return Fit(state, model.label)
    return None


def fit(fits: Mapping[str, Any] | None, unit: Unit) -> Fit:
    """Return what is known about a device, or else about what connects it.

    The tank of a heat pump has no model of its own, but its adapter has one.
    """
    for models in (unit.models, unit.through):
        if fits:
            found = [verdict for m in models if (verdict := _judge(fits, m))]
            for state in ("yes", "firmware", "no"):
                for verdict in found:
                    if verdict.state == state:
                        return verdict
    names = _labels(unit.models) or _labels(unit.through)
    return Fit("unknown", ", ".join(names) or None)


def _labels(models: Iterable[Model]) -> list[str]:
    """Return the names to show, without doubles."""
    return list(dict.fromkeys(m.label for m in models if m.label))


def role_of(models: Mapping[str, Iterable[str]], role: str, unit: Unit) -> str:
    """Correct what the entities say about a device, when its model says better.

    A heat pump that also cools looks like an air conditioner.
    """
    if role not in models:
        return role
    for found in (unit.models, unit.through):
        for better, patterns in models.items():
            if any(matches(p, model) for p in patterns for model in found):
                return better
    return role
