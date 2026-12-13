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
from .swap import Swaps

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
        self.swaps = Swaps(hass)

    async def _async_setup(self) -> None:
        """Read which devices have already been exchanged."""
        await self.swaps.async_load()

    async def _async_update_data(self) -> dict[str, Any]:
        """Build a fresh report."""
        self.snapshot = await async_collect(
            self.hass, self.knowledge, self.swaps.replaced, self.swaps.replacing
        )
        return self.report()

    def report(self, keep: Collection[str] = ()) -> dict[str, Any]:
        """Build the report, without the steps that the user set aside."""
        today = dt_util.now().date().isoformat()
        report = build_report(self.snapshot, self.knowledge, today, keep)
        report["swap"]["done"] = [
            {**item, "integration": self.name_of(item["domain"])}
            for item in self.swaps.async_list()
        ]
        return report

    def name_of(self, domain: str) -> str:
        """Return the name of an integration."""
        info = self.snapshot.integrations.get(domain)
        return info.name if info else domain
