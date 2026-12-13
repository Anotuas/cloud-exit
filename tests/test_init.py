"""Tests against a running Home Assistant."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

import pytest

from custom_components.cloud_exit.const import DOMAIN, PANEL_URL
from custom_components.cloud_exit.diagnostics import (
    async_get_config_entry_diagnostics,
)
from homeassistant import config_entries
from homeassistant.components.frontend import DATA_PANELS
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.loader import async_get_integration
from homeassistant.setup import async_setup_component

from .harness import (
    MockConfigEntry,
    MockModule,
    add_device,
    mock_integration,
    setup,
)


async def test_config_flow_needs_no_input(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {}
    await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_empty_home(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    report = await setup(hass, entry)
    assert report["score"] is None
    assert hass.states.get("sensor.cloud_exit_independence_score").state == "unknown"


async def test_report(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    kitchen = ar.async_get(hass).async_create("Kitchen")
    plug = add_device(hass, "tuya", "Cloud Plug")
    dr.async_get(hass).async_update_device(plug.id, area_id=kitchen.id)
    add_device(hass, "zha", "Zigbee Plug")
    add_device(hass, "overkiz", "Shutter", data={"api_type": "local"})
    add_device(hass, "mobile_app", "My Phone")
    add_device(hass, "met", "Weather", entry_type=dr.DeviceEntryType.SERVICE)

    report = await setup(hass, entry)
    assert report["counts"]["local"] == 2
    assert report["counts"]["cloud"] == 1
    assert report["score"] == 66
    assert {d["name"]: (d["reach"], d["area"]) for d in report["devices"]} == {
        "Cloud Plug": ("cloud", "Kitchen"),
        "Zigbee Plug": ("local", None),
        "Shutter": ("local", None),
    }
    tuya = report["integrations"][0]
    assert (tuya["domain"], tuya["name"], tuya["custom"]) == ("tuya", "Tuya", False)
    assert hass.states.get("sensor.cloud_exit_independence_score").state == "66"


async def test_skipped_entities(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Disabled items, trackers and diagnostics do not make a device count."""
    entity_reg = er.async_get(hass)
    for index, changes in enumerate(
        ({"disabled_by": er.RegistryEntryDisabler.USER},
         {"entity_category": er.EntityCategory.DIAGNOSTIC})
    ):  # fmt: skip
        add_device(hass, "tuya", f"Device {index}")
        entity_reg.async_update_entity(f"switch.device_{index}", **changes)
    tuya = hass.config_entries.async_entries("tuya")[0]
    entity_reg.async_get_or_create("device_tracker", "tuya", "phone", config_entry=tuya)
    report = await setup(hass, entry)
    assert report["devices"] == []


