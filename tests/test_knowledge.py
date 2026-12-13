"""Tests for the knowledge base and its validation."""

from __future__ import annotations

import copy

import pytest
import voluptuous as vol

from custom_components.cloud_exit.knowledge import validate_knowledge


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
