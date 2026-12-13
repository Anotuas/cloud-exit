"""Sensors for Cloud Exit.

States can be read by every Home Assistant user, so they hold counts only and
never the name of a device.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import CloudExitConfigEntry, CloudExitCoordinator

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class CloudExitSensorDescription(SensorEntityDescription):
    """Describe a Cloud Exit sensor."""

    value_fn: Callable[[dict[str, Any]], int | None]


SENSORS = (
    CloudExitSensorDescription(
        key="score",
        translation_key="score",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda report: report["score"],
    ),
    CloudExitSensorDescription(
        key="cloud_devices",
        translation_key="cloud_devices",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda report: report["counts"]["cloud"],
    ),
    CloudExitSensorDescription(
        key="cloud_automations",
        translation_key="cloud_automations",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda report: report["counts"]["automations_cloud"],
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CloudExitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    async_add_entities(
        CloudExitSensor(entry.runtime_data, description) for description in SENSORS
    )


class CloudExitSensor(CoordinatorEntity[CloudExitCoordinator], SensorEntity):
    """A figure from the report."""

    _attr_has_entity_name = True
    entity_description: CloudExitSensorDescription

    def __init__(
        self, coordinator: CloudExitCoordinator, description: CloudExitSensorDescription
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            name="Cloud Exit",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self) -> int | None:
        """Return the figure."""
        return self.entity_description.value_fn(self.coordinator.data)
