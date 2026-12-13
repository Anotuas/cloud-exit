"""Find which local light or outlet can take the place of a cloud one."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
import re
from typing import Any

from .engine import End, Reach, Snapshot
from .plan import Planner

# Locks, alarms and heating are left out on purpose: a mistake costs too much.
ROLES = {"light", "plug"}
ABILITIES = ("brightness", "color_temp", "color", "effect")


def eligible(snapshot: Snapshot, knowledge: Mapping[str, Any]) -> dict[str, End]:
    """Return the lights and outlets that can be exchanged, by registry id.

    The device decides: the switch of a camera or of an alarm is not an outlet.
    Neither is the one by which a router blocks a device, hence the sources.
    """
    planner = Planner(snapshot, knowledge)
    units = {unit.id: unit for unit in snapshot.units}
    return {
        end.id: end
        for end in snapshot.ends
        if (unit := units.get(end.unit))
        and end.source in unit.sources
        and planner.role(end.source.domain, unit) in ROLES
    }


def lost(cloud: End, local: End) -> list[str]:
    """Return what the cloud version can do and the local one cannot."""
    missing = cloud.abilities - local.abilities
    return [ability for ability in ABILITIES if ability in missing]


def find_pairs(snapshot: Snapshot, knowledge: Mapping[str, Any]) -> dict[str, Any]:
    """Return the cloud devices, with the local one that seems to be the same."""
    ends = eligible(snapshot, knowledge).values()
    clouds = [end for end in ends if end.source.reach is Reach.CLOUD]
    locals_ = [end for end in ends if end.source.reach is Reach.LOCAL]
    clouds = [c for c in clouds if any(c.domain == o.domain for o in locals_)]
    locals_ = [o for o in locals_ if any(c.domain == o.domain for c in clouds)]
    matches = _match(clouds, locals_)

    def describe(end: End) -> dict[str, Any]:
        info = snapshot.integrations.get(end.source.domain)
        return {
            "id": end.id,
            "domain": end.domain,
            "name": end.name,
            "area": end.area,
            "integration": info.name if info else end.source.domain,
        }

    def by_name(end: End) -> str:
        return end.name.casefold()

    return {
        "offers": [
            {**describe(end), "match": match, "why": why}
            for end in sorted(clouds, key=by_name)
            for match, why in (matches.get(end.id, (None, None)),)
        ],
        "targets": [describe(end) for end in sorted(locals_, key=by_name)],
    }


def _match(clouds: list[End], locals_: list[End]) -> dict[str, tuple[str, str]]:
    """Pair what is the same for sure, then what has the same name."""
    marks = _marks([*clouds, *locals_])
    found: dict[str, tuple[str, str]] = {}

    def same_device(cloud: End, local: End) -> bool:
        return cloud.unit == local.unit or bool(
            cloud.marks & local.marks & marks  # The same serial number, for example.
        )

    def same_name(cloud: End, local: End) -> bool:
        rooms = {cloud.area, local.area} - {None}
        return _plain(cloud.name) == _plain(local.name) and len(rooms) < 2

    def both(cloud: End, local: End) -> bool:
        return same_device(cloud, local) and same_name(cloud, local)

    rules: tuple[tuple[str, Callable[[End, End], bool]], ...] = (
        ("device", both),  # Tells the outlets of a power strip apart.
        ("device", same_device),
        ("name", same_name),
    )
    for why, rule in rules:
        taken = {match for match, _ in found.values()}
        near: dict[str, list[str]] = defaultdict(list)
        for cloud in clouds:
            for local in locals_:
                if (
                    cloud.id not in found
                    and local.id not in taken
                    and cloud.domain == local.domain
                    and rule(cloud, local)
                ):
                    near[cloud.id].append(local.id)
                    near[local.id].append(cloud.id)
        # Two possible answers are no answer: the user chooses.
        found |= {
            cloud.id: (near[cloud.id][0], why)
            for cloud in clouds
            if len(near[cloud.id]) == 1 and len(near[near[cloud.id][0]]) == 1
        }
    return found


def _marks(ends: Iterable[End]) -> set[str]:
    """Return the identifiers that designate one device, and not its hub."""
    holders: dict[tuple[Reach, str], set[str]] = defaultdict(set)
    for end in ends:
        for mark in end.marks:
            holders[end.source.reach, mark].add(end.unit)
    shared = {mark for (_, mark), units in holders.items() if len(units) > 1}
    return {mark for _, mark in holders} - shared


def _plain(name: str) -> str:
    """Return a name without its case and punctuation."""
    return " ".join(re.findall(r"\w+", name.casefold()))
