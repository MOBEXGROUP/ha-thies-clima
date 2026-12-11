"""Flags of a station."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import ThiesClimaConfigEntry, ThiesClimaCoordinator
from .entity import ThiesClimaEntity
from .telegram import Reading


@dataclass(frozen=True, kw_only=True)
class ThiesClimaBinarySensorDescription(BinarySensorEntityDescription):
    """A flag and where it sits in a reading."""

    value_fn: Callable[[Reading], bool | None]


BINARY_SENSORS: tuple[ThiesClimaBinarySensorDescription, ...] = (
    ThiesClimaBinarySensorDescription(
        key="precipitation",
        translation_key="precipitation",
        device_class=BinarySensorDeviceClass.MOISTURE,
        value_fn=lambda reading: reading.precipitation,
    ),
    ThiesClimaBinarySensorDescription(
        key="heating",
        translation_key="heating",
        device_class=BinarySensorDeviceClass.RUNNING,
        entity_category=EntityCategory.DIAGNOSTIC,
        # The heating switches often, which fills the history of the entity.
        entity_registry_enabled_default=False,
        value_fn=lambda reading: reading.heating,
    ),
    ThiesClimaBinarySensorDescription(
        key="supply_voltage_low",
        translation_key="supply_voltage_low",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda reading: reading.supply_voltage_low,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ThiesClimaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the flags of the station."""
    async_add_entities(
        ThiesClimaBinarySensor(entry.runtime_data, description)
        for description in BINARY_SENSORS
    )


class ThiesClimaBinarySensor(ThiesClimaEntity, BinarySensorEntity):
    """A flag of a station."""

    entity_description: ThiesClimaBinarySensorDescription

    def __init__(
        self,
        coordinator: ThiesClimaCoordinator,
        description: ThiesClimaBinarySensorDescription,
    ) -> None:
        """Remember which flag this is."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        """Return the flag of the latest telegram."""
        return self.entity_description.value_fn(self.coordinator.data)
