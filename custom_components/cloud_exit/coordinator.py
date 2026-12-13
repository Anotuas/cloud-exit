"""Coordinator for Cloud Exit."""

from __future__ import annotations

from collections.abc import Collection
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .collect import async_collect
from .const import DOMAIN, LOGGER, UPDATE_INTERVAL
from .engine import Snapshot
from .report import build_report

type CloudExitConfigEntry = ConfigEntry[CloudExitCoordinator]


class CloudExitCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Recompute the report from the registries. It never uses the network."""

    config_entry: CloudExitConfigEntry
    snapshot: Snapshot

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
        self.snapshot = await async_collect(self.hass, self.knowledge)
        return self.report()

    def report(self, keep: Collection[str] = ()) -> dict[str, Any]:
        """Build the report, without the steps that the user set aside."""
        today = dt_util.now().date().isoformat()
        return build_report(self.snapshot, self.knowledge, today, keep)
