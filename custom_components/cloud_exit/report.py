"""Build the report that the panel, the sensors and the diagnostics share."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Mapping
from typing import Any

from .engine import (
    AutomationInfo,
    IntegrationInfo,
    Reach,
    Snapshot,
    Source,
    Unit,
    cloud_domains,
    compute_score,
    unit_reach,
)
from .pairs import find_pairs
from .plan import build_plan


def _matches(shutdown: Mapping[str, Any], unit: Unit) -> bool:
    """Check a unit against a shutdown notice."""
    if not {s.domain for s in unit.sources} & set(shutdown["integrations"]):
        return False
    rule = shutdown.get("match", {})
    if makers := rule.get("manufacturer"):
        maker = (unit.manufacturer or "").lower()
        if not any(item in maker for item in makers):
            return False
    if models := rule.get("model_or_name"):
        text = f"{unit.model or ''} {unit.name}".lower()
        if not any(item in text for item in models):
            return False
    return True


def _source_name(
    source: Source, snapshot: Snapshot, knowledge: Mapping[str, Any]
) -> str:
    """Return the name of a source, and of what carries it."""
    names = [
        info.name if (info := snapshot.integrations.get(domain)) else domain
        for domain in (source.domain, source.through)
        if domain
    ]
    # The names from the knowledge base already say which software it is.
    if len(names) == 1 or "name" in knowledge["integrations"].get(source.domain, {}):
        return names[0]
    return f"{names[0]} ({names[1]})"


def _automation_status(automation: AutomationInfo) -> tuple[str, list[str]]:
    """Return the status of an automation and the integrations behind it."""

    def domains(sources: Iterable[Source], reach: Reach) -> list[str]:
        return sorted({s.domain for s in sources if s.reach is reach})

    if found := domains(automation.direct, Reach.CLOUD):
        return "cloud", found
    if found := domains(automation.indirect, Reach.CLOUD):
        return "maybe", found
    if found := domains(automation.direct, Reach.ONLINE):
        return "online", found
    return "local", []


def build_report(
    snapshot: Snapshot,
    knowledge: Mapping[str, Any],
    today: str,
    keep: Collection[str] = (),
) -> dict[str, Any]:
    """Build the report shown in the panel.

    `keep` holds the steps of the plan that the user does not want to take.
    """
    reaches = {unit.id: unit_reach(unit) for unit in snapshot.units}
    counts = Counter(reaches.values())
    local, cloud = counts[Reach.LOCAL], counts[Reach.CLOUD]
    score = compute_score(local, cloud)

    devices_by_domain: dict[str, int] = defaultdict(int)
    for unit in snapshot.units:
        if reaches[unit.id] is Reach.CLOUD:
            for domain in cloud_domains(unit):
                devices_by_domain[domain] += 1

    automations = []
    automations_by_domain: dict[str, int] = defaultdict(int)
    for automation in snapshot.automations:
        status, causes = _automation_status(automation)
        automations.append(
            {
                "entity_id": automation.entity_id,
                "name": automation.name,
                "status": status,
                "causes": causes,
            }
        )
        if status == "cloud":
            for domain in causes:
                automations_by_domain[domain] += 1
    order = {"cloud": 0, "maybe": 1, "online": 2, "local": 3}
    automations.sort(key=lambda a: (order[a["status"]], a["name"].casefold()))

    plan = build_plan(snapshot, knowledge, keep)
    step_of = plan.pop("step_of")
    offered: dict[str, set[str]] = defaultdict(set)
    for step in (*plan["steps"], *plan["kept"]):
        offered[step["domain"]] |= {
            route["id"] for route in (step["route"], *step["options"])
        }

    integrations = []
    for domain in devices_by_domain.keys() | automations_by_domain.keys():
        info = snapshot.integrations.get(domain) or IntegrationInfo(domain, domain)
        integrations.append(
            {
                "domain": domain,
                "name": info.name,
                "custom": info.custom,
                "devices": devices_by_domain.get(domain, 0),
                "automations": automations_by_domain.get(domain, 0),
                "alternatives": sorted(offered[domain]),
            }
        )
    integrations.sort(
        key=lambda i: (-i["devices"] - i["automations"], i["name"].casefold())
    )

    shutdowns = []
    for notice in knowledge["shutdowns"]:
        if matched := sum(_matches(notice, unit) for unit in snapshot.units):
            shutdowns.append(
                {
                    "id": notice["id"],
                    "date": notice["date"],
                    "past": notice["date"] < today,
                    "devices": matched,
                    "title": notice["title"],
                    "text": notice["text"],
                    "source": notice["source"],
                }
            )
    shutdowns.sort(key=lambda s: (s["past"], s["date"]))

    shown = {Reach.LOCAL, Reach.CLOUD, Reach.UNKNOWN}
    paths = Counter(
        (source.domain, source.through or "", reaches[unit.id].value)
        for unit in snapshot.units
        for source in unit.sources
        if source.reach is reaches[unit.id]
    )
    silent = Counter(
        (source.domain, source.through or "", reaches[unit.id].value)
        for unit in snapshot.units
        for source in unit.sources
        if unit.silent and source.reach is reaches[unit.id]
    )
    return {
        "score": score,
        "counts": {
            "local": local,
            "cloud": cloud,
            "unknown": counts[Reach.UNKNOWN],
            "silent": sum(u.silent for u in snapshot.units if reaches[u.id] in shown),
            "automations": len(automations),
            "automations_cloud": sum(a["status"] == "cloud" for a in automations),
        },
        "devices": [
            {
                "name": unit.name,
                "area": unit.area,
                "reach": reaches[unit.id].value,
                "silent": unit.silent,
                "step": step_of.get(unit.id),
                "via": sorted(
                    {
                        _source_name(source, snapshot, knowledge)
                        for source in unit.sources
                        if source.reach is reaches[unit.id]
                    }
                ),
            }
            for unit in sorted(snapshot.units, key=lambda u: u.name.casefold())
            if reaches[unit.id] in shown
        ],
        "plan": plan,
        "swap": find_pairs(snapshot, knowledge),
        "integrations": integrations,
        "automations": automations,
        "shutdowns": shutdowns,
        "online": sorted(
            (
                snapshot.integrations[d].name
                for d in snapshot.online
                if d in snapshot.integrations
            ),
            key=str.casefold,
        ),
        "paths": [
            {
                "domain": path[0],
                "through": path[1],
                "reach": path[2],
                "devices": devices,
                "silent": silent[path],
            }
            for path, devices in sorted(paths.items())
        ],
        "knowledge_updated": knowledge["updated"],
    }
