"""Tell how each device is reached, from a snapshot of the installation.

Nothing here depends on Home Assistant, so the rules can be read and tested on
their own.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
import re
from typing import Any

# Stands for a device whose place was taken by a local one.
ASIDE = "aside:"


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
    categories: tuple[str, ...] = ()
    documentation: str | None = None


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
class Model:
    """The exact model of a device, as its integration gives it."""

    name: str | None = None
    id: str | None = None
    version: str | None = None  # Its firmware.

    @property
    def label(self) -> str | None:
        """Return the name to show."""
        return self.name or self.id


@dataclass(frozen=True, slots=True)
class Unit:
    """A device in the home, or an entry that provides entities without one."""

    id: str
    name: str
    area: str | None
    sources: frozenset[Source]
    manufacturer: str | None = None
    model: str | None = None
    # Entity domains, with their device class: "camera", "binary_sensor.door".
    kinds: frozenset[str] = frozenset()
    silent: bool = False  # Nothing answers right now, internet or not.
    models: tuple[Model, ...] = ()
    through: tuple[Model, ...] = ()  # What connects it: a hub, an adapter.


@dataclass(frozen=True, slots=True)
class End:
    """A light or an outlet, as one integration provides it."""

    id: str  # In the registry: it stays the same when the entity is renamed.
    entity_id: str
    name: str
    area: str | None
    unit: str
    source: Source
    marks: frozenset[str] = frozenset()  # Serial numbers and addresses.
    abilities: frozenset[str] = frozenset()

    @property
    def domain(self) -> str:
        """Return what kind of entity it is."""
        return self.entity_id.partition(".")[0]


@dataclass(frozen=True, slots=True)
class Use:
    """Something that an automation refers to, reached by the cloud."""

    domain: str
    unit: str | None
    entity_id: str | None = None  # None when it refers to the device itself.


@dataclass(frozen=True, slots=True)
class AutomationInfo:
    """An enabled automation and the sources it refers to."""

    entity_id: str
    name: str
    direct: frozenset[Source]
    indirect: frozenset[Source] = frozenset()
    uses: frozenset[Use] = frozenset()


@dataclass(frozen=True, slots=True)
class Brand:
    """A brand in Home Assistant's own catalog."""

    parts: Mapping[str, Mapping[str, Any]]
    standards: frozenset[str] = frozenset()


@dataclass(slots=True)
class Catalog:
    """What Home Assistant knows by itself, for any brand, without the network."""

    brands: dict[str, Brand] = field(default_factory=dict)
    brand_of: dict[str, str] = field(default_factory=dict)
    homekit: set[str] = field(default_factory=set)
    # What Home Assistant found on the local network and offers to set up.
    discovered: dict[str, list[str]] = field(default_factory=dict)


@dataclass(slots=True)
class Snapshot:
    """What was read from Home Assistant."""

    integrations: dict[str, IntegrationInfo]
    units: list[Unit]
    automations: list[AutomationInfo]
    online: set[str] = field(default_factory=set)
    capabilities: set[str] = field(default_factory=set)
    country: str | None = None
    ends: list[End] = field(default_factory=list)
    catalog: Catalog = field(default_factory=Catalog)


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

    reach = declared_reach(manifest)
    match manifest.get("integration_type"):
        case "service":
            return Reach.ONLINE if reach is Reach.CLOUD else Reach.IGNORED
        case "system" | "helper" | "virtual" | "entity" | "hardware":
            return Reach.IGNORED
    if reach is Reach.CLOUD and _is_online_by_nature(domain, manifest, knowledge):
        return Reach.ONLINE
    return reach


def declared_reach(manifest: Mapping[str, Any]) -> Reach:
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


def brand_key(name: str) -> str:
    """Return a name in a form that two sources are likely to share."""
    name = re.sub(r"[,.]", "", name.casefold())
    return re.sub(r"\s+(inc|llc|ltd|gmbh|corp|corporation|co)$", "", name).strip()


def read_brands(descriptions: Mapping[str, Any]) -> Catalog:
    """Index the catalog of integrations that comes with Home Assistant."""
    catalog = Catalog()
    for domain, item in descriptions["core"]["integration"].items():
        parts = item.get("integrations") or {domain: item}
        # A few names are only in the translations. Their domain is close enough.
        name = item.get("name") or re.sub(r"_(server|cloud)$", "", domain)
        key = brand_key(name)
        standards = frozenset(item.get("iot_standards") or ())
        catalog.brands[key] = Brand(parts, standards)
        catalog.brand_of |= dict.fromkeys(parts, key)
    return catalog


def cloud_only_brands(catalog: Catalog) -> frozenset[str]:
    """Return the brands that Home Assistant itself only reaches by the cloud.

    The catalog comes with Home Assistant, so this covers every brand it knows
    and stays up to date with it.
    """
    classes = {
        domain: part.get("iot_class") or ""
        for brand in catalog.brands.values()
        for domain, part in brand.parts.items()
    }

    def cloud_only(brand: Brand) -> bool:
        if brand.standards:
            return False  # The brand also sells Zigbee or Z-Wave devices.
        found = {
            classes.get(part.get("supported_by", domain), "")
            for domain, part in brand.parts.items()
        }
        return all(iot_class.startswith("cloud") for iot_class in found)

    return frozenset(key for key, brand in catalog.brands.items() if cloud_only(brand))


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
    maker = brand_key(manufacturer or "")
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
        if (name := rule.get("manufacturer")) and brand_key(name) != maker:
            continue
        if (name := rule.get("parent")) and brand_key(name) != brand_key(parent or ""):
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


def cloud_domains(unit: Unit) -> set[str]:
    """Return the integrations that reach a unit by the cloud."""
    return {s.domain for s in unit.sources if s.reach is Reach.CLOUD}
