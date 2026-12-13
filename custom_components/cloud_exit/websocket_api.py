"""WebSocket command used by the panel."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    """Register the commands."""
    websocket_api.async_register_command(hass, ws_report)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/report",
        vol.Optional("keep", default=list): vol.All(
            [vol.All(str, vol.Length(max=200))], vol.Length(max=200)
        ),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_report(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Send a fresh report. Device names are in it, so administrators only."""
    entries = hass.config_entries.async_entries(DOMAIN)
    if not entries or entries[0].state is not ConfigEntryState.LOADED:
        connection.send_error(msg["id"], "not_loaded", "Cloud Exit is not loaded")
        return
    coordinator = entries[0].runtime_data
    await coordinator.async_refresh()
    if not coordinator.last_update_success:
        connection.send_error(
            msg["id"], "update_failed", "The report failed, see the log"
        )
        return
    keep = msg["keep"]
    connection.send_result(
        msg["id"], coordinator.report(keep) if keep else coordinator.data
    )