async def test_custom_and_broken_integrations(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Any custom integration works, even without an iot_class or a manifest."""
    mock_integration(
        hass,
        MockModule("odd_brand", partial_manifest={"iot_class": "cloud_polling"}),
        False,
    )
    mock_integration(hass, MockModule("no_class"), False)
    for domain in ("odd_brand", "no_class", "removed_integration"):
        add_device(hass, domain, f"{domain} device")
    report = await setup(hass, entry)
    assert {d["name"]: d["reach"] for d in report["devices"]} == {
        "odd_brand device": "cloud",
        "no_class device": "unknown",
    }
    assert report["integrations"][0]["custom"]
    assert len(report["plan"]["steps"]) == 1


async def test_automations_through_scripts_groups_and_areas(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    kitchen = ar.async_get(hass).async_create("Kitchen")
    plug = add_device(hass, "tuya", "Cloud Plug")
    dr.async_get(hass).async_update_device(plug.id, area_id=kitchen.id)
    add_device(hass, "zha", "Zigbee Plug")
    assert await async_setup_component(
        hass, "group", {"group": {"plugs": {"entities": ["switch.cloud_plug"]}}}
    )
    target = {"entity_id": "switch.cloud_plug"}
    turn_on = {"action": "switch.turn_on"}
    assert await async_setup_component(
        hass,
        "script",
        {"script": {"lights": {"sequence": [{**turn_on, "target": target}]}}},
    )
    trigger = {"trigger": "state", "entity_id": "switch.zigbee_plug"}

    def automation(alias: str, *actions: dict, **extra) -> dict:
        return {
            "alias": alias,
            "triggers": [trigger],
            "actions": list(actions),
            **extra,
        }

    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": [
                automation("direct", {**turn_on, "target": target}),
                automation("device", {**turn_on, "target": {"device_id": plug.id}}),
                automation(
                    "script",
                    {
                        "action": "script.turn_on",
                        "target": {"entity_id": "script.lights"},
                    },
                ),
                automation(
                    "group", {**turn_on, "target": {"entity_id": "group.plugs"}}
                ),
                automation("area", {**turn_on, "target": {"area_id": kitchen.id}}),
                automation(
                    "safe", {**turn_on, "target": {"entity_id": "switch.zigbee_plug"}}
                ),
                automation("off", {**turn_on, "target": target}, initial_state=False),
            ]
        },
    )
    await hass.async_block_till_done()
    report = await setup(hass, entry)
    assert {a["name"]: a["status"] for a in report["automations"]} == {
        "direct": "cloud",
        "device": "cloud",
        "script": "cloud",
        "group": "cloud",
        "area": "maybe",
        "safe": "local",
    }


@pytest.mark.parametrize(
    ("members", "status"),
    [
        (["switch.cloud_plug"], "cloud"),
        ("switch.cloud_plug", "cloud"),
        ([None, 3], "local"),
        (42, "local"),
        (None, "local"),
    ],
)
async def test_any_group_attribute(
    hass: HomeAssistant, entry: MockConfigEntry, members, status
) -> None:
    """An integration that fills the attribute its own way breaks nothing."""
    add_device(hass, "tuya", "Cloud Plug")
    hass.states.async_set("light.odd_group", "on", {"entity_id": members})
    action = {"action": "light.turn_on", "target": {"entity_id": "light.odd_group"}}
    trigger = {"trigger": "event", "event_type": "odd"}
    config = {"alias": "odd", "triggers": [trigger], "actions": [action]}
    assert await async_setup_component(hass, "automation", {"automation": [config]})
    await hass.async_block_till_done()
    report = await setup(hass, entry)
    assert [a["status"] for a in report["automations"]] == [status]


async def test_websocket_is_for_admins_only(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_ws_client,
    hass_read_only_access_token: str,
) -> None:
    add_device(hass, "tuya", "Cloud Plug")
    await setup(hass, entry)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "cloud_exit/report"})
    response = await client.receive_json()
    assert response["success"]
    assert response["result"]["score"] == 0

    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json_auto_id({"type": "cloud_exit/report"})
    response = await client.receive_json()
    assert not response["success"]
    assert response["error"]["code"] == "unauthorized"


async def test_a_step_set_aside_over_the_websocket(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client
) -> None:
    add_device(hass, "tuya", "Cloud Plug")
    report = await setup(hass, entry)
    (step,) = report["plan"]["steps"]
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "cloud_exit/report", "keep": [step["id"]]})
    plan = (await client.receive_json())["result"]["plan"]
    assert plan["steps"] == []
    assert [kept["id"] for kept in plan["kept"]] == [step["id"]]
    # The choice of one user changes nothing for the sensors or for the others.
    assert entry.runtime_data.data["plan"]["kept"] == []

    for keep in (["x" * 201], ["x"] * 201, "x", [1]):
        await client.send_json_auto_id({"type": "cloud_exit/report", "keep": keep})
        response = await client.receive_json()
        assert response["error"]["code"] == "invalid_format"


async def test_what_the_plan_reads(
    hass: HomeAssistant, entry: MockConfigEntry, freezer
) -> None:
    """Kinds, silent devices and what automations use, from the registries."""
    entity_reg = er.async_get(hass)
    add_device(hass, "some_brand", "Heat Pump")
    add_device(hass, "some_brand", "Front Door")
    some_brand = hass.config_entries.async_entries("some_brand")[0]
    mock_integration(
        hass, MockModule("some_brand", partial_manifest={"iot_class": "cloud_push"})
    )
    for device in dr.async_entries_for_config_entry(
        dr.async_get(hass), some_brand.entry_id
    ):
        entity_reg.async_remove(f"switch.{device.name.lower().replace(' ', '_')}")
        domain, extra = (
            ("climate", {"capabilities": {"hvac_modes": ["off", "cool"]}})
            if device.name == "Heat Pump"
            else ("binary_sensor", {"original_device_class": "door"})
        )
        entity_reg.async_get_or_create(
            domain, "some_brand", device.id, config_entry=some_brand,
            device_id=device.id, suggested_object_id=domain, **extra,
        )  # fmt: skip
    hass.states.async_set("climate.climate", "unavailable")
    hass.states.async_set("binary_sensor.binary_sensor", "unavailable")
    freezer.tick(timedelta(minutes=20))
    # This one has only just stopped, as when Home Assistant starts.
    hass.states.async_set("binary_sensor.binary_sensor", "on")
    hass.states.async_set("binary_sensor.binary_sensor", "unavailable")
    action = {"action": "climate.turn_off", "target": {"entity_id": "climate.climate"}}
    config = {
        "alias": "A",
        "triggers": [{"trigger": "event", "event_type": "a"}],
        "actions": [action],
    }
    assert await async_setup_component(hass, "automation", {"automation": [config]})
    await hass.async_block_till_done()

    report = await setup(hass, entry)
    assert {d["name"]: d["silent"] for d in report["devices"]} == {
        "Heat Pump": True,
        "Front Door": False,
    }
    assert report["counts"]["silent"] == 1
    steps = {s["devices"][0]: s for s in report["plan"]["steps"]}
    assert steps["Heat Pump"]["roles"] == [{"id": "air_conditioner", "count": 1}]
    assert steps["Front Door"]["roles"] == [{"id": "contact", "count": 1}]
    assert steps["Heat Pump"]["entities"] == [
        {"entity_id": "climate.climate", "automations": 1}
    ]


async def test_discovered_devices_show_up_in_the_plan(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Home Assistant lists what it found on the network. Only that list is read."""
    add_device(hass, "netatmo", "Thermostat", manufacturer="Netatmo")
    netatmo = hass.config_entries.async_entries("netatmo")[0]
    device = add_device(hass, "netatmo", "Thermostat", manufacturer="Netatmo")
    er.async_get(hass).async_get_or_create(
        "climate", "netatmo", "t", config_entry=netatmo, device_id=device.id
    )

    def flow(source: str, name: str) -> dict:
        context = {"source": source, "title_placeholders": {"name": name}}
        return {"handler": "homekit_controller", "context": context}

    flows = [flow("zeroconf", "Netatmo Relay"), flow("user", "Netatmo typed by hand")]
    with patch.object(hass.config_entries.flow, "async_progress", return_value=flows):
        report = await setup(hass, entry)
    (step,) = report["plan"]["steps"]
    assert step["route"]["id"] == "homekit"
    assert step["route"]["found"] == ["Netatmo Relay"]
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert "Relay" not in str(diagnostics)
    assert diagnostics["plan"][0]["found"] == 1


@pytest.mark.parametrize(
    ("country", "shop"),
    [
        ("FR", "https://www.amazon.fr/s?k="),
        ("AT", "https://www.amazon.de/s?k="),
        ("GB", "https://www.amazon.co.uk/s?k="),
        ("KE", "https://www.amazon.com/s?k="),
        (None, "https://www.amazon.com/s?k="),
    ],
)
async def test_the_shop_follows_the_country(
    hass: HomeAssistant, entry: MockConfigEntry, country, shop
) -> None:
    hass.config.country = country
    report = await setup(hass, entry)
    assert report["plan"]["shop"] == {"name": "Amazon", "url": shop}


async def test_names_and_secrets_stay_in_the_admin_report(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    secret = "s3cr3t-token"  # noqa: S105
    add_device(hass, "tuya", "Bedroom of Alice", data={"token": secret})
    report = await setup(hass, entry)
    assert secret not in str(report)
    diagnostics = str(await async_get_config_entry_diagnostics(hass, entry))
    assert "Alice" not in diagnostics
    for state in hass.states.async_all("sensor"):
        assert "Alice" not in str(state.as_dict())


@pytest.mark.parametrize(
    ("version", "beta"), [("0.2.0-beta.1", True), ("0.2.0", False)]
)
async def test_panel_says_when_it_is_a_beta(
    hass: HomeAssistant, entry: MockConfigEntry, version, beta
) -> None:
    integration = await async_get_integration(hass, DOMAIN)
    with patch.dict(integration.manifest, {"version": version}):
        await setup(hass, entry)
    panel = hass.data[DATA_PANELS][PANEL_URL]
    assert panel.config["beta"] is beta
    assert panel.require_admin


async def test_static_path_serves_the_panel_only(
    hass: HomeAssistant, entry: MockConfigEntry, hass_client_no_auth
) -> None:
    await setup(hass, entry)
    client = await hass_client_no_auth()
    response = await client.get("/cloud_exit_static/cloud-exit-panel.js")
    assert response.status == 200
    for path in ("/cloud_exit_static/", "/cloud_exit_static/../data/knowledge.json"):
        assert (await client.get(path)).status in (403, 404)


async def test_unload_and_reload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await setup(hass, entry)
    assert "cloud-exit" in hass.data["frontend_panels"]
    assert hass.data["frontend_panels"]["cloud-exit"].require_admin
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert "cloud-exit" not in hass.data["frontend_panels"]
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert "cloud-exit" in hass.data["frontend_panels"]


async def test_registry_is_untouched(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    add_device(hass, "tuya", "Cloud Plug")
    tuya = hass.config_entries.async_entries("tuya")[0]
    before = dr.async_entries_for_config_entry(dr.async_get(hass), tuya.entry_id)
    await setup(hass, entry)
    after = dr.async_entries_for_config_entry(dr.async_get(hass), tuya.entry_id)
    assert len(before) == 1
    assert [d.modified_at for d in before] == [d.modified_at for d in after]


async def test_device_reached_by_two_integrations_counts_once(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """One local path is enough, whatever way the registry stores the device."""
    mac = {(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:ff")}
    kitchen = ar.async_get(hass).async_create("Kitchen")
    add_device(hass, "tuya", "Vendor name", connections=mac)
    local = add_device(hass, "zha", "Local name", connections=mac)
    dr.async_get(hass).async_update_device(
        local.id, area_id=kitchen.id, name_by_user="Plug"
    )
    add_device(hass, "tuya", "Other plug")
    report = await setup(hass, entry)
    assert [(d["name"], d["area"], d["reach"]) for d in report["devices"]] == [
        ("Other plug", None, "cloud"),
        ("Plug", "Kitchen", "local"),
    ]


@pytest.mark.skipif(
    not hasattr(dr, "async_entries_for_parent_device"),
    reason="Child devices need Home Assistant 2026.9",
)
async def test_parts_of_a_device_count_once(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    strip = add_device(hass, "tuya", "Power strip")
    tuya = hass.config_entries.async_entries("tuya")[0]
    for index in range(3):
        outlet = dr.async_get(hass).async_get_or_create_child(
            config_entry_id=tuya.entry_id,
            identifiers={("tuya", f"outlet_{index}")},
            name=f"Outlet {index}",
            parent_device_id=strip.id,
        )
        er.async_get(hass).async_get_or_create(
            "switch", "tuya", f"o{index}", config_entry=tuya, device_id=outlet.id
        )
    report = await setup(hass, entry)
    assert [d["name"] for d in report["devices"]] == ["Power strip"]
