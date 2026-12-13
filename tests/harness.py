"""Test helpers of Home Assistant, whichever package provides them.

Home Assistant publishes `pytest-homeassistant` itself since 2026. Older
versions are covered by `pytest-homeassistant-custom-component`.
"""

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

try:
    from pytest_homeassistant.common import (
        MockConfigEntry,
        MockModule,
        MockPlatform,
        mock_integration,
        mock_platform,
    )
except ImportError:
    from pytest_homeassistant_custom_component.common import (
        MockConfigEntry,
        MockModule,
        MockPlatform,
        mock_integration,
        mock_platform,
    )

__all__ = [
    "MockConfigEntry",
    "MockModule",
    "MockPlatform",
    "add_device",
    "mock_integration",
    "mock_platform",
    "setup",
]


def add_device(hass: HomeAssistant, domain: str, name: str, **kwargs) -> dr.DeviceEntry:
    """Add a device with a switch, provided by an integration."""
    entry = next(iter(hass.config_entries.async_entries(domain)), None)
    if entry is None:
        entry = MockConfigEntry(domain=domain, data=kwargs.pop("data", {}))
        entry.add_to_hass(hass)
    slug = name.lower().replace(" ", "_")
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        name=name,
        **{"identifiers": {(domain, slug)}, **kwargs},
    )
    er.async_get(hass).async_get_or_create(
        "switch", domain, slug, config_entry=entry, device_id=device.id,
        suggested_object_id=slug,
    )  # fmt: skip
    return device


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> dict:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry.runtime_data.data
