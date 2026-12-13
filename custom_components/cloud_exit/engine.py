"""Compute the report from a snapshot of the installation.

Nothing here depends on Home Assistant, so the rules can be read and tested on
their own.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
import re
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
    """A config entry, or a YAML platform, that provides devices.

    `through` is set when another integration carries the devices, such as MQTT.
    """

    domain: str
    reach: Reach
    through: str | None = None

    @property
    def provider(self) -> str:
        """Return the integration that Home Assistant sees."""
        return self.through or self.domain


@dataclass(frozen=True, slots=True)
class Unit:
    """A device in the home, or an entry that provides entities without one."""

    id: str
    name: str
    area: str | None
    sources: frozenset[Source]
    manufacturer: str | None = None
    model: str | None = None
    kinds: frozenset[str] = frozenset()  # Entity domains, such as "camera".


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
        matched = bool(value) if "present" in rule else value in rule["in"]
        return Reach(rule["then"] if matched else rule["else"])
    if corrected := knowledge["corrections"].get(domain):
        return Reach(corrected)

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


def _brand(name: str) -> str:
    """Return a name in a form that two sources are likely to share."""
    name = re.sub(r"[,.]", "", name.casefold())
    return re.sub(r"\s+(inc|llc|ltd|gmbh|corp|corporation|co)$", "", name).strip()


def cloud_only_brands(descriptions: Mapping[str, Any]) -> frozenset[str]:
    """Return the brands that Home Assistant itself only reaches by the cloud.

    The catalog of integrations comes with Home Assistant, so this covers every
    brand it knows and stays up to date with it.
    """
    core = descriptions["core"]["integration"]
    classes: dict[str, str] = {}
    for domain, item in core.items():
        for key, part in (item.get("integrations") or {domain: item}).items():
            classes[key] = part.get("iot_class") or ""

    def cloud_only(domain: str, item: Mapping[str, Any]) -> bool:
        if item.get("iot_standards"):
            return False  # The brand also sells Zigbee or Z-Wave devices.
        parts = item.get("integrations") or {domain: item}
        found = {classes.get(p.get("supported_by", d), "") for d, p in parts.items()}
        return all(iot_class.startswith("cloud") for iot_class in found)

    # A few names are only in the translations. Their domain is close enough.
    return frozenset(
        _brand(item.get("name") or re.sub(r"_(server|cloud)$", "", domain))
        for domain, item in core.items()
        if cloud_only(domain, item)
    )


def find_bridge(
    knowledge: Mapping[str, Any],
    *,
    through: str,
    identifiers: Iterable[str],
    manufacturer: str | None,
    parent: str | None,
    brands: frozenset[str],
) -> Source | None:
    """Tell what is behind a device that reaches Home Assistant by a bridge.

    MQTT or HomeKit are local, but the software that feeds them may sign in to a
    vendor's cloud. Rules are tried in order. The last resort is the brand: if
    Home Assistant only knows a cloud access for it, nothing proves that this
    device works without, so it is left as unknown.
    """
    maker = _brand(manufacturer or "")
    for rule in knowledge["bridges"]:
        if through not in rule["through"]:
            continue
        if (prefix := rule.get("identifier")) and not any(
            item.startswith(prefix) for item in identifiers
        ):
            continue
        # The identifier of an app is the id of its repository, then its name.
        if (app := rule.get("app")) and not any(
            item.partition("_")[2] == app for item in identifiers
        ):
            continue
        if (name := rule.get("manufacturer")) and _brand(name) != maker:
            continue
        if (name := rule.get("parent")) and _brand(name) != _brand(parent or ""):
            continue
        if rule["reach"] == "brand":
            reach = Reach.UNKNOWN if maker in brands else Reach.LOCAL
        else:
            reach = Reach(rule["reach"])
        if integration := rule.get("integration"):
            return Source(integration, reach, through)
        return Source(through, reach)
    return None


def main_sources(
    sources: Iterable[Source], aside: Iterable[str], watching: Iterable[str]
) -> set[Source]:
    """Keep the sources that really control a device.

    `aside` are the integrations that only lend a hand: routers, which see the
    device on the network, and add-ons, which give it more entities. They matter
    only when nothing else knows the device. `watching` are the routers for which
    it is a mere client: a laptop on the network is not a device of the home.
    """
    found, aside, watching = set(sources), set(aside), set(watching)
    if main := {source for source in found if source.provider not in aside}:
        return main
    return {source for source in found if source.provider not in watching}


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
    kinds: set[str] = set()
    for unit in snapshot.units:
        if domain in _cloud_domains(unit):
            kinds |= unit.kinds
    for key in knowledge["integrations"].get(domain, {}).get("alternatives", []):
        item = knowledge["alternatives"][key]
        if kinds and "kinds" in item and kinds.isdisjoint(item["kinds"]):
            continue  # No alarm here, so nothing to say about its sensors.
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
    paths = Counter(
        (source.domain, source.through or "", reaches[unit.id].value)
        for unit in snapshot.units
        for source in unit.sources
        if source.reach is reaches[unit.id]
    )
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
            {"domain": domain, "through": through, "reach": reach, "devices": devices}
            for (domain, through, reach), devices in sorted(paths.items())
        ],
        "knowledge_updated": knowledge["updated"],
    }
