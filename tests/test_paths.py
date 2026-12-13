"""How a device is really reached, when several integrations describe it.

Each test is a family of cases, with more than one brand, so that no rule is
written for a single home.
"""

from __future__ import annotations

from inspect import signature

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .harness import (
    MockConfigEntry,
    MockModule,
    add_device,
    mock_integration,
    setup,
)

MAC = {(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:ff")}


def reaches(report: dict) -> dict[str, str]:
    return {device["name"]: device["reach"] for device in report["devices"]}


def causes(report: dict) -> list[str]:
    return [item["domain"] for item in report["integrations"]]


def track(hass: HomeAssistant, domain: str, device: dr.DeviceEntry) -> None:
    """Let an integration say whether the device is connected to the network."""
    entry = hass.config_entries.async_entries(domain)[0]
    er.async_get(hass).async_get_or_create(
        "device_tracker", domain, "client", config_entry=entry, device_id=device.id
    )


@pytest.mark.parametrize("router", ["unifi", "fritz", "netgear", "livebox"])
@pytest.mark.parametrize("domain", ["ring", "ezviz", "home_connect"])
async def test_a_router_is_not_a_way_to_reach_a_device(
    hass: HomeAssistant, entry: MockConfigEntry, router: str, domain: str
) -> None:
    """It shares the MAC address, and can block the device, not control it."""
    if router == "livebox":  # A community integration, without categories.
        manifest = {"iot_class": "local_polling", "version": "1.0"}
        mock_integration(hass, MockModule(router, partial_manifest=manifest), False)
    add_device(hass, domain, "Cloud device", connections=MAC)
    client = add_device(
        hass, router, "Cloud device", connections=MAC, identifiers=set()
    )
    track(hass, router, client)
    report = await setup(hass, entry)
    assert reaches(report) == {"Cloud device": "cloud"}
    assert causes(report) == [domain]


async def test_an_unlisted_router_is_recognised(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """It tells whether the device is home, which is what routers do."""
    manifest = {"iot_class": "local_polling", "version": "1.0"}
    mock_integration(hass, MockModule("new_router", partial_manifest=manifest), False)
    add_device(hass, "ring", "Doorbell", connections=MAC)
    track(hass, "new_router", add_device(hass, "new_router", "x", connections=MAC))
    assert list(reaches(await setup(hass, entry)).values()) == ["cloud"]


async def test_network_clients_are_not_devices(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """A laptop seen by the router does not count. The router itself does."""
    laptop = add_device(hass, "unifi", "Laptop", connections=MAC, identifiers=set())
    track(hass, "unifi", laptop)
    add_device(hass, "unifi", "Access point")
    assert reaches(await setup(hass, entry)) == {"Access point": "local"}


async def test_a_local_integration_still_wins(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    add_device(hass, "ezviz", "Camera", connections=MAC)
    add_device(hass, "onvif", "Camera", connections=MAC)
    track(hass, "unifi", add_device(hass, "unifi", "Camera", connections=MAC))
    assert reaches(await setup(hass, entry)) == {"Camera": "local"}


async def test_an_add_on_is_not_a_way_to_reach_a_device(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """It borrows the identity of the device to add its own entities."""
    manifest = {"iot_class": "local_polling", "version": "1.0"}
    mock_integration(hass, MockModule("energy_addon", partial_manifest=manifest), False)
    add_device(hass, "tuya", "Plug")
    add_device(hass, "energy_addon", "Plug", identifiers={("tuya", "plug")})
    assert reaches(await setup(hass, entry)) == {"Plug": "cloud"}


@pytest.mark.parametrize(
    ("device", "reach", "cause"),
    [
        # Local bridges, whatever the brand of the device behind them.
        (("zigbee2mqtt_0x00158d0001", "Tuya"), "local", []),
        (("zigbee2mqtt_0x00158d0002", "Aqara"), "local", []),
        (("zwavejs2mqtt_0xabc_node4", "Ring"), "local", []),
        # Bridges that sign in to a vendor's cloud.
        (("5c475e000000", "Ring"), "cloud", ["ring"]),
        (("01234567890123", "MyElectricalData"), "cloud", ["myelectricaldata"]),
        # Local for some devices, cloud for others.
        (("gv2mqtt-1234", "Govee"), "unknown", []),
        # Not listed: Home Assistant only knows the cloud for these brands...
        (("noah_123", "Growatt"), "unknown", []),
        (("shark_1", "Blink"), "unknown", []),
        # ...but a local access for these ones, or nothing at all.
        (("shelly_1", "Shelly"), "local", []),
        (("my-own-sensor", "Homemade"), "local", []),
        (("my-other-sensor", None), "local", []),
    ],
)
async def test_devices_behind_mqtt(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    device: tuple[str, str | None],
    reach: str,
    cause: list[str],
) -> None:
    """MQTT is local, what feeds it may not be."""
    add_device(
        hass,
        "mqtt",
        "Thing",
        identifiers={("mqtt", device[0])},
        manufacturer=device[1],
    )
    report = await setup(hass, entry)
    assert reaches(report) == {"Thing": reach}
    assert causes(report) == cause


@pytest.mark.parametrize(
    ("bridge", "manufacturer", "reach"),
    [
        ("homebridge.io", "Ring", "cloud"),
        ("homebridge.io", "SimpliSafe", "unknown"),
        ("scrypted.app", "Blink", "unknown"),
        ("homebridge.io", "Shelly", "local"),
        # These speak HomeKit themselves, so they are local.
        (None, "ecobee", "local"),
        ("Signify", "Signify", "local"),
    ],
)
async def test_devices_behind_homekit(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    bridge: str | None,
    manufacturer: str,
    reach: str,
) -> None:
    kind = "homekit_controller:accessory-id"
    via = {}
    if bridge:
        parent = add_device(
            hass,
            "homekit_controller",
            "Bridge",
            identifiers={(kind, "1")},
            manufacturer=bridge,
        )
        new = (
            "via_device_id"
            in signature(dr.async_get(hass).async_get_or_create).parameters
        )
        via = {"via_device_id": parent.id} if new else {"via_device": (kind, "1")}
    add_device(
        hass,
        "homekit_controller",
        "Thing",
        identifiers={(kind, "2")},
        manufacturer=manufacturer,
        **via,
    )
    assert reaches(await setup(hass, entry))["Thing"] == reach


async def test_apps_that_only_write_statistics(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """They bring no entity, only an energy history. Other apps do not count."""
    hassio = MockConfigEntry(domain="hassio")
    hassio.add_to_hass(hass)
    for slug, name in (("cf6b56a3_linky", "Linky"), ("a0d7b954_grafana", "Grafana")):
        dr.async_get(hass).async_get_or_create(
            config_entry_id=hassio.entry_id,
            identifiers={("hassio", slug)},
            name=name,
            entry_type=dr.DeviceEntryType.SERVICE,
        )
    report = await setup(hass, entry)
    assert reaches(report) == {"Linky": "cloud"}
    assert report["devices"][0]["via"] == ["Linky (ha-linky)"]
    assert "teleinfo" in [a["id"] for a in report["integrations"][0]["alternatives"]]


async def test_bridged_devices_in_automations(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    from homeassistant.setup import async_setup_component  # noqa: PLC0415

    add_device(hass, "mqtt", "Siren", identifiers={("mqtt", "1")}, manufacturer="Ring")
    config = {
        "alias": "Alert",
        "triggers": [{"trigger": "event", "event_type": "x"}],
        "actions": [
            {"action": "switch.turn_on", "target": {"entity_id": "switch.siren"}}
        ],
    }
    assert await async_setup_component(hass, "automation", {"automation": [config]})
    await hass.async_block_till_done()
    report = await setup(hass, entry)
    assert [(a["status"], a["causes"]) for a in report["automations"]] == [
        ("cloud", ["ring"])
    ]


async def test_the_bridge_is_named(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """People look for MQTT in their settings, and for Ring in the report."""
    add_device(hass, "mqtt", "Door", identifiers={("mqtt", "1")}, manufacturer="Ring")
    report = await setup(hass, entry)
    assert report["devices"][0]["via"] == ["Ring (MQTT)"]
    assert report["paths"] == [
        {"domain": "ring", "through": "mqtt", "reach": "cloud", "devices": 1}
    ]


@pytest.mark.parametrize(
    ("kind", "suggested"), [("alarm_control_panel", True), ("camera", False)]
)
async def test_an_alternative_only_for_some_devices(
    hass: HomeAssistant, entry: MockConfigEntry, kind: str, suggested: bool
) -> None:
    """Do not talk about alarm sensors to someone who only has a doorbell."""
    device = add_device(hass, "ring", "Ring device")
    er.async_get(hass).async_get_or_create(
        kind,
        "ring",
        "other",
        config_entry=hass.config_entries.async_entries("ring")[0],
        device_id=device.id,
    )
    report = await setup(hass, entry)
    found = [a["id"] for a in report["integrations"][0]["alternatives"]]
    assert ("ring_zwave" in found) is suggested
