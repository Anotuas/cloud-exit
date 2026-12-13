"""Tests for the rules, without Home Assistant."""

from __future__ import annotations

import pytest

from custom_components.cloud_exit.engine import (
    AutomationInfo,
    IntegrationInfo,
    Reach,
    Snapshot,
    Source,
    Unit,
    build_report,
    classify,
    compute_score,
)

TUYA = Source("tuya", Reach.CLOUD)
ZHA = Source("zha", Reach.LOCAL)
MET = Source("met", Reach.ONLINE)


def unit(name: str, *sources: Source, **kwargs) -> Unit:
    return Unit(name, name, None, frozenset(sources), **kwargs)


def snapshot(units=(), automations=(), capabilities=(), extra=()) -> Snapshot:
    names = {"tuya": "Tuya", "zha": "Zigbee", "met": "Met.no", "newbrand": "New Brand"}
    domains = {s.domain for u in units for s in u.sources} | set(extra)
    return Snapshot(
        {d: IntegrationInfo(d, names.get(d, d)) for d in domains},
        list(units),
        list(automations),
        capabilities=set(capabilities),
    )


@pytest.mark.parametrize(
    ("domain", "manifest", "expected"),
    [
        ("tuya", {"iot_class": "cloud_push", "integration_type": "hub"}, Reach.CLOUD),
        ("zha", {"iot_class": "local_polling", "integration_type": "hub"}, Reach.LOCAL),
        (
            "met",
            {"iot_class": "cloud_polling", "integration_type": "service"},
            Reach.ONLINE,
        ),
        (
            "thread",
            {"iot_class": "local_polling", "integration_type": "service"},
            Reach.IGNORED,
        ),
        (
            "group",
            {"iot_class": "calculated", "integration_type": "helper"},
            Reach.IGNORED,
        ),
        (
            "renault",
            {"iot_class": "cloud_polling", "integration_type": "hub"},
            Reach.ONLINE,
        ),
        (
            "mobile_app",
            {"iot_class": "local_push", "integration_type": "device"},
            Reach.IGNORED,
        ),
        ("some_custom", {}, Reach.UNKNOWN),
        ("lg_infrared", {"iot_class": "assumed_state"}, Reach.LOCAL),
    ],
)
def test_classify(knowledge, domain, manifest, expected) -> None:
    assert classify(domain, manifest, knowledge) is expected


@pytest.mark.parametrize(
    ("manifest", "expected"),
    [
        ({"iot_class": "cloud_polling", "categories": ["finance"]}, Reach.ONLINE),
        (
            {
                "iot_class": "cloud_polling",
                "categories": ["vehicles_transport.cars_evs"],
            },
            Reach.ONLINE,
        ),
        (
            {"iot_class": "cloud_polling", "categories": ["security_safety.cameras"]},
            Reach.CLOUD,
        ),
        ({"iot_class": "local_polling", "categories": ["weather_alerts"]}, Reach.LOCAL),
        ({"connectivity": ["cloud"]}, Reach.CLOUD),
        ({"connectivity": ["bluetooth", "network"]}, Reach.LOCAL),
        ({"connectivity": ["bluetooth", "cloud"]}, Reach.UNKNOWN),
    ],
)
def test_classify_unlisted_integrations(knowledge, manifest, expected) -> None:
    """What integrations declare is enough, they do not have to be listed."""
    assert classify("never_heard_of_it", manifest, knowledge) is expected


def test_classify_hybrid_integrations_from_their_settings(knowledge) -> None:
    manifest = {"iot_class": "local_polling", "integration_type": "hub"}
    assert (
        classify("overkiz", manifest, knowledge, {"api_type": "local"}) is Reach.LOCAL
    )
    assert (
        classify("overkiz", manifest, knowledge, {"api_type": "cloud"}) is Reach.CLOUD
    )
    assert classify("overkiz", manifest, knowledge, {}) is Reach.CLOUD
    manifest = {"iot_class": "cloud_push", "integration_type": "hub"}
    assert classify("ecovacs", manifest, knowledge, {}) is Reach.CLOUD
    manifest = {"iot_class": "local_polling", "integration_type": "hub"}
    for domain in ("mill", "adax"):
        data = {"connection_type": "Cloud"}
        assert classify(domain, manifest, knowledge, data) is Reach.CLOUD
        data = {"connection_type": "Local"}
        assert classify(domain, manifest, knowledge, data) is Reach.LOCAL
    manifest = {"iot_class": "cloud_push", "integration_type": "hub"}
    data = {"override_rest_url": "https://bumper"}
    assert classify("ecovacs", manifest, knowledge, data) is Reach.LOCAL


