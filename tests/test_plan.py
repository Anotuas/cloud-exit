"""The plan, on several made-up homes, and on every brand Home Assistant knows."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from custom_components.cloud_exit.engine import (
    AutomationInfo,
    IntegrationInfo,
    Reach,
    Snapshot,
    Source,
    Unit,
    Use,
    classify,
    read_brands,
)
from custom_components.cloud_exit.plan import Planner, build_plan
import homeassistant

CORE = Path(homeassistant.__file__).parent
CATALOG = {"core": json.loads((CORE / "generated" / "integrations.json").read_text())}
HAS_CATEGORIES = '"categories"' in json.dumps(CATALOG["core"]["integration"])


def cloud(domain: str, name: str, *kinds: str, **kwargs) -> Unit:
    source = Source(domain, Reach.CLOUD)
    return Unit(name, name, None, frozenset({source}), kinds=frozenset(kinds), **kwargs)


def local(name: str) -> Unit:
    return Unit(name, name, None, frozenset({Source("zha", Reach.LOCAL)}))


def home(*units: Unit, automations=(), installed=(), has=(), found=None) -> Snapshot:
    parts = {
        domain: part
        for brand in read_brands(CATALOG).brands.values()
        for domain, part in brand.parts.items()
    }
    domains = {s.domain for u in units for s in u.sources} | set(installed)
    catalog = read_brands(CATALOG)
    catalog.discovered = found or {}
    return Snapshot(
        {
            d: IntegrationInfo(
                d, d.title(), categories=tuple(parts.get(d, {}).get("categories", ()))
            )
            for d in domains
        },
        list(units),
        list(automations),
        capabilities=set(has),
        catalog=catalog,
    )


def automation(name: str, *uses: tuple[str, str, str | None]) -> AutomationInfo:
    return AutomationInfo(
        f"automation.{name}",
        name,
        frozenset({Source(domain, Reach.CLOUD) for domain, _, _ in uses}),
        uses=frozenset({Use(*use) for use in uses}),
    )


def ids(plan: dict) -> list[str]:
    return [step["id"] for step in plan["steps"]]


def test_each_device_gets_the_route_that_suits_it(knowledge) -> None:
    """One brand, several kinds of devices: one answer cannot fit all."""
    plan = build_plan(
        home(
            cloud("ring", "Door", "binary_sensor.door"),
            cloud("ring", "Hall", "binary_sensor.motion"),
            cloud("ring", "Base", "alarm_control_panel", "siren"),
            cloud("ring", "Gate", "camera", "binary_sensor.motion", "light"),
        ),
        knowledge,
    )
    assert {s["id"]: s["devices"] for s in plan["steps"]} == {
        "ring/ring_zwave": ["Door", "Hall"],
        "ring/alarmo": ["Base"],
        "ring/local_camera": ["Gate"],
    }
    # A sensor only leaves the base once the new alarm is there to watch it.
    assert ids(plan).index("ring/alarmo") < ids(plan).index("ring/ring_zwave")
    # What is said about cameras stays with the cameras.
    assert [s["id"] for s in plan["steps"] if s["note"]] == ["ring/local_camera"]


def test_scores_add_up(knowledge) -> None:
    plan = build_plan(
        home(
            local("A"),
            local("B"),
            cloud("tuya", "C", "light"),
            cloud("nest", "D", "camera"),
        ),
        knowledge,
    )
    assert [step["local"] for step in plan["steps"]] == [3, 4]
    assert [step["score"] for step in plan["steps"]] == [75, 100]
    assert plan["score"] == 100
    assert sorted(plan["step_of"].values()) == [1, 2]


def test_automations_are_freed_once_all_their_devices_are(knowledge) -> None:
    one = ("tuya", "Lamp", "light.lamp")
    two = ("august", "Lock", "lock.door")
    plan = build_plan(
        home(
            cloud("tuya", "Lamp", "light"),
            cloud("august", "Lock", "lock"),
            automations=[
                automation("a", one),
                automation("b", one, two),
                automation("c", ("tuya", "Lamp", None)),
            ],
        ),
        knowledge,
    )
    assert [step["automations_left"] for step in plan["steps"]] == [1, 0]
    first = next(s for s in plan["steps"] if s["domain"] == "tuya")
    assert first["entities"] == [{"entity_id": "light.lamp", "automations": 2}]
    assert first["automations"] == 3
    assert first["automations_by_device"] == 1


def test_the_plan_ends_where_it_says(knowledge) -> None:
    """No automation is left over without a reason, whatever it refers to."""
    both = Unit(
        "Both",
        "Both",
        None,
        frozenset({Source("tuya", Reach.CLOUD), Source("zha", Reach.LOCAL)}),
    )
    snapshot = home(
        cloud("tuya", "Lamp", "light"),
        both,
        automations=[
            # A device that is not counted, such as the hub of the brand.
            automation("hub", ("tuya", "Not counted", "sensor.hub")),
            # A device that already works locally: see the quick win.
            automation("both", ("tuya", "Both", "light.both")),
            # An integration without any device in the plan.
            automation("other", ("august", "Not counted", "sensor.other")),
        ],
    )
    plan = build_plan(snapshot, knowledge)
    assert [step["automations_left"] for step in plan["steps"]] == [1]
    assert [item["name"] for item in plan["leftovers"]] == ["other"]
    assert plan["twins"] == [{"name": "Both", "automations": 1}]

    plan = build_plan(snapshot, knowledge, keep=ids(plan))
    assert [item["name"] for item in plan["leftovers"]] == ["hub", "other"]


@pytest.mark.parametrize(
    ("has", "words", "missing"),
    [
        (["zigbee"], "Zigbee", []),
        (["zwave"], "Z-Wave", []),
        (["matter"], "Matter", []),
        (["zwave", "zigbee"], "Zigbee", []),
        ([], "Zigbee", ["zigbee"]),
    ],
)
def test_what_to_buy_suits_the_home(knowledge, has, words, missing) -> None:
    """The search names the radio that this home has, and the kind of device."""
    units = [
        cloud("some_brand", "A", "binary_sensor.door"),
        cloud("some_brand", "B", "binary_sensor.window"),
        cloud("some_brand", "C", "binary_sensor.motion"),
    ]
    (step,) = build_plan(home(*units, has=has), knowledge)["steps"]
    assert [(i["search"]["en"], i["count"]) for i in step["route"]["shop"]] == [
        (f"{words} door window sensor", 2),
        (f"{words} motion sensor", 1),
    ]
    assert step["route"]["missing"] == missing


def test_everything_to_buy_can_be_found(knowledge) -> None:
    """Telling people to replace a device without telling what to get is no help."""
    for key, item in knowledge["alternatives"].items():
        if item["type"] == "hardware" and key != "airgradient":
            assert item.get("search") or item.get("radios"), key
    for need, item in knowledge["equipment"].items():
        assert bool(item.get("search")) is item["buy"], need


def test_one_brand_several_systems(knowledge) -> None:
    """An air conditioner, a boiler and a camera do not take the same route."""
    plan = build_plan(
        home(
            cloud("daikin_onecta", "Bedroom", "climate.cool", manufacturer="Daikin"),
            cloud("daikin_onecta", "Heating", "climate", manufacturer="Daikin"),
            cloud("daikin_onecta", "Tank", "water_heater", manufacturer="Daikin"),
            cloud("august", "Lock", "lock", manufacturer="August"),
            cloud("august", "Doorbell", "camera", manufacturer="August"),
            cloud("tuya", "Lamp", "light"),
            cloud("tuya", "Camera", "camera"),
        ),
        knowledge,
    )
    assert {s["id"]: s["devices"] for s in plan["steps"]} == {
        "daikin_onecta/daikin": ["Bedroom"],
        "daikin_onecta/daikin_altherma": ["Heating", "Tank"],
        "august/yalexs_ble": ["Lock"],
        "august/local_camera": ["Doorbell"],
        "tuya/tuya_local": ["Lamp"],
        "tuya/local_camera": ["Camera"],
    }
    altherma = next(s for s in plan["steps"] if "altherma" in s["id"])
    assert "infrared" not in str([o["id"] for o in altherma["options"]])


def test_a_step_can_be_set_aside(knowledge) -> None:
    units = [local("A"), cloud("tuya", "B", "light"), cloud("nest", "C", "camera")]
    plan = build_plan(home(*units), knowledge, keep=["nest/local_camera", "gone/x"])
    assert ids(plan) == ["tuya/tuya_local"]
    assert plan["score"] == 66
    assert [step["id"] for step in plan["kept"]] == ["nest/local_camera"]


def test_what_is_already_there_comes_first(knowledge) -> None:
    units = [cloud("tuya", "B", "light")]
    assert ids(build_plan(home(*units), knowledge)) == ["tuya/tuya_local"]
    plan = build_plan(home(*units, installed=["localtuya"]), knowledge)
    assert ids(plan) == ["tuya/localtuya"]
    assert plan["steps"][0]["route"]["installed"]


def test_found_on_the_network(knowledge) -> None:
    """Home Assistant already saw it: nothing is easier."""
    units = [cloud("netatmo", "Thermostat", "climate", manufacturer="Netatmo")]
    found = {"homekit_controller": ["Netatmo Relay 1234"]}
    (step,) = build_plan(home(*units, found=found), knowledge)["steps"]
    assert step["route"]["id"] == "homekit"
    assert step["route"]["found"] == ["Netatmo Relay 1234"]
    assert step["route"]["effort"] == 1

    # Another brand on the same network proves nothing.
    found = {"homekit_controller": ["Eve Energy"]}
    (step,) = build_plan(home(*units, found=found), knowledge)["steps"]
    assert step["route"]["found"] == []


def test_equipment_is_bought_once(knowledge) -> None:
    plan = build_plan(
        home(
            cloud("ring", "Door", "binary_sensor.door"),
            cloud("decora_wifi", "Lamp", "light", manufacturer="Leviton"),
        ),
        knowledge,
    )
    (zwave,) = [item for item in plan["equipment"] if item["id"] == "zwave"]
    assert len(zwave["steps"]) == len(
        [s for s in plan["steps"] if "zwave" in s["route"]["missing"]]
    )
    plan = build_plan(
        home(cloud("ring", "Door", "binary_sensor.door"), has=["zwave"]), knowledge
    )
    assert plan["equipment"] == []
    assert plan["steps"][0]["route"]["ready"] == ["zwave"]


@pytest.mark.parametrize("domain", ["bambu_lab", "hass_dyson", "mill", "adax"])
def test_integrations_with_two_modes(knowledge, domain) -> None:
    (step,) = build_plan(home(cloud(domain, "X", "sensor.power")), knowledge)["steps"]
    assert step["route"]["id"] == "local_mode"
    assert step["route"]["action"] == {"type": "entry", "domain": domain}
    assert step["route"]["same"]


@pytest.mark.skipif(not HAS_CATEGORIES, reason="No categories in this version")
@pytest.mark.parametrize(
    ("domain", "maker", "kind", "expected"),
    [
        ("melcloud", "Mitsubishi Electric", "climate.cool", "mitsubishi_comfort"),
        ("fujitsu_fglair", "Fujitsu", "climate.cool", "fujitsu_infrared"),
        ("some_daikin_cloud", "Daikin", "climate.cool", "daikin"),
        ("airzone_cloud", "Airzone", "climate", "airzone"),
        ("husqvarna_automower", "Husqvarna", "lawn_mower", "husqvarna_automower_ble"),
    ],
)
def test_local_integrations_of_the_same_brand(
    knowledge, domain, maker, kind, expected
) -> None:
    """Nobody has to list them: Home Assistant's catalog knows them."""
    snapshot = home(cloud(domain, "X", kind, manufacturer=maker))
    if expected not in snapshot.catalog.brand_of:
        pytest.skip("Not in this version of Home Assistant")
    unit = snapshot.units[0]
    planner = Planner(snapshot, knowledge)
    routes = planner.routes(domain, unit, planner.role(domain, unit))
    assert expected in {route.data["domain"] for route in routes}


