"""Thies Clima weather stations for Home Assistant."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import ThiesClimaConfigEntry, ThiesClimaCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ThiesClimaConfigEntry) -> bool:
    """Start reading the station."""
    coordinator = ThiesClimaCoordinator(hass, entry)
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator.async_start()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ThiesClimaConfigEntry) -> bool:
    """Stop reading; the background task ends with the entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
