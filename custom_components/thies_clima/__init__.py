"""Thies Clima weather stations for Home Assistant."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .coordinator import ThiesClimaConfigEntry, ThiesClimaCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_migrate_entry(
    hass: HomeAssistant, entry: ThiesClimaConfigEntry
) -> bool:
    """Bring an entry of an earlier version up to date."""
    if entry.version > 1:
        # Written by a newer version of the integration.
        return False

    if entry.minor_version < 2:
        # Brightness replaces the twilight entity.
        registry = er.async_get(hass)
        twilight = registry.async_get_entity_id(
            Platform.SENSOR, DOMAIN, f"{entry.entry_id}_twilight"
        )
        if twilight is not None:
            registry.async_remove(twilight)
        hass.config_entries.async_update_entry(entry, minor_version=2)

    return True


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