@pytest.mark.skipif(not HAS_CATEGORIES, reason="No categories in this version")
def test_same_brand_but_another_purpose(knowledge) -> None:
    """A local television integration does not help a washing machine."""
    unit = cloud("lg_thinq", "Washer", "switch", "sensor.energy", manufacturer="LG")
    planner = Planner(home(unit), knowledge)
    assert planner.role("lg_thinq", unit) == "appliance"
    routes = planner.routes("lg_thinq", unit, "appliance")
    assert {route.id for route in routes} == {"rethink"}


KINDS = {
    "alarm_control_panel", "camera", "climate", "cover", "fan", "humidifier",
    "light", "lock", "siren", "switch", "vacuum", "valve",
}  # fmt: skip


def test_every_brand_gets_a_way_out(knowledge) -> None:
    """Try each cloud integration of Home Assistant, not a chosen few."""
    catalog = read_brands(CATALOG)
    tried, without = 0, []
    for path in sorted((CORE / "components").iterdir()):
        if not (path / "manifest.json").exists():
            continue
        manifest = json.loads((path / "manifest.json").read_text())
        if classify(path.name, manifest, knowledge, {}) is not Reach.CLOUD:
            continue
        for kind in {item.stem for item in path.iterdir()} & KINDS:
            unit = cloud(path.name, "X", kind, manufacturer=manifest["name"])
            snapshot = Snapshot(
                {
                    path.name: IntegrationInfo(
                        path.name,
                        manifest["name"],
                        categories=tuple(manifest.get("categories", ())),
                    )
                },
                [unit],
                [],
                catalog=catalog,
            )
            tried += 1
            if build_plan(snapshot, knowledge)["stuck"]:
                without.append(f"{path.name}.{kind}")
    assert tried > 150
    # Ovens and washing machines: no honest general answer.
    assert len(without) / tried < 0.1, without