@pytest.mark.parametrize(
    ("local", "cloud", "expected"),
    [(0, 0, None), (5, 0, 100), (0, 5, 0), (999, 1, 99), (1, 2, 33)],
)
def test_score(local, cloud, expected) -> None:
    assert compute_score(local, cloud) == expected


def test_one_local_path_is_enough(knowledge) -> None:
    report = build_report(snapshot([unit("Plug", TUYA, ZHA)]), knowledge, "2026-12-13")
    assert report["score"] == 100
    assert report["integrations"] == []


def test_online_services_do_not_change_the_score(knowledge) -> None:
    report = build_report(
        snapshot([unit("Lamp", ZHA), unit("Weather", MET)]), knowledge, "2026-12-13"
    )
    assert report["score"] == 100
    assert [d["name"] for d in report["devices"]] == ["Lamp"]


def test_gain_and_automations(knowledge) -> None:
    units = [unit("A", TUYA), unit("B", ZHA), unit("C", ZHA), unit("D", ZHA)]
    automations = [
        AutomationInfo("automation.a", "A", frozenset({TUYA, ZHA})),
        AutomationInfo("automation.b", "B", frozenset({ZHA}), frozenset({TUYA})),
        AutomationInfo("automation.c", "C", frozenset({MET})),
        AutomationInfo("automation.d", "D", frozenset({ZHA})),
    ]
    report = build_report(snapshot(units, automations), knowledge, "2026-12-13")
    assert report["score"] == 75
    (tuya,) = report["integrations"]
    assert (tuya["devices"], tuya["automations"], tuya["gain"]) == (1, 1, 25)
    assert [a["status"] for a in report["automations"]] == [
        "cloud",
        "maybe",
        "online",
        "local",
    ]
    assert report["counts"]["automations_cloud"] == 1


def test_alternatives_start_with_what_is_installed(knowledge) -> None:
    units = [unit("A", TUYA)]
    report = build_report(snapshot(units), knowledge, "2026-12-13")
    efforts = [a["effort"] for a in report["integrations"][0]["alternatives"]]
    assert efforts == sorted(efforts)

    report = build_report(
        snapshot(units, capabilities=["zigbee"], extra=["localtuya"]),
        knowledge,
        "2026-12-13",
    )
    alternatives = report["integrations"][0]["alternatives"]
    assert alternatives[0]["id"] == "localtuya"
    assert alternatives[0]["installed"]
    zigbee = next(a for a in alternatives if a["id"] == "zigbee_direct")
    assert zigbee["ready"] == ["zigbee"]
    assert zigbee["missing"] == []
    assert zigbee["action"] is None
    assert alternatives[0]["action"] == {"type": "setup", "domain": "localtuya"}
    tuya_local = next(a for a in alternatives if a["id"] == "tuya_local")
    assert tuya_local["action"] == {
        "type": "install",
        "repository": "make-all/tuya-local",
    }


def test_unlisted_integration_is_reported_as_unknown(knowledge) -> None:
    source = Source("newbrand", Reach.CLOUD)
    report = build_report(snapshot([unit("A", source)]), knowledge, "2026-12-13")
    (item,) = report["integrations"]
    assert not item["known"]
    assert item["alternatives"] == []


def test_shutdown_notices(knowledge) -> None:
    ecobee = Source("ecobee", Reach.CLOUD)
    units = [
        unit("Nest", Source("nest", Reach.CLOUD)),
        unit("Plug", Source("wemo", Reach.LOCAL)),
        unit("Thermostat", ecobee, manufacturer="ecobee", model="Premium"),
    ]
    report = build_report(snapshot(units), knowledge, "2026-12-13")
    assert [(s["id"], s["past"]) for s in report["shutdowns"]] == [
        ("nest_app_2027", False),
        ("wemo_2026", True),
    ]
    units.append(unit("Hall", ecobee, manufacturer="ecobee Inc.", model="Switch+"))
    report = build_report(snapshot(units), knowledge, "2026-12-13")
    assert "ecobee_switch_2027" in [s["id"] for s in report["shutdowns"]]
