"""Whether a local way suits the exact model, for several brands.

The models and firmwares are the ones that the integrations really give.
"""

from __future__ import annotations

from copy import deepcopy
from inspect import signature
import json

import pytest
import voluptuous as vol

from custom_components.cloud_exit.collect import async_collect
from custom_components.cloud_exit.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.cloud_exit.engine import Model, Reach, Source, Unit
from custom_components.cloud_exit.fit import Fit, fit, matches, plain, version
from custom_components.cloud_exit.knowledge import validate_knowledge
from custom_components.cloud_exit.plan import build_plan
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .harness import MockConfigEntry, add_device, setup
from .test_plan import home


def unit(
    domain: str, kind: str, *models: Model, through=(), name: str | None = None
) -> Unit:
    name = name or (models or through)[0].label
    source = Source(domain, Reach.CLOUD)
    return Unit(
        name,
        name,
        None,
        frozenset({source}),
        kinds=frozenset({kind}),
        models=models,
        through=tuple(through),
    )


@pytest.mark.parametrize(
    ("key", "model", "expected"),
    [
        # Air conditioners: the firmware decides for some adapters.
        ("daikin", Model("BRP069A4x", version="4_0_3"), "yes"),
        ("daikin", Model("BRP069B4x", version="1_14_88"), "yes"),
        ("daikin", Model("BRP069C4x", version="1_31_0"), "firmware"),
        ("daikin", Model("BRP069C8x", version="2_6_2"), "firmware"),
        ("daikin", Model("BRP069C8x", version="2_8_0"), "yes"),
        ("daikin", Model("BRP069C8x", version="2.10.0"), "yes"),
        ("daikin", Model("BRP069C8x"), "firmware"),
        ("daikin", Model("BRP069C5x", version="1_30_0"), "unknown"),
        # Heat pumps: two adapters that look alike, and only one is local.
        ("daikin_altherma", Model("BRP069A62", version="436CC038000"), "yes"),
        ("daikin_altherma", Model("BRP069A78", version="3.5.0"), "no"),
        ("daikin_altherma", Model("BRP069A61"), "unknown"),
        # Gateways of blinds, robots, lights, sensors, washing machines.
        ("overkiz_local", Model("TaHoma Switch"), "yes"),
        ("overkiz_local", Model("Cozytouch Sauter"), "no"),
        ("overkiz_local", Model("TaHoma Rail Din S"), "unknown"),
        ("roborock_server", Model("roborock.vacuum.a70"), "yes"),
        ("roborock_server", Model("roborock.vacuum.sc05"), "no"),
        ("bumper", Model("DEEBOT OZMO 950 Series", "yna5xi"), "yes"),
        ("bumper", Model("DEEBOT T80 OMNI", "9eamof"), "no"),
        ("govee_light_local", Model("H6061"), "yes"),
        ("govee_light_local", Model("H0001"), "unknown"),
        ("airthings_ble", Model("Wave Plus"), "yes"),
        ("nibe", Model("F730 CU 3x400V"), "yes"),
        ("ecoflow_ble", Model("DELTA_2"), "yes"),
        ("rethink", Model("RAC_056905_WW (AC)"), "yes"),
    ],
)
def test_published_lists(knowledge, key, model, expected) -> None:
    fits = knowledge["alternatives"][key]["fits"]
    assert fit(fits, unit("cloudy", "sensor", model)).state == expected


def test_matching() -> None:
    assert matches("SMO S40*", Model("SMO-S40"))
    assert matches("Delta 2", Model("DELTA 2"))
    # A longer name is another model, unless the list says "and the like".
    assert not matches("Delta 2", Model("DELTA 2 Max"))
    assert not matches("Q5", Model("Q5+"))
    assert not matches("BRP069A62", Model(None, None))
    assert matches("yna5xi", Model("Any name", "yna5xi"))
    assert plain("BRP069-C4x") == plain("brp069c4X")


def test_firmwares_that_cannot_be_compared() -> None:
    assert version("1_28_0") == version("v1.28.0") == (1, 28, 0)
    assert version("2.10.0") > version("2.8.0")
    for text in (None, "", "436CC038000", "12", "2.8.0-beta", "unknown"):
        assert version(text) is None
    fits = {"firmware": {"X1": "2.0.0"}}
    found = fit(fits, unit("cloudy", "light", Model("X1", version="436CC038000")))
    assert found == Fit("firmware", "X1", None, "2.0.0")


def test_what_connects_the_device(knowledge) -> None:
    """A tank or a blind says nothing: its adapter or its gateway does."""
    fits = knowledge["alternatives"]["daikin_altherma"]["fits"]
    adapter = Model("BRP069A78", "Altherma")
    tank = unit("daikin_onecta", "water_heater", through=[adapter])
    assert fit(fits, tank) == Fit("no", "BRP069A78")
    # The model of the device itself goes first.
    both = unit("daikin_onecta", "water_heater", Model("BRP069A62"), through=[adapter])
    assert fit(fits, both) == Fit("yes", "BRP069A62")
    assert fit(fits, unit("daikin_onecta", "light", name="Any")) == Fit("unknown")


