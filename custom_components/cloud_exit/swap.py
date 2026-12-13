"""Put a local device in the place of its cloud version, and back.

This is the only module that writes to Home Assistant. It exchanges names,
rooms and identifiers in the registries, never removes anything, and notes what
it is about to do first, so that it can always be undone.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable, Mapping
from typing import Any

from homeassistant.components.automation import (
    automations_with_entity,
    devices_in_automation,
)
from homeassistant.components.group import groups_with_entity
from homeassistant.components.homeassistant.exposed_entities import (
    async_expose_entity,
    async_should_expose,
)
from homeassistant.components.homeassistant.scene import scenes_with_entity
from homeassistant.components.script import devices_in_script, scripts_with_entity
from homeassistant.const import ATTR_RESTORED, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.loader import IntegrationNotLoaded, async_get_loaded_integration
from homeassistant.util import dt as dt_util

from .collect import area_of, current_ids, is_end, shown_name
from .const import DOMAIN, LOGGER
from .engine import End, Reach
from .pairs import lost

FREE_TIMEOUT = 10
ANSWER_TIMEOUT = 20
PAUSE = 0.05

# These helpers keep the name that they were given. The others follow a device
# when it is renamed, so they would stay with the cloud version.
FAITHFUL_HELPERS = {"group", "template"}

type Pair = tuple[str, str]  # Registry ids: the cloud entity, then the local one.


class SwapError(HomeAssistantError):
    """An exchange that cannot be done, with the reason."""

    def __init__(self, code: str) -> None:
        """Keep the reason, which the panel translates."""
        super().__init__(code)
        self.code = code


class Swaps:
    """The exchanges made so far, and how to make or undo one."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Prepare the journal."""
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.swaps", private=True
        )
        self._records: list[dict[str, Any]] = []
        self._lock = asyncio.Lock()

    async def async_load(self) -> None:
        """Read the journal."""
        self._records = (await self._store.async_load() or {}).get("swaps", [])

    async def async_forget(self) -> None:
        """Delete the journal, when Cloud Exit itself is removed."""
        await self._store.async_remove()

    @property
    def replaced(self) -> set[str]:
        """Return the registry ids of the cloud entities set aside."""
        return {record["cloud"]["id"] for record in self._active()}

    @property
    def replacing(self) -> set[str]:
        """Return the registry ids of the local entities in their place."""
        return {record["local"]["id"] for record in self._active()}

    def _active(self) -> list[dict[str, Any]]:
        """Return the exchanges that can still be undone.

        Once the cloud version has been deleted, there is no way back. And if it
        is in its place, the exchange is no longer: renamed by hand, or lost in
        a power cut, as Home Assistant takes a few seconds to save a change.
        """
        registry = er.async_get(self.hass)
        return [
            record
            for record in self._records
            if (cloud := registry.async_get(record["cloud"]["id"]))
            and cloud.entity_id != record["entity_id"]
        ]

    @callback
    def async_list(self) -> list[dict[str, Any]]:
        """Return what the panel shows, the latest first."""
        registry = er.async_get(self.hass)
        return [
            {
                "id": record["cloud"]["id"],
                "name": record["name"],
                "entity_id": record["entity_id"],
                "old": cloud.entity_id,
                "domain": cloud.platform,
                "at": record["at"],
            }
            for record in reversed(self._active())
            if (cloud := registry.async_get(record["cloud"]["id"]))
        ]

    @callback
    def async_check(
        self, pairs: Iterable[Pair], ends: Mapping[str, End]
    ) -> list[dict[str, Any]]:
        """Tell what prevents each exchange, and what it would change."""
        pairs = list(pairs)
        chosen = [item for pair in pairs for item in pair]
        return [self._check(pair, ends, chosen) for pair in pairs]

    def _check(
        self, pair: Pair, ends: Mapping[str, End], chosen: list[str]
    ) -> dict[str, Any]:
        """Check one exchange."""
        cloud, local = (ends.get(item) for item in pair)
        problems: list[dict[str, Any]] = []
        result = {
            "cloud": pair[0],
            "local": pair[1],
            "problems": problems,
            "lost": [],
            "left": [],
            "still": [],
        }

        def problem(code: str, names: Iterable[str] = ()) -> None:
            problems.append({"code": code, "names": sorted(set(names))})

        registry = er.async_get(self.hass)
        old, new = (registry.async_get(item) for item in pair)
        if (
            not (cloud and local and old and new)
            or cloud.source.reach is not Reach.CLOUD
            or local.source.reach is not Reach.LOCAL
        ):
            problem("gone")
            return result
        if cloud.domain != local.domain:
            problem("kind")
        if any(chosen.count(item) > 1 for item in pair):
            problem("twice")
        if not _answers(self.hass, new):
            problem("silent")
        if names := self._users(new.entity_id):
            problem("used", names)
        if names := self._followers(old):
            problem("follows", names)
        aimed, still = self._by_device(old, new)
        if aimed:
            problem("device", aimed)
        result["lost"] = lost(cloud, local)
        result["left"] = self._left(old, chosen)
        result["still"] = sorted(still)
        return result

    def _name(self, entity_id: str) -> str:
        """Return the name of an automation, a script, a scene or a group."""
        state = self.hass.states.get(entity_id)
        return state.name if state else entity_id

    def _users(self, entity_id: str) -> set[str]:
        """Return what already uses the local entity, and would lose it."""
        hass = self.hass
        found = {
            self._name(item)
            for lookup in (
                automations_with_entity,
                scripts_with_entity,
                scenes_with_entity,
                groups_with_entity,
            )
            for item in lookup(hass, entity_id)
        }
        return found | {title for _, title in self._helpers({entity_id})}

    def _followers(self, cloud: er.RegistryEntry) -> set[str]:
        """Return the helpers that would stay with the cloud entity."""
        by_id = {title for _, title in self._helpers({cloud.id})}
        return by_id | {
            title
            for domain, title in self._helpers({cloud.entity_id})
            if domain not in FAITHFUL_HELPERS
        }

    def _helpers(self, wanted: set[str]) -> set[tuple[str, str]]:
        """Return the helpers whose settings name one of these entities."""
        found = set()
        for entry in self.hass.config_entries.async_entries():
            try:
                integration = async_get_loaded_integration(self.hass, entry.domain)
            except IntegrationNotLoaded:
                continue
            if integration.integration_type == "helper" and _holds(
                {**entry.data, **entry.options}, wanted
            ):
                found.add((entry.domain, entry.title))
        return found

    def _by_device(
        self, cloud: er.RegistryEntry, local: er.RegistryEntry
    ) -> tuple[set[str], set[str]]:
        """Return the automations that name the device, not its entity.

        Aimed at the whole device, they would find nothing left to act on. Made
        with a device trigger or action, they keep working through the cloud.
        """
        device_reg = dr.async_get(self.hass)
        aimed: set[str] = set()
        still: set[str] = set()
        lookups: tuple[tuple[str, Callable[[HomeAssistant, str], list[str]]], ...] = (
            ("automation", devices_in_automation),
            ("script", devices_in_script),
        )
        for domain, lookup in lookups:
            for state in self.hass.states.async_all(domain):
                ids = set()
                for item in lookup(self.hass, state.entity_id):
                    behind = current_ids(device_reg, item)
                    if cloud.device_id in behind and local.device_id not in behind:
                        ids.add(item)
                if not ids:
                    continue
                component = self.hass.data.get(domain)
                entity = component.get_entity(state.entity_id) if component else None
                config = getattr(entity, "raw_config", None)
                if config is None or _aims(config, ids):
                    aimed.add(state.name)
                elif _holds(config, {cloud.id, cloud.entity_id}, by_device=True):
                    still.add(state.name)
        return aimed, still

    def _left(self, cloud: er.RegistryEntry, chosen: list[str]) -> list[str]:
        """Return what the device also offers, which stays in the cloud."""
        return sorted(
            shown_name(self.hass, entity)
            for entity in self._siblings(cloud)
            if entity.platform == cloud.platform
            and entity.disabled_by is None
            and entity.hidden_by is None
            and entity.entity_category is None
            and entity.id not in chosen
        )

    def _siblings(self, entity: er.RegistryEntry) -> list[er.RegistryEntry]:
        """Return the entities of the same device."""
        return er.async_entries_for_device(
            er.async_get(self.hass), entity.device_id or ""
        )

    async def async_swap(self, pair: Pair) -> None:
        """Give the place of a cloud entity to a local one."""
        async with self._lock:
            registry = er.async_get(self.hass)
            cloud, local = (registry.async_get(item) for item in pair)
            if not cloud or not local or {*pair} & (self.replaced | self.replacing):
                raise SwapError("gone")
            record = self._note(cloud, local)
            self._records = [*self._active(), record]
            await self._save()
            try:
                await self._exchange(record)
            except (HomeAssistantError, TimeoutError, ValueError) as err:
                LOGGER.warning("%s was not replaced: %r", record["entity_id"], err)
                await self._restore(record)
                self._records.remove(record)
                await self._save()
                raise SwapError("failed") from err
            LOGGER.info("%s is now provided by %s", cloud.entity_id, local.platform)

    async def async_undo(self, cloud_id: str) -> None:
        """Give its place back to a cloud entity."""
        async with self._lock:
            record = next(
                (r for r in self._active() if r["cloud"]["id"] == cloud_id), None
            )
            if record is None:
                raise SwapError("gone")
            holder = er.async_get(self.hass).async_get(record["entity_id"])
            if holder and holder.id not in (cloud_id, record["local"]["id"]):
                raise SwapError("taken")
            try:
                await self._restore(record)
            except (HomeAssistantError, TimeoutError, ValueError) as err:
                LOGGER.warning("%s was not put back: %r", record["entity_id"], err)
                raise SwapError("failed") from err
            self._records.remove(record)
            await self._save()
            LOGGER.info("%s is provided by the cloud again", record["entity_id"])

    async def _save(self) -> None:
        """Write the journal now: a restart must not lose it."""
        await self._store.async_save({"swaps": self._records})

    def _note(self, cloud: er.RegistryEntry, local: er.RegistryEntry) -> dict[str, Any]:
        """Describe both entities as they are, to be able to come back."""
        device = dr.async_get(self.hass).async_get(local.device_id or "")
        return {
            "at": dt_util.utcnow().isoformat(),
            "name": shown_name(self.hass, cloud),
            "entity_id": cloud.entity_id,
            "cloud": {"id": cloud.id, "expose": _exposed(cloud)},
            "local": {
                "id": local.id,
                "entity_id": local.entity_id,
                "name": local.name,
                "icon": local.icon,
                "area_id": local.area_id,
                "expose": {
                    # Asking settles it: until then, it may never have been chosen.
                    assistant: async_should_expose(
                        self.hass, assistant, local.entity_id
                    )
                    for assistant in _exposed(cloud) | _exposed(local)
                },
                "labels": sorted(self._labels(cloud) - local.labels),
                "aliases": [],
            },
            "device": {
                "id": device.id,
                "name_by_user": device.name_by_user,
                "area_id": device.area_id,
            }
            if device and self._is_alone(local) and device.id != cloud.device_id
            else None,
        }

    def _labels(self, entity: er.RegistryEntry) -> set[str]:
        """Return the labels by which automations can reach an entity."""
        device = dr.async_get(self.hass).async_get(entity.device_id or "")
        return entity.labels | (device.labels if device else set())

    def _is_alone(self, entity: er.RegistryEntry) -> bool:
        """Tell a lamp, which its device is named after, from an outlet of many."""
        device = dr.async_get(self.hass).async_get(entity.device_id or "")
        return not getattr(device, "parent_device_id", None) and not any(
            is_end(other) and other.id != entity.id for other in self._siblings(entity)
        )

    async def _exchange(self, record: dict[str, Any]) -> None:
        """Set the cloud entity aside, and put the local one in its place."""
        registry = er.async_get(self.hass)
        device_reg = dr.async_get(self.hass)
        cloud = registry.async_get(record["cloud"]["id"])
        local = registry.async_get(record["local"]["id"])
        if cloud is None or local is None:
            raise SwapError("gone")
        place = record["entity_id"]
        area_id = area_of(self.hass, cloud)

        # Hidden, so that a room or a label does not command the device twice.
        registry.async_update_entity(
            place,
            new_entity_id=self._free_id(f"{place}_cloud"),
            hidden_by=er.RegistryEntryHider.USER,
        )
        await self._until(lambda: self.hass.states.async_available(place), FREE_TIMEOUT)

        changes: dict[str, Any] = {"labels": local.labels | set(self._labels(cloud))}
        if cloud.icon:
            changes["icon"] = cloud.icon
        if record["device"]:
            # The name and the room belong to the device, as for any lamp.
            alone = self._is_alone(cloud)
            owner = device_reg.async_get(cloud.device_id or "")
            changes["name"] = cloud.name if alone else None
            changes["area_id"] = cloud.area_id if alone else None
            device_reg.async_update_device(
                record["device"]["id"],
                name_by_user=(owner.name_by_user or owner.name)
                if alone and owner
                else record["name"],
                area_id=area_id or record["device"]["area_id"],
            )
        else:
            changes["name"] = record["name"]
            changes["area_id"] = area_id or local.area_id
        registry.async_update_entity(local.entity_id, new_entity_id=place, **changes)
        await self._until(lambda: _answers(self.hass, local, place), ANSWER_TIMEOUT)

        # Said aloud, the old name must keep working.
        new = registry.async_get(place)
        if new is None:
            raise SwapError("gone")
        names = {alias for alias in cloud.aliases if isinstance(alias, str)}
        if shown_name(self.hass, new) != record["name"]:
            names.add(record["name"])
        if added := sorted(names - set(new.aliases)):
            record["local"]["aliases"] = added
            await self._save()
            registry.async_update_entity(
                place, aliases=type(new.aliases)([*new.aliases, *added])
            )
        for assistant, exposed in record["cloud"]["expose"].items():
            async_expose_entity(self.hass, assistant, place, exposed)
        self._expose(cloud.id, dict.fromkeys(record["cloud"]["expose"], False))

    async def _restore(self, record: dict[str, Any]) -> None:
        """Put everything back, from wherever the exchange stopped."""
        registry = er.async_get(self.hass)
        place, before = record["entity_id"], record["local"]
        if local := registry.async_get(before["id"]):
            current = local.entity_id
            changes: dict[str, Any] = {
                "name": before["name"],
                "icon": before["icon"],
                "area_id": before["area_id"],
                "labels": local.labels - set(before["labels"]),
                "aliases": type(local.aliases)(
                    alias for alias in local.aliases if alias not in before["aliases"]
                ),
            }
            if current == place:
                changes["new_entity_id"] = self._free_id(before["entity_id"])
            registry.async_update_entity(current, **changes)
            self._expose(before["id"], before["expose"])
        device_reg = dr.async_get(self.hass)
        if (device := record["device"]) and device_reg.async_get(device["id"]):
            device_reg.async_update_device(
                device["id"],
                name_by_user=device["name_by_user"],
                area_id=device["area_id"],
            )
        cloud = registry.async_get(record["cloud"]["id"])
        if cloud and cloud.entity_id != place:
            await self._until(
                lambda: self.hass.states.async_available(place), FREE_TIMEOUT
            )
            registry.async_update_entity(
                cloud.entity_id, new_entity_id=place, hidden_by=None
            )
            self._expose(cloud.id, record["cloud"]["expose"])

    def _free_id(self, wanted: str) -> str:
        """Return an entity id, with a number if it is already taken."""
        registry = er.async_get(self.hass)
        found, number = wanted, 2
        while registry.async_get(found) or not self.hass.states.async_available(found):
            found = f"{wanted}_{number}"
            number += 1
        return found

    def _expose(self, registry_id: str, assistants: Mapping[str, bool]) -> None:
        """Show an entity to the voice assistants, or not."""
        if entity := er.async_get(self.hass).async_get(registry_id):
            for assistant, exposed in assistants.items():
                async_expose_entity(self.hass, assistant, entity.entity_id, exposed)

    async def _until(self, ready: Callable[[], bool], limit: float) -> None:
        """Wait for Home Assistant to follow. Nothing announces a free name."""
        async with asyncio.timeout(limit):
            while not ready():  # noqa: ASYNC110
                await asyncio.sleep(PAUSE)


