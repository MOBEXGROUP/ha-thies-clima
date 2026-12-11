"""Diagnostics of a station."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.core import HomeAssistant
from serialx import redact_uri

from .coordinator import ThiesClimaConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ThiesClimaConfigEntry
) -> dict[str, Any]:
    """Return the settings, the counters and the latest reading."""
    coordinator = entry.runtime_data
    return {
        "device": redact_uri(coordinator.device),
        "baudrate": coordinator.baudrate,
        "model": coordinator.model.key,
        "update_interval": coordinator.interval,
        "available": coordinator.last_update_success,
        "statistics": asdict(coordinator.statistics),
        "reading": asdict(coordinator.data) if coordinator.data else None,
    }
