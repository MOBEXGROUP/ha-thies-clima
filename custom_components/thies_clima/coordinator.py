"""Keeps the connection to a station and hands out its readings."""

from __future__ import annotations

import asyncio

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_DEVICE, CONF_MODEL
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from serialx import SerialException

from . import connection, const
from .connection import Statistics
from .const import CONF_BAUDRATE, DOMAIN, LOGGER
from .telegram import MODELS, Model, Reading

type ThiesClimaConfigEntry = ConfigEntry[ThiesClimaCoordinator]


class ThiesClimaCoordinator(DataUpdateCoordinator[Reading]):
    """Reads the station for as long as the config entry is loaded."""

    config_entry: ThiesClimaConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ThiesClimaConfigEntry) -> None:
        """Take the port and the model from the config entry."""
        super().__init__(hass, LOGGER, config_entry=entry, name=DOMAIN)
        self.device: str = entry.data[CONF_DEVICE]
        self.baudrate: int = entry.data[CONF_BAUDRATE]
        self.model: Model = MODELS[entry.data[CONF_MODEL]]
        self.statistics = Statistics()
        # No reading has arrived yet.
        self.last_update_success = False

    def async_start(self) -> None:
        """Start reading in the background."""
        self.config_entry.async_create_background_task(
            self.hass, self._async_run(), f"{DOMAIN} reader"
        )

    async def _async_run(self) -> None:
        """Read the station and open the port again whenever it fails."""
        delay = const.RECONNECT_DELAY_MIN
        while True:
            received = self.statistics.valid_telegrams
            try:
                await connection.read_station(
                    self.device,
                    self.baudrate,
                    self.model,
                    self.async_set_updated_data,
                    self.statistics,
                )
            except (OSError, SerialException) as err:
                self.statistics.last_error = repr(err)
                LOGGER.debug("Reading %s failed: %r", self.device, err)
                # Logs the error once and marks the entities unavailable.
                self.async_set_update_error(err)

            if self.statistics.valid_telegrams > received:
                delay = const.RECONNECT_DELAY_MIN
            await asyncio.sleep(delay)
            delay = min(delay * 2, const.RECONNECT_DELAY_MAX)
