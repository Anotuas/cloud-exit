"""Read the installation. Nothing here writes to Home Assistant."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import Any

from homeassistant.components.automation import (
    areas_in_automation,
    devices_in_automation,
    entities_in_automation,
    floors_in_automation,
    labels_in_automation,
)
from homeassistant.components.homeassistant.scene import entities_in_scene
from homeassistant.components.script import (
    areas_in_script,
    devices_in_script,
    entities_in_script,
    floors_in_script,
    labels_in_script,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID, STATE_OFF
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.loader import (
    Integration,
    async_get_integration_descriptions,
    async_get_integrations,
)

from .const import DOMAIN
from .engine import (
    AutomationInfo,
    IntegrationInfo,
    Reach,
    Snapshot,
    Source,
    Unit,
    classify,
    cloud_only_brands,
    find_bridge,
    main_sources,
)

# Domains that say nothing about controlling a device: network presence and
# firmware updates would otherwise count every phone and laptop as a device.
SKIPPED_ENTITY_DOMAINS = {"device_tracker", "person", "update", "zone"}

CAPABILITIES: dict[str, set[str]] = {
    "bluetooth": {"bluetooth"},
    "esphome": {"esphome"},
    "matter": {"matter"},
    "mqtt": {"mqtt"},
    "zigbee": {"zha"},
    "zwave": {"zwave_js"},
}


async def async_collect(hass: HomeAssistant, knowledge: Mapping[str, Any]) -> Snapshot:
    """Take a snapshot of devices, entities and automations."""
    entries = {
        entry.entry_id: entry
        for entry in hass.config_entries.async_entries(
            include_ignore=False, include_disabled=False
        )
    }
    entity_reg = er.async_get(hass)
    device_reg = dr.async_get(hass)
    area_reg = ar.async_get(hass)

    enabled = [e for e in entity_reg.entities.values() if e.disabled_by is None]
    bridged = await _bridged(hass, entries, device_reg, knowledge)
    domains = {entry.domain for entry in entries.values()} | {
        entity.platform for entity in enabled if entity.config_entry_id is None
    }
    domains.discard(DOMAIN)
    domains |= {source.domain for source in bridged.values()}
    found = await async_get_integrations(hass, domains)
    manifests = {
        domain: item.manifest
        for domain, item in found.items()
        if isinstance(item, Integration)
    }
    # What is not an integration, such as an app, has its name in the knowledge base.
    integrations = {
        domain: IntegrationInfo(domain, info["name"])
        for domain, info in knowledge["integrations"].items()
        if domain in domains and "name" in info
    } | {
        domain: IntegrationInfo(domain, item.name, not item.is_built_in)
        for domain, item in found.items()
        if isinstance(item, Integration)
    }
    watchers = _watchers(manifests, knowledge)

    entry_sources = {
        entry_id: Source(
            entry.domain,
            classify(
                entry.domain,
                manifests[entry.domain],
                knowledge,
                {**entry.data, **entry.options},
            ),
        )
        for entry_id, entry in entries.items()
        if entry.domain in manifests
    }

    def source_of(entity: er.RegistryEntry) -> Source | None:
        if (
            source := bridged.get(entity.device_id or "")
        ) and source.provider == entity.platform:
            return source
        if entity.config_entry_id is not None:
            return entry_sources.get(entity.config_entry_id)
        if manifest := manifests.get(entity.platform):
            return Source(
                entity.platform, classify(entity.platform, manifest, knowledge)
            )
        return None

    # --- devices -----------------------------------------------------------
    sources_by_device: dict[str, set[Source]] = {}
    kinds_by_device: dict[str, set[str]] = {}
    orphans: dict[tuple[str, str], Source] = {}
    trackers = _trackers(entity_reg)
    for entity in enabled:
        if (
            entity.domain in SKIPPED_ENTITY_DOMAINS
            or entity.entity_category is not None
            or (source := source_of(entity)) is None
            or source.reach is Reach.IGNORED
        ):
            continue
        if entity.device_id:
            sources_by_device.setdefault(entity.device_id, set()).add(source)
            kinds_by_device.setdefault(entity.device_id, set()).add(entity.domain)
        else:
            orphans[(source.domain, entity.config_entry_id or "yaml")] = source

    def area_name(area_id: str | None) -> str | None:
        area = area_reg.async_get_area(area_id) if area_id else None
        return area.name if area else None

    units: list[Unit] = []
    for group in _physical_devices(device_reg):
        members = [
            device
            for device in group
            if device.disabled_by is None
            and device.entry_type is not dr.DeviceEntryType.SERVICE
        ]
        sources: set[Source] = set()
        kinds: set[str] = set()
        tracking: set[str] = set()
        for device in members:
            for device_id in (device.id, *_children(device_reg, device.id)):
                sources |= sources_by_device.get(device_id, set())
                kinds |= kinds_by_device.get(device_id, set())
                tracking |= trackers.get(device_id, set())
        # A local integration that tells whether the device is home is a router,
        # listed or not.
        routers = watchers | {
            source.provider
            for source in sources
            if source.provider in tracking and source.reach is Reach.LOCAL
        }
        aside = routers | _add_ons(members, entries, sources)
        if not (sources := main_sources(sources, aside, watchers & tracking)):
            continue
        # The entry with the user's own name and room describes the device best.
        # Routers often only know a network name.
        members.sort(
            key=lambda device: (
                device.name_by_user is None,
                device.area_id is None,
                aside.issuperset(_owners(device, entries).values()),
            )
        )
        units.append(
            Unit(
                id=members[0].id,
                name=members[0].name_by_user or members[0].name or members[0].id[:8],
                area=next((n for d in members if (n := area_name(d.area_id))), None),
                sources=frozenset(sources),
                manufacturer=next(
                    (d.manufacturer for d in members if d.manufacturer), None
                ),
                model=next((d.model for d in members if d.model), None),
                kinds=frozenset(kinds),
            )
        )
    for device_id, source in bridged.items():
        # An app that brings data without any entity, such as energy statistics.
        if source.through == "hassio" and (device := device_reg.async_get(device_id)):
            units.append(
                Unit(
                    id=device.id,
                    name=device.name_by_user or device.name or source.domain,
                    area=area_name(device.area_id),
                    sources=frozenset({source}),
                )
            )
    for (domain, key), source in orphans.items():
        entry = entries.get(key)
        units.append(
            Unit(
                id=f"{domain}:{key}",
                name=(entry.title if entry else None) or integrations[domain].name,
                area=None,
                sources=frozenset({source}),
            )
        )

    return Snapshot(
        integrations=integrations,
        units=units,
        automations=_collect_automations(
            hass, entity_reg, device_reg, source_of, sources_by_device
        ),
        online={s.domain for s in entry_sources.values() if s.reach is Reach.ONLINE},
        capabilities=_capabilities(hass, domains, device_reg),
    )


def _devices(device_reg: dr.DeviceRegistry) -> list[dr.DeviceEntry]:
    """Return the main devices.

    Iterating the registry yields entries since Home Assistant 2026.8, and ids
    before that.
    """
    found = (
        device_reg.async_get(item) if isinstance(item, str) else item
        for item in device_reg.devices
    )
    return [device for device in found if device is not None]


def _children(device_reg: dr.DeviceRegistry, device_id: str) -> list[str]:
    """Return the parts of a device, such as the outlets of a power strip."""
    if (lookup := getattr(dr, "async_entries_for_parent_device", None)) is None:
        return []  # Before Home Assistant 2026.9.
    return [child.id for child in lookup(device_reg, device_id)]


def _watchers(
    manifests: Mapping[str, Mapping[str, Any]], knowledge: Mapping[str, Any]
) -> set[str]:
    """Return the integrations for routers and network presence.

    Recent manifests say so in their categories. The list covers older versions
    and community integrations.
    """
    watchers = knowledge["watchers"]
    return {
        domain
        for domain, manifest in manifests.items()
        if domain in watchers["domains"]
        or {*manifest.get("categories", ())} & {*watchers["categories"]}
    }


def _trackers(entity_reg: er.EntityRegistry) -> dict[str, set[str]]:
    """Return the integrations that track each device, disabled entities included."""
    found: dict[str, set[str]] = {}
    for entity in entity_reg.entities.values():
        if entity.domain == "device_tracker" and entity.device_id:
            found.setdefault(entity.device_id, set()).add(entity.platform)
    return found


def _owners(
    device: dr.DeviceEntry, entries: Mapping[str, ConfigEntry]
) -> dict[str, str]:
    """Return the integrations that declared a device, by config entry.

    There is only one since Home Assistant 2026.8.
    """
    if entry_id := getattr(device, "config_entry_id", None):
        found = {entry_id}
    else:
        found = device.config_entries
    return {item: entries[item].domain for item in found if item in entries}


def _identifiers(device: dr.DeviceEntry) -> dict[str, set[str]]:
    """Return the identifiers of a device, by integration."""
    result: dict[str, set[str]] = {}
    for item in device.identifiers:
        # HomeKit adds the kind of identifier: "homekit_controller:accessory-id".
        result.setdefault(item[0].partition(":")[0], set()).add(str(item[1]))
    return result


def _add_ons(
    group: list[dr.DeviceEntry],
    entries: Mapping[str, ConfigEntry],
    sources: set[Source],
) -> set[str]:
    """Return the integrations that only add entities to someone else's device.

    They describe it with the identifier of the integration that owns it, or
    attach their entities to it without declaring any device.
    """
    owners = {domain for d in group for domain in _owners(d, entries).values()}
    found = {source.provider for source in sources} - owners
    for device in group:
        named = _identifiers(device).keys()
        if device.connections or not named & owners:
            continue
        found |= set(_owners(device, entries).values()) - named
    return found


async def _bridged(
    hass: HomeAssistant,
    entries: Mapping[str, ConfigEntry],
    device_reg: dr.DeviceRegistry,
    knowledge: Mapping[str, Any],
) -> dict[str, Source]:
    """Find what is behind the devices that come through a bridge, by device id."""
    carriers = {domain for rule in knowledge["bridges"] for domain in rule["through"]}
    if carriers.isdisjoint(entry.domain for entry in entries.values()):
        return {}
    brands = cloud_only_brands(await async_get_integration_descriptions(hass))
    result: dict[str, Source] = {}
    for device in _devices(device_reg):
        through = carriers.intersection(_owners(device, entries).values())
        parent = device_reg.async_get(device.via_device_id or "")
        for carrier in sorted(through):
            if source := find_bridge(
                knowledge,
                through=carrier,
                identifiers=_identifiers(device).get(carrier, ()),
                manufacturer=device.manufacturer,
                parent=parent.manufacturer if parent else None,
                brands=brands,
            ):
                for device_id in (device.id, *_children(device_reg, device.id)):
                    result[device_id] = source
                break
    return result


def _physical_devices(device_reg: dr.DeviceRegistry) -> list[list[dr.DeviceEntry]]:
    """Group the entries that describe the same physical device.

    Since Home Assistant 2026.8, a device reached by two integrations has one
    entry for each. They share a connection or an identifier, which is how Home
    Assistant itself links them.
    """
    groups: dict[str, list[dr.DeviceEntry]] = {}
    group_of: dict[tuple[str, ...], str] = {}
    for device in _devices(device_reg):
        keys = [("connection", *item) for item in device.connections]
        keys += [("identifier", *item) for item in device.identifiers]
        linked = {group_of[key] for key in keys if key in group_of}
        target = min(linked, default=device.id)
        merged = [device]
        for group_id in linked:
            merged += groups.pop(group_id)
        groups[target] = merged
        for member in merged:
            group_of.update({("connection", *i): target for i in member.connections})
            group_of.update({("identifier", *i): target for i in member.identifiers})
    return list(groups.values())


def _current_ids(device_reg: dr.DeviceRegistry, device_id: str) -> list[str]:
    """Return the ids behind one that may predate Home Assistant 2026.8.

    Automations can still hold the id of a device that was split since.
    """
    lookup = getattr(device_reg, "async_get_devices_for_composite_device_id", None)
    split = [device.id for device in lookup(device_id)] if lookup else []
    ids = split or [device_id]
    return ids + [child for item in ids for child in _children(device_reg, item)]


def _capabilities(
    hass: HomeAssistant, domains: set[str], device_reg: dr.DeviceRegistry
) -> set[str]:
    """Return what the installation already has that an alternative may need."""
    found = {name for name, needed in CAPABILITIES.items() if needed & domains}
    if "mqtt" in found and any(
        (device.manufacturer or "").lower() == "zigbee2mqtt"
        for device in _devices(device_reg)
    ):
        found.add("zigbee")
    return found


def _collect_automations(
    hass: HomeAssistant,
    entity_reg: er.EntityRegistry,
    device_reg: dr.DeviceRegistry,
    source_of: Callable[[er.RegistryEntry], Source | None],
    sources_by_device: Mapping[str, set[Source]],
) -> list[AutomationInfo]:
    """Find what each enabled automation refers to, through scripts and groups."""

    def expand(entity_ids: Iterable[str]) -> tuple[set[str], set[str], set[str]]:
        """Follow scripts, scenes and groups. Return entities, devices, areas."""
        entities: set[str] = set()
        devices: set[str] = set()
        areas: set[str] = set()
        pending = list(entity_ids)
        while pending:
            entity_id = pending.pop()
            if entity_id in entities:
                continue
            entities.add(entity_id)
            domain = entity_id.partition(".")[0]
            if domain == "script":
                pending.extend(entities_in_script(hass, entity_id))
                devices.update(devices_in_script(hass, entity_id))
                areas.update(
                    _areas(
                        hass,
                        areas_in_script(hass, entity_id),
                        floors_in_script(hass, entity_id),
                    )
                )
                pending.extend(
                    _labelled(
                        entity_reg,
                        device_reg,
                        labels_in_script(hass, entity_id),
                        devices,
                    )
                )
            elif domain == "scene":
                pending.extend(entities_in_scene(hass, entity_id))
            elif state := hass.states.get(entity_id):
                pending.extend(_members(state.attributes.get(ATTR_ENTITY_ID)))
        return entities, devices, areas

    result = []
    for state in hass.states.async_all("automation"):
        if state.state == STATE_OFF:
            continue
        automation = state.entity_id
        devices = set(devices_in_automation(hass, automation))
        labelled = _labelled(
            entity_reg, device_reg, labels_in_automation(hass, automation), devices
        )
        entities, more_devices, areas = expand(
            [*entities_in_automation(hass, automation), *labelled]
        )
        devices |= more_devices
        areas |= _areas(
            hass,
            areas_in_automation(hass, automation),
            floors_in_automation(hass, automation),
        )

        direct: set[Source] = set()
        for entity_id in entities:
            if (entry := entity_reg.async_get(entity_id)) and (
                source := source_of(entry)
            ):
                direct.add(source)
        for device_id in devices:
            for current_id in _current_ids(device_reg, device_id):
                direct |= sources_by_device.get(current_id, set())

        indirect: set[Source] = set()
        for area_id in areas:
            for device in dr.async_entries_for_area(device_reg, area_id):
                indirect |= sources_by_device.get(device.id, set())

        result.append(
            AutomationInfo(
                entity_id=automation,
                name=state.name,
                direct=frozenset(direct),
                indirect=frozenset(indirect),
            )
        )
    return result


def _members(value: Any) -> list[str]:
    """Return the members of a group. Any integration can fill the attribute."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple, set, frozenset)):
        return [item for item in value if isinstance(item, str)]
    return []


def _areas(
    hass: HomeAssistant, area_ids: Iterable[str], floor_ids: Iterable[str]
) -> set[str]:
    """Merge areas with the areas of the given floors."""
    area_reg = ar.async_get(hass)
    areas = set(area_ids)
    for floor_id in floor_ids:
        areas |= {area.id for area in ar.async_entries_for_floor(area_reg, floor_id)}
    return areas


def _labelled(
    entity_reg: er.EntityRegistry,
    device_reg: dr.DeviceRegistry,
    labels: Iterable[str],
    devices: set[str],
) -> list[str]:
    """Return the entities with a label, and add the labelled devices."""
    entities: list[str] = []
    for label in labels:
        entities.extend(
            e.entity_id for e in er.async_entries_for_label(entity_reg, label)
        )
        devices |= {d.id for d in dr.async_entries_for_label(device_reg, label)}
    return entities
