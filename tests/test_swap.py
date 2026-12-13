"""Tests for the exchange of a cloud device and a local one."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from custom_components.cloud_exit import swap
from custom_components.cloud_exit.const import DOMAIN
from custom_components.cloud_exit.engine import End, Reach, Source
from custom_components.cloud_exit.pairs import _match
from homeassistant.components.homeassistant.exposed_entities import (
    async_expose_entity,
    async_should_expose,
)
from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import HANDLERS, ConfigFlow
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import label_registry as lr
from homeassistant.setup import async_setup_component

from .harness import (
    MockConfigEntry,
    MockModule,
    MockPlatform,
    mock_integration,
    mock_platform,
    setup,
)

CLOUD, LOCAL = "fake_cloud", "fake_local"


@pytest.fixture(autouse=True)
def _handlers():
    """Forget the integrations made for a test."""
    yield
    for domain in [item for item in HANDLERS if item.startswith("fake_")]:
        HANDLERS.pop(domain)


class _Device:
    """What both kinds of entities share: they note the orders they receive."""

    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, domain: str, device: str, part: str = "", **device_info) -> None:
        self._attr_unique_id = f"{device}{part}"
        self._attr_name = part or None
        self._attr_device_info = {
            "identifiers": {(domain, device_info.pop("key", f"{domain}-{device}"))},
            "name": device,
            **device_info,
        }
        self._attr_is_on = False
        self.orders: list[str] = []

    async def async_turn_on(self, **kwargs) -> None:
        self.orders.append("on")
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        self.orders.append("off")
        self._attr_is_on = False
        self.async_write_ha_state()


class Outlet(_Device, SwitchEntity):
    """An outlet."""


class Lamp(_Device, LightEntity):
    """A lamp."""

    def __init__(self, *args, color: bool = False, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        mode = ColorMode.HS if color else ColorMode.BRIGHTNESS
        self._attr_color_mode = mode
        self._attr_supported_color_modes = {mode}


async def provide(
    hass: HomeAssistant, domain: str, entities: list, iot_class: str | None = None
) -> MockConfigEntry:
    """Set up an integration with these entities."""
    iot_class = iot_class or (
        "cloud_push" if domain.startswith(CLOUD) else "local_push"
    )
    kinds = {"light": LightEntity, "switch": SwitchEntity}

    async def setup_entry(hass, entry) -> bool:
        await hass.config_entries.async_forward_entry_setups(entry, list(kinds))
        return True

    async def unload_entry(hass, entry) -> bool:
        return await hass.config_entries.async_unload_platforms(entry, list(kinds))

    mock_integration(
        hass,
        MockModule(
            domain,
            async_setup_entry=setup_entry,
            async_unload_entry=unload_entry,
            partial_manifest={
                "iot_class": iot_class,
                "integration_type": "hub",
                "version": "1.0",
            },
        ),
        built_in=False,
    )
    for kind, base in kinds.items():

        async def setup_platform(hass, entry, add, base=base) -> None:
            add([entity for entity in entities if isinstance(entity, base)])

        mock_platform(
            hass, f"{domain}.{kind}", MockPlatform(async_setup_entry=setup_platform)
        )
    HANDLERS[domain] = ConfigFlow
    mock_platform(hass, f"{domain}.config_flow")
    entry = MockConfigEntry(domain=domain, title=domain)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def entity(hass: HomeAssistant, entity_id: str) -> er.RegistryEntry:
    found = er.async_get(hass).async_get(entity_id)
    assert found, entity_id
    return found


async def ask(client, kind: str, **data) -> dict:
    await client.send_json_auto_id({"type": f"{DOMAIN}/{kind}", **data})
    return await client.receive_json()


def pair(hass: HomeAssistant, cloud: str, local: str) -> dict[str, str]:
    return {"cloud": entity(hass, cloud).id, "local": entity(hass, local).id}


def facts(entry: er.RegistryEntry) -> dict:
    """Return what the exchange may touch."""
    names = ("entity_id", "name", "icon", "area_id", "hidden_by", "disabled_by")
    return {name: getattr(entry, name) for name in names} | {
        "labels": set(entry.labels),
        "aliases": [str(a) for a in sorted(entry.aliases, key=str)],
        "options": {k: dict(v) for k, v in entry.options.items()},
    }


async def problems(hass, client, cloud: str, local: str) -> dict[str, list[str]]:
    result = await ask(client, "check", pairs=[pair(hass, cloud, local)])
    (checked,) = result["result"]["pairs"]
    found = {item["code"]: item["names"] for item in checked["problems"]}
    # What the check refuses, the command refuses too, and nothing moves.
    if found:
        before = facts(entity(hass, cloud)), facts(entity(hass, local))
        answer = await ask(client, "swap", pairs=[pair(hass, cloud, local)])
        assert answer["error"]["code"] == "problems"
        assert (facts(entity(hass, cloud)), facts(entity(hass, local))) == before
    return found


@pytest.fixture(name="lamps")
async def lamps_fixture(hass: HomeAssistant) -> tuple[Lamp, Lamp]:
    """Return the same lamp, as seen by the cloud and locally."""
    assert await async_setup_component(hass, "homeassistant", {})
    old = Lamp(CLOUD, "Reading lamp", key="bf1234567890", color=True)
    new = Lamp(LOCAL, "Smart bulb 3", key="BF:12:34:56:78:90")
    await provide(hass, CLOUD, [old])
    await provide(hass, LOCAL, [new])
    room = ar.async_get(hass).async_create("Living room")
    device = dr.async_get(hass).async_get(entity(hass, "light.reading_lamp").device_id)
    dr.async_get(hass).async_update_device(device.id, area_id=room.id)
    return old, new


async def test_everything_follows(  # noqa: PLR0915
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client, lamps
) -> None:
    """Automations, scripts, scenes, groups and rooms command the local lamp."""
    old, new = lamps
    label = lr.async_get(hass).async_create("Evening")
    registry = er.async_get(hass)
    registry.async_update_entity(
        "light.reading_lamp", labels={label.label_id}, icon="mdi:lamp"
    )
    for assistant in ("conversation", "cloud.alexa"):
        async_expose_entity(hass, assistant, "light.reading_lamp", True)
    async_expose_entity(hass, "conversation", "light.smart_bulb_3", False)
    async_should_expose(hass, "cloud.alexa", "light.smart_bulb_3")
    room = ar.async_get(hass).async_get_area_by_name("Living room")

    def action(**target) -> dict:
        return {"action": "light.turn_on", "target": target}

    targets = {
        "entity": action(entity_id="light.reading_lamp"),
        "area": action(area_id=room.id),
        "label": action(label_id=label.label_id),
        "script": {"action": "script.read"},
        "scene": {"action": "scene.turn_on", "target": {"entity_id": "scene.evening"}},
        "group": action(entity_id="light.all_lamps"),
    }
    assert await async_setup_component(
        hass, "script", {"script": {"read": {"sequence": [targets["entity"]]}}}
    )
    assert await async_setup_component(
        hass,
        "scene",
        {"scene": [{"name": "Evening", "entities": {"light.reading_lamp": "on"}}]},
    )
    helper = MockConfigEntry(
        domain="group",
        title="All lamps",
        options={
            "group_type": "light",
            "name": "All lamps",
            "entities": ["light.reading_lamp"],
            "hide_members": False,
        },
    )
    helper.add_to_hass(hass)
    assert await hass.config_entries.async_setup(helper.entry_id)
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": [
                {
                    "alias": name,
                    "triggers": {"trigger": "event", "event_type": name},
                    "actions": [item],
                }
                for name, item in targets.items()
            ]
        },
    )
    await hass.async_block_till_done()
    before = {
        name: facts(entity(hass, name))
        for name in ("light.reading_lamp", "light.smart_bulb_3")
    }

    report = await setup(hass, entry)
    (offer,) = report["swap"]["offers"]
    assert (offer["name"], offer["why"]) == ("Reading lamp", "device")
    assert (report["score"], report["counts"]["automations_cloud"]) == (50, 4)
    client = await hass_ws_client(hass)
    pairs = [{"cloud": offer["id"], "local": offer["match"]}]
    checked = (await ask(client, "check", pairs=pairs))["result"]
    assert checked["pairs"][0]["problems"] == []
    assert checked["pairs"][0]["lost"] == ["color"]

    answer = await ask(client, "swap", pairs=pairs)
    assert answer["result"] == {"done": 1, "failed": None}
    await hass.async_block_till_done()
    assert entity(hass, "light.reading_lamp").platform == LOCAL
    assert entity(hass, "light.reading_lamp_cloud").platform == CLOUD
    state = hass.states.get("light.reading_lamp")
    assert (state.name, state.attributes["icon"]) == ("Reading lamp", "mdi:lamp")
    assert hass.states.get("light.smart_bulb_3") is None

    for name in targets:
        await new.async_turn_off()
        new.orders.clear()
        hass.bus.async_fire(name)
        await hass.async_block_till_done()
        assert new.orders == ["on"], name
        assert hass.states.get("light.reading_lamp").state == "on"
    assert old.orders == []

    for assistant in ("conversation", "cloud.alexa"):
        assert async_should_expose(hass, assistant, "light.reading_lamp")
        assert not async_should_expose(hass, assistant, "light.reading_lamp_cloud")

    report = (await ask(client, "report"))["result"]
    assert (report["score"], report["counts"]["automations_cloud"]) == (100, 0)
    assert [d["name"] for d in report["devices"]] == ["Reading lamp"]
    assert report["swap"]["offers"] == report["swap"]["targets"] == []
    (done,) = report["swap"]["done"]
    assert (done["name"], done["old"]) == ("Reading lamp", "light.reading_lamp_cloud")

    assert (await ask(client, "undo", swap=done["id"]))["success"]
    await hass.async_block_till_done()
    assert before == {name: facts(entity(hass, name)) for name in before}
    assert hass.states.get("light.smart_bulb_3").name == "Smart bulb 3"
    assert entity(hass, "light.reading_lamp").platform == CLOUD
    hass.bus.async_fire("entity")
    await hass.async_block_till_done()
    assert old.orders == ["on"]


async def test_undo_survives_a_restart(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client, lamps, caplog
) -> None:
    hass.states.async_set("light.reading_lamp_cloud", "on")  # Already taken.
    await setup(hass, entry)
    client = await hass_ws_client(hass)
    pairs = [pair(hass, "light.reading_lamp", "light.smart_bulb_3")]
    assert (await ask(client, "swap", pairs=pairs))["result"]["done"] == 1
    assert await hass.config_entries.async_reload(entry.entry_id)
    (done,) = entry.runtime_data.data["swap"]["done"]
    assert done["old"] == "light.reading_lamp_cloud_2"
    # The same exchange cannot be asked for twice.
    assert (await ask(client, "swap", pairs=pairs))["error"]["code"] == "problems"
    assert (await ask(client, "undo", swap=done["id"]))["success"]
    assert (await ask(client, "undo", swap=done["id"]))["error"]["code"] == "gone"
    assert entity(hass, "light.reading_lamp").platform == CLOUD
    # Home Assistant has nothing to say about the way it was done.
    assert "Detected that custom integration 'cloud_exit'" not in caplog.text


async def test_no_way_back_once_deleted(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client, lamps
) -> None:
    """Deleting the cloud version is how the user ends the exchange."""
    await setup(hass, entry)
    client = await hass_ws_client(hass)
    pairs = [pair(hass, "light.reading_lamp", "light.smart_bulb_3")]
    await ask(client, "swap", pairs=pairs)
    er.async_get(hass).async_remove("light.reading_lamp_cloud")
    report = (await ask(client, "report"))["result"]
    assert report["swap"]["done"] == []
    assert report["score"] == 100
    assert entity(hass, "light.reading_lamp").platform == LOCAL


async def test_put_back_by_hand(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client, lamps
) -> None:
    """The journal alone proves nothing: what is in place does."""
    await setup(hass, entry)
    client = await hass_ws_client(hass)
    pairs = [pair(hass, "light.reading_lamp", "light.smart_bulb_3")]
    await ask(client, "swap", pairs=pairs)
    registry = er.async_get(hass)
    for old, new in (
        ("light.reading_lamp", "light.smart_bulb_3"),
        ("light.reading_lamp_cloud", "light.reading_lamp"),
    ):
        registry.async_update_entity(old, new_entity_id=new, hidden_by=None)
        await hass.async_block_till_done()
    report = (await ask(client, "report"))["result"]
    assert report["swap"]["done"] == []
    assert (report["score"], len(report["swap"]["offers"])) == (50, 1)
    assert (await ask(client, "swap", pairs=pairs))["result"]["done"] == 1


async def test_the_local_device_is_gone(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client, lamps
) -> None:
    await setup(hass, entry)
    client = await hass_ws_client(hass)
    pairs = [pair(hass, "light.reading_lamp", "light.smart_bulb_3")]
    await ask(client, "swap", pairs=pairs)
    er.async_get(hass).async_remove("light.reading_lamp")
    await hass.async_block_till_done()
    assert (await ask(client, "undo", swap=pairs[0]["cloud"]))["success"]
    assert entity(hass, "light.reading_lamp").platform == CLOUD


@pytest.mark.parametrize("moment", ["silent", "refused"])
async def test_a_failure_changes_nothing(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client, lamps, moment
) -> None:
    """Whatever goes wrong halfway, everything goes back to its place."""
    _, new = lamps
    await setup(hass, entry)
    client = await hass_ws_client(hass)
    names = ("light.reading_lamp", "light.smart_bulb_3")
    before = {name: facts(entity(hass, name)) for name in names}
    devices = [entity(hass, name).device_id for name in names]
    rooms = [dr.async_get(hass).async_get(item).area_id for item in devices]
    real = er.EntityRegistry.async_update_entity

    def update(self, entity_id, **changes):
        if entity_id == names[1] and changes.get("new_entity_id") == names[0]:
            if moment == "refused":
                raise ValueError
            new._attr_available = False
        return real(self, entity_id, **changes)

    with (
        patch.object(er.EntityRegistry, "async_update_entity", update),
        patch.object(swap, "ANSWER_TIMEOUT", 0.2),
    ):
        answer = await ask(client, "swap", pairs=[pair(hass, *names)])
    assert answer["result"] == {"done": 0, "failed": "failed"}
    await hass.async_block_till_done()
    assert before == {name: facts(entity(hass, name)) for name in names}
    assert rooms == [dr.async_get(hass).async_get(i).area_id for i in devices]
    assert (await ask(client, "report"))["result"]["swap"]["done"] == []


async def test_what_prevents_an_exchange(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client, lamps
) -> None:
    _, new = lamps
    await provide(hass, "fake_local_2", [Outlet("fake_local_2", "Plug")])
    await setup(hass, entry)
    client = await hass_ws_client(hass)
    names = ("light.reading_lamp", "light.smart_bulb_3")
    assert await problems(hass, client, *names) == {}
    assert await problems(hass, client, names[0], "switch.plug") == {"kind": []}
    assert await problems(hass, client, *reversed(names)) == {"gone": []}

    new._attr_available = False
    new.async_write_ha_state()
    assert hass.states.get(names[1]).state == STATE_UNAVAILABLE
    assert await problems(hass, client, *names) == {"silent": []}
    new._attr_available = True
    new.async_write_ha_state()

    twice = [pair(hass, *names), pair(hass, *names)]
    (one, _) = (await ask(client, "check", pairs=twice))["result"]["pairs"]
    assert [item["code"] for item in one["problems"]] == ["twice"]

    device = entity(hass, names[0]).device_id
    uuid = entity(hass, names[0]).id

    def aimed(alias: str, **target) -> dict:
        return {
            "alias": alias,
            "triggers": {"trigger": "event", "event_type": "x"},
            "actions": [{"action": "light.turn_on", "target": target}],
        }

    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": [
                aimed("Whole device", device_id=device),
                aimed("Local lamp", entity_id=names[1]),
                {
                    "alias": "Device action",
                    "triggers": {"trigger": "event", "event_type": "x"},
                    "actions": [
                        {
                            "device_id": device,
                            "domain": "light",
                            "entity_id": uuid,
                            "type": "turn_on",
                        }
                    ],
                },
            ]
        },
    )
    await hass.async_block_till_done()
    assert await problems(hass, client, *names) == {
        "used": ["Local lamp"],
        "device": ["Whole device"],
    }
    checked = await ask(client, "check", pairs=[pair(hass, *names)])
    assert checked["result"]["pairs"][0]["still"] == ["Device action"]


async def test_a_helper_that_follows_the_old_one(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client
) -> None:
    """A thermostat that drives a heater must not stay with the cloud version."""
    assert await async_setup_component(hass, "homeassistant", {})
    await provide(hass, CLOUD, [Outlet(CLOUD, "Heater")])
    await provide(hass, LOCAL, [Outlet(LOCAL, "Plug")])
    helper = MockConfigEntry(
        domain="generic_thermostat",
        title="Bathroom",
        options={
            "name": "Bathroom",
            "heater": "switch.heater",
            "target_sensor": "sensor.bathroom",
            "ac_mode": False,
            "cold_tolerance": 0.3,
            "hot_tolerance": 0.3,
        },
    )
    helper.add_to_hass(hass)
    assert await hass.config_entries.async_setup(helper.entry_id)
    await setup(hass, entry)
    client = await hass_ws_client(hass)
    found = await problems(hass, client, "switch.heater", "switch.plug")
    assert found == {"follows": ["Bathroom"]}


async def test_the_outlets_of_a_power_strip(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client
) -> None:
    """Each outlet keeps its name, and the strip counts until the last one."""
    assert await async_setup_component(hass, "homeassistant", {})
    keys = {"key": "strip-0001"}
    parts = ("Left", "Right")
    await provide(hass, CLOUD, [Outlet(CLOUD, "Desk", p, **keys) for p in parts])
    await provide(hass, LOCAL, [Outlet(LOCAL, "Strip", p, **keys) for p in parts])
    er.async_get(hass).async_update_entity("switch.desk_left", name="Printer")
    await hass.async_block_till_done()
    printer = hass.states.get("switch.desk_left").name
    report = await setup(hass, entry)
    # "Printer" looks like nothing on the local side: the user chooses.
    assert {o["name"]: o["why"] for o in report["swap"]["offers"]}[printer] is None
    client = await hass_ws_client(hass)

    async def exchange(name: str) -> dict:
        pairs = [pair(hass, f"switch.desk_{name}", f"switch.strip_{name}")]
        assert (await ask(client, "swap", pairs=pairs))["result"]["done"] == 1
        return (await ask(client, "report"))["result"]

    report = await exchange("left")
    assert (report["score"], len(report["swap"]["offers"])) == (50, 1)
    assert "Printer" in hass.states.get("switch.desk_left").name
    device = dr.async_get(hass).async_get(entity(hass, "switch.desk_left").device_id)
    assert (device.name, device.name_by_user) == ("Strip", None)
    report = await exchange("right")
    assert (report["score"], report["swap"]["offers"]) == (100, [])
    for done in report["swap"]["done"]:
        assert (await ask(client, "undo", swap=done["id"]))["success"]
    assert hass.states.get("switch.desk_left").name == printer
    assert entity(hass, "switch.strip_left").name is None


async def test_what_still_uses_the_cloud_is_not_forgotten(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client
) -> None:
    """The outlet was replaced, but an automation reads its power."""
    assert await async_setup_component(hass, "homeassistant", {})
    cloud = await provide(hass, CLOUD, [Outlet(CLOUD, "Washer")])
    await provide(hass, LOCAL, [Outlet(LOCAL, "Plug")])
    er.async_get(hass).async_get_or_create(
        "sensor", CLOUD, "power", config_entry=cloud, original_name="Power",
        device_id=entity(hass, "switch.washer").device_id,
        suggested_object_id="washer_power",
    )  # fmt: skip
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "alias": "Washer is done",
                "triggers": {
                    "trigger": "numeric_state",
                    "entity_id": "sensor.washer_power",
                    "below": 5,
                },
                "actions": [],
            }
        },
    )
    await setup(hass, entry)
    client = await hass_ws_client(hass)
    pairs = [pair(hass, "switch.washer", "switch.plug")]
    checked = (await ask(client, "check", pairs=pairs))["result"]["pairs"][0]
    assert checked["left"] == ["Power"]
    await ask(client, "swap", pairs=pairs)
    report = (await ask(client, "report"))["result"]
    assert report["score"] == 100
    assert report["counts"]["automations_cloud"] == 1
    assert [i["name"] for i in report["plan"]["leftovers"]] == ["Washer is done"]


async def test_only_lights_and_outlets_are_offered(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """The switch of a camera, and the one of a router, are not outlets."""
    mac = {("mac", "aa:bb:cc:dd:ee:ff")}
    cloud = await provide(
        hass,
        CLOUD,
        [Outlet(CLOUD, "Camera"), Outlet(CLOUD, "Plug", connections=mac)],
    )
    er.async_get(hass).async_get_or_create(
        "camera", CLOUD, "camera", config_entry=cloud,
        device_id=entity(hass, "switch.camera").device_id,
    )  # fmt: skip
    router = await provide(
        hass, "fake_local_router", [Outlet("fake_local_router", "x", connections=mac)]
    )
    er.async_get(hass).async_get_or_create(
        "device_tracker", "fake_local_router", "x", config_entry=router,
        device_id=next(
            e.device_id
            for e in er.async_get(hass).entities.values()
            if e.platform == "fake_local_router"
        ),
    )  # fmt: skip
    await provide(hass, LOCAL, [Outlet(LOCAL, "Real plug")])
    report = await setup(hass, entry)
    (offer,) = report["swap"]["offers"]
    assert entity(hass, offer["id"]).unique_id == "Plug"
    assert offer["match"] is None
    assert [t["name"] for t in report["swap"]["targets"]] == ["Real plug"]


async def test_administrators_only(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client, hass_admin_user, lamps
) -> None:
    await setup(hass, entry)
    client = await hass_ws_client(hass)
    pairs = [pair(hass, "light.reading_lamp", "light.smart_bulb_3")]
    hass_admin_user.groups = []
    for kind, data in {
        "check": {"pairs": pairs},
        "swap": {"pairs": pairs},
        "undo": {"swap": pairs[0]["cloud"]},
    }.items():
        assert (await ask(client, kind, **data))["error"]["code"] == "unauthorized"
    assert entity(hass, "light.reading_lamp").platform == CLOUD


@pytest.mark.parametrize(
    "pairs",
    [[], [{"cloud": "x"}], [{"cloud": "", "local": ""}], [{"cloud": 1, "local": 2}]],
)
async def test_the_commands_read_nothing_else(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client, pairs
) -> None:
    await setup(hass, entry)
    client = await hass_ws_client(hass)
    answer = await ask(client, "swap", pairs=pairs)
    assert answer["error"]["code"] == "invalid_format"
    unknown = [{"cloud": "light.a", "local": "light.b"}]
    assert (await ask(client, "swap", pairs=unknown))["error"]["code"] == "problems"


async def test_the_name_without_a_state(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client, lamps
) -> None:
    """A state that does not give the name must not rename the lamp."""
    hass.states.async_set("light.reading_lamp", "on", {})
    report = await setup(hass, entry)
    assert [o["name"] for o in report["swap"]["offers"]] == ["Reading lamp"]
    client = await hass_ws_client(hass)
    pairs = [pair(hass, "light.reading_lamp", "light.smart_bulb_3")]
    await ask(client, "swap", pairs=pairs)
    assert hass.states.get("light.reading_lamp").name == "Reading lamp"


async def test_an_automation_may_run_once(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client, lamps
) -> None:
    """The panel warns about it: the lamp seems to turn on when it changes hands."""
    for lamp in lamps:
        await lamp.async_turn_on()
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "alias": "Reading",
                "triggers": {
                    "trigger": "state",
                    "entity_id": "light.reading_lamp",
                    "to": "on",
                },
                "actions": [{"event": "reading"}],
            }
        },
    )
    await setup(hass, entry)
    runs = []
    hass.bus.async_listen("reading", runs.append)
    client = await hass_ws_client(hass)
    pairs = [pair(hass, "light.reading_lamp", "light.smart_bulb_3")]
    await ask(client, "swap", pairs=pairs)
    await hass.async_block_till_done()
    assert len(runs) <= 1


def _end(key: str, name: str, area: str | None = None, *, marks=(), unit=None) -> End:
    """Return a lamp. Those of the cloud have a key that starts with "c"."""
    reach = Reach.CLOUD if key.startswith("c") else Reach.LOCAL
    return End(
        id=key,
        entity_id=f"light.{key}",
        name=name,
        area=area,
        unit=unit or key,
        source=Source(reach.value, reach),
        marks=frozenset(marks),
    )


@pytest.mark.parametrize(
    ("ends", "expected"),
    [
        ([_end("c1", "Lamp"), _end("l1", "LAMP!")], {"c1": ("l1", "name")}),
        ([_end("c1", "Lamp", "Bedroom"), _end("l1", "Lamp", "Kitchen")], {}),
        ([_end("c1", "Lamp", "Bedroom"), _end("l1", "Lamp")], {"c1": ("l1", "name")}),
        # Two possible answers: the user chooses.
        ([_end("c1", "Lamp"), _end("l1", "Lamp"), _end("l2", "Lamp")], {}),
        ([_end("c1", "Lamp"), _end("c2", "Lamp"), _end("l1", "Lamp")], {}),
        # The serial number says more than the name.
        (
            [
                _end("c1", "Lamp", marks=["serial01"]),
                _end("l1", "Lamp"),
                _end("l2", "Other", marks=["serial01"]),
            ],
            {"c1": ("l2", "device")},
        ),
        # The address of a hub, which both lamps give, says nothing.
        (
            [
                _end("c1", "A", marks=["hub00001"]),
                _end("c2", "B", marks=["hub00001"]),
                _end("l1", "C", marks=["hub00001"]),
            ],
            {},
        ),
        # Two outlets of the same device are told apart by their name.
        (
            [
                _end("c1", "Left", unit="c"),
                _end("c2", "Right", unit="c"),
                _end("l1", "Left", unit="c"),
                _end("l2", "Right", unit="c"),
            ],
            {"c1": ("l1", "device"), "c2": ("l2", "device")},
        ),
    ],
)
def test_which_is_which(ends, expected) -> None:
    clouds = [end for end in ends if end.source.reach is Reach.CLOUD]
    locals_ = [end for end in ends if end.source.reach is Reach.LOCAL]
    assert _match(clouds, locals_) == expected
