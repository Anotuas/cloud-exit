"""Coordinator for Cloud Exit."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .collect import async_collect
from .const import DOMAIN, LOGGER, UPDATE_INTERVAL
from .engine import build_report

type CloudExitConfigEntry = ConfigEntry[CloudExitCoordinator]


class CloudExitCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Recompute the report from the registries. It never uses the network."""

    config_entry: CloudExitConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: CloudExitConfigEntry,
        knowledge: dict[str, Any],
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.knowledge = knowledge

    async def _async_update_data(self) -> dict[str, Any]:
        """Build a fresh report."""
        snapshot = await async_collect(self.hass, self.knowledge)
        return build_report(snapshot, self.knowledge, dt_util.now().date().isoformat())
