"""Cloud Exit: what stops when the cloud does, and what to use instead.

The integration reads the registries. It makes no network request, offers no
action and exposes its report to administrators only. It changes one thing, when
an administrator asks for it: which device stands behind a name. See `swap.py`.
"""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import async_remove_panel
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.panel_custom import async_register_panel
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import DOMAIN, PANEL_ELEMENT, PANEL_FILE, PANEL_URL, STATIC_URL
from .coordinator import CloudExitConfigEntry, CloudExitCoordinator
from .knowledge import load_knowledge
from .swap import Swaps
from .websocket_api import async_register_commands

PLATFORMS = [Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register what must exist only once per Home Assistant run."""
    # Static files are public, so only the panel's own script is served.
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                STATIC_URL, str(Path(__file__).parent / "frontend" / PANEL_FILE), True
            )
        ]
    )
    async_register_commands(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CloudExitConfigEntry) -> bool:
    """Set up Cloud Exit."""
    knowledge = await hass.async_add_executor_job(load_knowledge)
    coordinator = CloudExitCoordinator(hass, entry, knowledge)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    integration = await async_get_integration(hass, DOMAIN)
    await async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name=PANEL_ELEMENT,
        sidebar_title="Cloud Exit",
        sidebar_icon="mdi:cloud-off-outline",
        module_url=f"{STATIC_URL}?v={integration.version}",
        config={"beta": bool(integration.version and integration.version.beta)},
        require_admin=True,
    )
    entry.async_on_unload(lambda: async_remove_panel(hass, PANEL_URL))

    async def refresh(_: HomeAssistant) -> None:
        """Refresh once every integration has loaded its devices."""
        await coordinator.async_request_refresh()

    entry.async_on_unload(async_at_started(hass, refresh))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: CloudExitConfigEntry) -> bool:
    """Unload Cloud Exit."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: CloudExitConfigEntry) -> None:
    """Forget the exchanges. The devices stay as they are."""
    await Swaps(hass).async_forget()