def test_a_way_that_does_not_suit_is_left_out(knowledge) -> None:
    """One brand, three homes: the answer depends on the adapter."""

    def plan(model: Model, kind: str) -> dict:
        devices = home(unit("daikin_onecta", kind, model, name="Device"))
        (step,) = build_plan(devices, knowledge)["steps"]
        return step

    wired = plan(Model("BRP069A62"), "climate")
    assert wired["id"] == "daikin_onecta/daikin_altherma"
    assert [f["state"] for f in wired["route"]["fits"]] == ["yes"]
    assert wired["ruled_out"] == []

    wireless = plan(Model("BRP069A78", version="3.5.0"), "climate")
    assert wireless["id"] == "daikin_onecta/espaltherma"
    assert "daikin_altherma" not in {o["id"] for o in wireless["options"]}
    (out,) = wireless["ruled_out"]
    assert out["models"] == ["BRP069A78"]
    assert out["source"].startswith("https://")

    old = plan(Model("BRP069C4x", version="1_28_0"), "climate.cool")
    assert old["id"] == "daikin_onecta/daikin"
    assert old["route"]["effort"] == 2  # No longer "a setting".
    (verdict,) = old["route"]["fits"]
    assert (verdict["version"], verdict["wanted"]) == ("1_28_0", "2.8.0")
    assert not {"daikin_altherma", "espaltherma"} & {o["id"] for o in old["options"]}


@pytest.mark.parametrize("model", ["BRP069A62", "BRP069A78", "DRGATEWAYAA"])
def test_a_heat_pump_that_cools_is_not_an_air_conditioner(knowledge, model) -> None:
    device = unit("daikin_onecta", "climate.cool", Model(model))
    (step,) = build_plan(home(device), knowledge)["steps"]
    assert step["roles"] == [{"id": "heating", "count": 1}]
    ways = {step["route"]["id"], *(option["id"] for option in step["options"])}
    assert not {"daikin", "faikout", "climate_ir", "catalog_daikin_infrared"} & ways


def test_devices_of_the_same_brand_part_ways(knowledge) -> None:
    """Two robots, two blinds: each one follows what its own model allows."""
    plan = build_plan(
        home(
            unit("ecovacs", "vacuum", Model("DEEBOT OZMO 950", "yna5xi")),
            unit("ecovacs", "vacuum", Model("DEEBOT T80 OMNI", "9eamof")),
        ),
        knowledge,
    )
    ways = {name: s for s in plan["steps"] for name in s["devices"]}
    assert ways["DEEBOT OZMO 950"]["route"]["id"] == "bumper"
    assert ways["DEEBOT T80 OMNI"]["route"]["id"] != "bumper"
    assert ways["DEEBOT T80 OMNI"]["ruled_out"][0]["models"] == ["DEEBOT T80 OMNI"]


def test_the_model_is_shown_even_without_a_list(knowledge) -> None:
    """To compare it with the guide, for any brand."""
    for domain, kind in (("tado", "climate"), ("miele", "switch"), ("august", "lock")):
        device = unit(domain, kind, Model("Model 7"))
        (step,) = build_plan(home(device), knowledge)["steps"]
        routes = [step["route"], *step["options"]]
        assert {"unknown"} == {f["state"] for r in routes for f in r["fits"]}, domain
        assert {"Model 7"} == {f["model"] for r in routes for f in r["fits"]}, domain


def test_lists_are_checked(knowledge) -> None:
    for change in (
        {"yes": ["X1"], "no": ["x-1"]},  # The same model, twice.
        {"yes": ["*"]},  # Everything.
        {"yes": []},
        {},
        {"firmware": {"X1": "latest"}},
        {"yes": ["X1"], "source": "http://example.com"},
    ):
        wrong = deepcopy(knowledge)
        about = {"en": "Check.", "fr": "Vérifiez."}
        wrong["alternatives"]["nibe"]["fits"] = {
            "source": "https://example.com",
            "about": about,
            **change,
        }
        with pytest.raises(vol.Invalid):
            validate_knowledge(wrong)


async def test_models_in_a_real_home(
    hass: HomeAssistant, entry: MockConfigEntry, knowledge
) -> None:
    """The adapter has a model, the dock hangs from it, the router is wrong."""
    mac = {(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:ff")}
    # Before 2026.8, both share one entry, and the last one gives the model.
    add_device(hass, "unifi", "Client", connections=mac, model="Phone")
    robot = add_device(
        hass,
        "ecovacs",
        "Robot",
        connections=mac,
        model="DEEBOT T80 OMNI",
        model_id="9eamof",
        sw_version="1.15.0",
    )
    if "via_device_id" in signature(dr.DeviceRegistry.async_get_or_create).parameters:
        above = {"via_device_id": robot.id}
    else:
        above = {"via_device": next(iter(robot.identifiers))}
    add_device(hass, "ecovacs", "Dock", **above)
    await setup(hass, entry)

    units = {u.name: u for u in (await async_collect(hass, knowledge)).units}
    model = Model("DEEBOT T80 OMNI", "9eamof", "1.15.0")
    assert units["Robot"].models == (model,)
    assert units["Robot"].through == ()
    assert units["Dock"].models == ()
    assert units["Dock"].through == (model,)

    found = json.dumps(await async_get_config_entry_diagnostics(hass, entry))
    assert "T80" not in found and "9eamof" not in found