def _answers(
    hass: HomeAssistant, entity: er.RegistryEntry, entity_id: str | None = None
) -> bool:
    """Tell whether an entity works right now."""
    state = hass.states.get(entity_id or entity.entity_id)
    return (
        state is not None
        and state.state != STATE_UNAVAILABLE
        and not state.attributes.get(ATTR_RESTORED)
    )


def _exposed(entity: er.RegistryEntry) -> dict[str, bool]:
    """Return which voice assistants can see an entity."""
    return {
        assistant: options["should_expose"]
        for assistant, options in entity.options.items()
        if "should_expose" in options
    }


def _is_device_automation(node: Mapping[str, Any]) -> bool:
    """Recognize the triggers, conditions and actions that a device offers."""
    return "device_id" in node and "domain" in node


def _aims(node: Any, ids: set[str]) -> bool:
    """Tell whether settings send something to a whole device."""
    if isinstance(node, Mapping):
        return not _is_device_automation(node) and any(
            _aims(value, ids) for value in node.values()
        )
    if isinstance(node, (list, tuple, set)):
        return any(_aims(value, ids) for value in node)
    return isinstance(node, str) and node in ids


def _holds(node: Any, wanted: set[str], *, by_device: bool = False) -> bool:
    """Tell whether settings hold one of these identifiers."""
    if isinstance(node, Mapping):
        if by_device and _is_device_automation(node):
            return node.get("entity_id") in wanted
        return any(_holds(v, wanted, by_device=by_device) for v in node.values())
    if isinstance(node, (list, tuple, set)):
        return any(_holds(value, wanted, by_device=by_device) for value in node)
    return not by_device and isinstance(node, str) and node in wanted
