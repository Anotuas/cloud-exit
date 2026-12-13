"""Fixtures for the Cloud Exit tests."""

from __future__ import annotations

import pytest

from custom_components.cloud_exit.const import DOMAIN
from custom_components.cloud_exit.knowledge import load_knowledge

from .harness import MockConfigEntry


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations: None) -> None:
    """Load integrations from custom_components."""


@pytest.fixture(name="knowledge", scope="session")
def knowledge_fixture() -> dict:
    """Return the shipped knowledge base."""
    return load_knowledge()


@pytest.fixture(name="entry")
def entry_fixture() -> MockConfigEntry:
    """Return a Cloud Exit config entry."""
    return MockConfigEntry(domain=DOMAIN, title="Cloud Exit", data={})
