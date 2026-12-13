"""Tests for the knowledge base and its validation."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
import voluptuous as vol

from custom_components.cloud_exit.engine import Reach, classify
from custom_components.cloud_exit.knowledge import validate_knowledge
import homeassistant


def test_shipped_knowledge_is_valid(knowledge) -> None:
    assert len(knowledge["integrations"]) > 50
    used = {a for i in knowledge["integrations"].values() for a in i["alternatives"]}
    assert used == set(knowledge["alternatives"])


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
