"""WebSocket commands used by the panel."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN
from .coordinator import CloudExitCoordinator
from .pairs import eligible
from .swap import SwapError

_ID = vol.All(str, vol.Length(min=1, max=64))
_PAIRS = vol.All(
    [{vol.Required("cloud"): _ID, vol.Required("local"): _ID}],
    vol.Length(min=1, max=50),
)


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    """Register the commands."""
    for command in (ws_report, ws_check, ws_swap, ws_undo):
        websocket_api.async_register_command(hass, command)


async def _refreshed(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> CloudExitCoordinator | None:
    """Return the coordinator with fresh data, or answer with an error."""
    entries = hass.config_entries.async_entries(DOMAIN)
    if not entries or entries[0].state is not ConfigEntryState.LOADED:
        connection.send_error(msg["id"], "not_loaded", "Cloud Exit is not loaded")
        return None
    coordinator: CloudExitCoordinator = entries[0].runtime_data
    await coordinator.async_refresh()
    if not coordinator.last_update_success:
        connection.send_error(
            msg["id"], "update_failed", "The report failed, see the log"
        )
        return None
    return coordinator


def _check(
    coordinator: CloudExitCoordinator, msg: dict[str, Any]
) -> list[dict[str, Any]]:
    """Check the exchanges that were asked for."""
    return coordinator.swaps.async_check(
        [(pair["cloud"], pair["local"]) for pair in msg["pairs"]],
        eligible(coordinator.snapshot, coordinator.knowledge),
    )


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
    if coordinator := await _refreshed(hass, connection, msg):
        keep = msg["keep"]
        connection.send_result(
            msg["id"], coordinator.report(keep) if keep else coordinator.data
        )


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/check", vol.Required("pairs"): _PAIRS}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_check(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Tell what an exchange would change. Nothing is written."""
    if coordinator := await _refreshed(hass, connection, msg):
        connection.send_result(
            msg["id"],
            {
                "pairs": _check(coordinator, msg),
                "homekit": bool(hass.config_entries.async_entries("homekit")),
            },
        )


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/swap", vol.Required("pairs"): _PAIRS}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_swap(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Put local devices in the place of their cloud versions.

    Everything is checked again, whatever the panel said. One problem is enough
    to change nothing at all.
    """
    if not (coordinator := await _refreshed(hass, connection, msg)):
        return
    if any(item["problems"] for item in _check(coordinator, msg)):
        connection.send_error(msg["id"], "problems", "Something has changed")
        return
    done = 0
    try:
        for pair in msg["pairs"]:
            await coordinator.swaps.async_swap((pair["cloud"], pair["local"]))
            done += 1
    except SwapError as err:
        connection.send_result(msg["id"], {"done": done, "failed": err.code})
        return
    connection.send_result(msg["id"], {"done": done, "failed": None})


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/undo", vol.Required("swap"): _ID}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_undo(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Put a cloud device back in its place."""
    if coordinator := await _refreshed(hass, connection, msg):
        try:
            await coordinator.swaps.async_undo(msg["swap"])
        except SwapError as err:
            connection.send_error(msg["id"], err.code, "The device was not put back")
            return
        connection.send_result(msg["id"])
