"""Measurements of a station."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import LIGHT_LUX, PERCENTAGE, UnitOfSpeed, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import ThiesClimaConfigEntry, ThiesClimaCoordinator
from .entity import ThiesClimaEntity
from .telegram import Reading


@dataclass(frozen=True, kw_only=True)
class ThiesClimaSensorDescription(SensorEntityDescription):
    """A measurement and where it sits in a reading."""

    value_fn: Callable[[Reading], float | None]


SENSORS: tuple[ThiesClimaSensorDescription, ...] = (
    ThiesClimaSensorDescription(
        key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda reading: reading.temperature,
    ),
    ThiesClimaSensorDescription(
        key="humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda reading: reading.humidity,
    ),
    ThiesClimaSensorDescription(
        key="wind_speed",
        device_class=SensorDeviceClass.WIND_SPEED,
        native_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda reading: reading.wind_speed,
    ),
    ThiesClimaSensorDescription(
        key="brightness",
        translation_key="brightness",
        device_class=SensorDeviceClass.ILLUMINANCE,
        native_unit_of_measurement=LIGHT_LUX,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda reading: reading.brightness,
    ),
    ThiesClimaSensorDescription(
        key="brightness_east",
        translation_key="brightness_east",
        device_class=SensorDeviceClass.ILLUMINANCE,
        native_unit_of_measurement=LIGHT_LUX,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda reading: reading.brightness_east,
    ),
    ThiesClimaSensorDescription(
        key="brightness_south",
        translation_key="brightness_south",
        device_class=SensorDeviceClass.ILLUMINANCE,
        native_unit_of_measurement=LIGHT_LUX,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda reading: reading.brightness_south,
    ),
    ThiesClimaSensorDescription(
        key="brightness_west",
        translation_key="brightness_west",
        device_class=SensorDeviceClass.ILLUMINANCE,
        native_unit_of_measurement=LIGHT_LUX,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda reading: reading.brightness_west,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ThiesClimaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the measurements of the station."""
    async_add_entities(
        ThiesClimaSensor(entry.runtime_data, description) for description in SENSORS
    )


class ThiesClimaSensor(ThiesClimaEntity, SensorEntity):
    """A measurement of a station."""

    entity_description: ThiesClimaSensorDescription

    def __init__(
        self,
        coordinator: ThiesClimaCoordinator,
        description: ThiesClimaSensorDescription,
    ) -> None:
        """Remember which measurement this is."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        """Return the measurement of the latest telegram."""
        return self.entity_description.value_fn(self.coordinator.data)
