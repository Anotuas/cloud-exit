"""Compute the report from a snapshot of the installation.

Nothing here depends on Home Assistant, so the rules can be read and tested on
their own.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class Reach(StrEnum):
    """How Home Assistant reaches something."""

    LOCAL = "local"
    CLOUD = "cloud"
    UNKNOWN = "unknown"
    ONLINE = "online"  # An online service by nature: weather, streaming, cars.
    IGNORED = "ignored"  # Helpers and system parts, not a device in the home.


@dataclass(frozen=True, slots=True)
class IntegrationInfo:
    """An installed integration."""

    domain: str
    name: str
    custom: bool = False


@dataclass(frozen=True, slots=True)
class Source:
    """A config entry, or a YAML platform, that provides devices."""

    domain: str
    reach: Reach


@dataclass(frozen=True, slots=True)
class Unit:
    """A device in the home, or an entry that provides entities without one."""

    id: str
    name: str
    area: str | None
    sources: frozenset[Source]
    manufacturer: str | None = None
    model: str | None = None


@dataclass(frozen=True, slots=True)
class AutomationInfo:
    """An enabled automation and the sources it refers to."""

    entity_id: str
    name: str
    direct: frozenset[Source]
    indirect: frozenset[Source] = frozenset()


@dataclass(slots=True)
class Snapshot:
    """What was read from Home Assistant."""

    integrations: dict[str, IntegrationInfo]
    units: list[Unit]
    automations: list[AutomationInfo]
    online: set[str] = field(default_factory=set)
    capabilities: set[str] = field(default_factory=set)


def _is_online_by_nature(
    domain: str, manifest: Mapping[str, Any], knowledge: Mapping[str, Any]
) -> bool:
    """Tell an online service, such as a forecast, from a device in the home."""
    if domain in knowledge["online_by_nature"]:
        return True
    if domain in knowledge["integrations"]:
        return False  # We know a local alternative, so it is a device.
    # Home Assistant 2026 manifests start with their main category.
    category = (manifest.get("categories") or [""])[0]
    return bool(
        {category, category.partition(".")[0]} & set(knowledge["online_categories"])
    )


def classify(
    domain: str,
    manifest: Mapping[str, Any],
    knowledge: Mapping[str, Any],
    entry_data: Mapping[str, Any] | None = None,
) -> Reach:
    """Classify a config entry from its manifest and the knowledge base."""
    if domain in knowledge["ignored"]:
        return Reach.IGNORED
    if domain in knowledge["online_by_nature"]:
        return Reach.ONLINE

    # Integrations that offer both: the choice is in the entry itself.
    rule = knowledge["entry_rules"].get(domain)
    if rule and entry_data is not None:
        value = entry_data.get(rule["key"])
        matched = bool(value) if "present" in rule else value == rule["equals"]
        return Reach(rule["then"] if matched else rule["else"])

    reach = _declared_reach(manifest)
    match manifest.get("integration_type"):
        case "service":
            return Reach.ONLINE if reach is Reach.CLOUD else Reach.IGNORED
        case "system" | "helper" | "virtual" | "entity" | "hardware":
            return Reach.IGNORED
    if reach is Reach.CLOUD and _is_online_by_nature(domain, manifest, knowledge):
        return Reach.ONLINE
    return reach


def _declared_reach(manifest: Mapping[str, Any]) -> Reach:
    """Read what an integration says about itself."""
    iot_class = manifest.get("iot_class") or ""
    if iot_class.startswith("cloud"):
        return Reach.CLOUD
    # "assumed_state" is how infrared and radio remotes are declared: the order is
    # sent locally, only the answer is missing.
    if iot_class.startswith("local") or iot_class == "assumed_state":
        return Reach.LOCAL
    if iot_class == "calculated":
        return Reach.IGNORED
    # Custom integrations may leave iot_class out and still declare this one.
    connectivity = set(manifest.get("connectivity") or ())
    if connectivity == {"cloud"}:
        return Reach.CLOUD
    if connectivity and "cloud" not in connectivity:
        return Reach.LOCAL
    return Reach.UNKNOWN


def unit_reach(unit: Unit) -> Reach:
    """Return the best path to a unit: one local path is enough."""
    reaches = {source.reach for source in unit.sources}
    for reach in (Reach.LOCAL, Reach.CLOUD, Reach.UNKNOWN, Reach.ONLINE):
        if reach in reaches:
            return reach
    return Reach.IGNORED


def compute_score(local: int, cloud: int) -> int | None:
    """Share of devices that still answer offline, or None without devices.

    Rounded down so that 100 always means that nothing depends on the cloud.
    """
    if not (total := local + cloud):
        return None
    return local * 100 // total


def _cloud_domains(unit: Unit) -> set[str]:
    return {s.domain for s in unit.sources if s.reach is Reach.CLOUD}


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


def _action(item: Mapping[str, Any], installed: bool) -> dict[str, str] | None:
    """Return the Home Assistant page that takes the next step, if there is one."""
    domain, repository = item.get("domain"), item.get("repo")
    if domain and (item["type"] == "core" or installed):
        return {"type": "setup", "domain": domain}
    if repository and item["type"] == "hacs":
        return {"type": "install", "repository": repository}
    return None


def _alternatives(
    domain: str, snapshot: Snapshot, knowledge: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Return alternatives, the ones already at hand first, then the easiest."""
    result = []
    for key in knowledge["integrations"].get(domain, {}).get("alternatives", []):
        item = knowledge["alternatives"][key]
        missing = [n for n in item["needs"] if n not in snapshot.capabilities]
        installed = (
            item.get("domain") in snapshot.integrations and item["domain"] != domain
        )
        result.append(
            {
                "id": key,
                "name": item["name"],
                "type": item["type"],
                "url": item["url"],
                "effort": item["effort"],
                "setup": item["setup"],
                "limits": item["limits"],
                "installed": installed,
                "action": _action(item, installed),
                "missing": missing,
                "ready": [n for n in item["needs"] if n not in missing],
            }
        )
    result.sort(key=lambda a: (not a["installed"], a["effort"], len(a["missing"])))
    return result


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
    snapshot: Snapshot, knowledge: Mapping[str, Any], today: str
) -> dict[str, Any]:
    """Build the report shown in the panel."""
    reaches = {unit.id: unit_reach(unit) for unit in snapshot.units}
    counts = Counter(reaches.values())
    local, cloud = counts[Reach.LOCAL], counts[Reach.CLOUD]
    score = compute_score(local, cloud)

    devices_by_domain: dict[str, int] = defaultdict(int)
    for unit in snapshot.units:
        if reaches[unit.id] is Reach.CLOUD:
            for domain in _cloud_domains(unit):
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

    integrations = []
    for domain in devices_by_domain.keys() | automations_by_domain.keys():
        info = snapshot.integrations.get(domain) or IntegrationInfo(domain, domain)
        devices = devices_by_domain.get(domain, 0)
        gain = (compute_score(local + devices, cloud - devices) or 0) - (score or 0)
        integrations.append(
            {
                "domain": domain,
                "name": info.name,
                "custom": info.custom,
                "devices": devices,
                "automations": automations_by_domain.get(domain, 0),
                "gain": gain,
                "known": domain in knowledge["integrations"],
                "note": knowledge["integrations"].get(domain, {}).get("note"),
                "alternatives": _alternatives(domain, snapshot, knowledge),
            }
        )

    def priority(item: dict[str, Any]) -> tuple[Any, ...]:
        effort = min((a["effort"] for a in item["alternatives"]), default=9)
        impact = item["devices"] + 2 * item["automations"]
        return (effort == 9, -impact / min(effort, 4), item["name"].casefold())

    integrations.sort(key=priority)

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
    return {
        "score": score,
        "counts": {
            "local": local,
            "cloud": cloud,
            "unknown": counts[Reach.UNKNOWN],
            "automations": len(automations),
            "automations_cloud": sum(a["status"] == "cloud" for a in automations),
        },
        "devices": [
            {
                "name": unit.name,
                "area": unit.area,
                "reach": reaches[unit.id].value,
                "via": sorted(
                    snapshot.integrations[s.domain].name
                    for s in unit.sources
                    if s.domain in snapshot.integrations and s.reach is reaches[unit.id]
                ),
            }
            for unit in sorted(snapshot.units, key=lambda u: u.name.casefold())
            if reaches[unit.id] in shown
        ],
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
        "knowledge_updated": knowledge["updated"],
    }
