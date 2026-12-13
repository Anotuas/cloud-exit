"""Tests for the knowledge base and its validation."""

from __future__ import annotations

import copy
import json
from pathlib import Path
import re

import pytest
import voluptuous as vol

from custom_components.cloud_exit.engine import Reach, classify
from custom_components.cloud_exit.knowledge import validate_knowledge
from custom_components.cloud_exit.plan import STANDARD_ROUTES
import homeassistant


def test_shipped_knowledge_is_valid(knowledge) -> None:
    assert len(knowledge["integrations"]) > 50
    used = {a for i in knowledge["integrations"].values() for a in i["alternatives"]}
    used |= {a for role in knowledge["roles"] for a in role["replace"]}
    used |= {*STANDARD_ROUTES.values(), "local_mode"}
    assert used == set(knowledge["alternatives"])


def test_risky_routes_carry_a_warning(knowledge) -> None:
    """Moving an alarm leaves the home without protection if it is done badly."""
    for key, item in knowledge["alternatives"].items():
        if {"alarm", "smoke", "siren"} & set(item.get("roles", ())):
            assert item.get("warning"), key


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "http://example.com",
        "//example.com",
        "https://user:pass@example.com",
        "data:text/html,x",
        "https://",
        "",
    ],
)
def test_unsafe_links_are_rejected(knowledge, url) -> None:
    broken = copy.deepcopy(knowledge)
    broken["alternatives"]["matter"]["url"] = url
    with pytest.raises(vol.Invalid):
        validate_knowledge(broken)


def test_unknown_alternative_is_rejected(knowledge) -> None:
    broken = copy.deepcopy(knowledge)
    broken["integrations"]["tuya"]["alternatives"] = ["does_not_exist"]
    with pytest.raises(vol.Invalid):
        validate_knowledge(broken)


def test_missing_translation_is_rejected(knowledge) -> None:
    broken = copy.deepcopy(knowledge)
    del broken["alternatives"]["matter"]["setup"]["fr"]
    with pytest.raises(vol.Invalid):
        validate_knowledge(broken)


def test_no_integration_for_devices_is_left_out(knowledge) -> None:
    """Check every integration that ships with Home Assistant, not a chosen few.

    MQTT calls itself a service. The first beta left out its devices for that.
    """
    kinds = {
        "alarm_control_panel", "climate", "cover", "fan", "humidifier", "light",
        "lock", "siren", "switch", "vacuum", "valve", "water_heater",
    }  # fmt: skip
    missed = []
    for path in (Path(homeassistant.__file__).parent / "components").iterdir():
        if not (path / "manifest.json").exists():
            continue
        manifest = json.loads((path / "manifest.json").read_text())
        if manifest.get("integration_type") in {
            "entity",
            "hardware",
            "helper",
            "system",
        }:
            continue
        platforms = {item.stem for item in path.iterdir()} & kinds
        if len(platforms) < 3 or path.name in {"demo", "kitchen_sink"}:
            continue
        if classify(path.name, manifest, knowledge) in {Reach.IGNORED, Reach.UNKNOWN}:
            missed.append(path.name)
    assert missed == []


def test_bridge_without_integration_is_rejected(knowledge) -> None:
    broken = copy.deepcopy(knowledge)
    broken["bridges"][0]["integration"] = "not_there"
    with pytest.raises(vol.Invalid):
        validate_knowledge(broken)


def test_shop_links_are_plain_searches(knowledge) -> None:
    """No tag and no tracking: only the words are added."""
    shop = knowledge["shop"]
    for url in (shop["default"], *shop["countries"].values()):
        assert re.fullmatch(r"https://www\.amazon\.[a-z.]+/s\?k=", url), url
