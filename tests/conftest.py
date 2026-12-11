"""Fixtures for the Thies Clima tests."""

from __future__ import annotations

from collections.abc import AsyncIterator

from homeassistant.const import CONF_DEVICE, CONF_MODEL
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant.common import MockConfigEntry, MockModule, mock_integration

from custom_components.thies_clima import connection, const
from custom_components.thies_clima.const import (
    CONF_BAUDRATE,
    CONF_UPDATE_INTERVAL,
    DOMAIN,
)

from .fake_station import FakeStation


@pytest.fixture
async def station(socket_enabled: None) -> AsyncIterator[FakeStation]:
    """Run a stand-in for a station."""
    fake = FakeStation()
    await fake.start()
    yield fake
    await fake.stop()


@pytest.fixture
def usb(hass: HomeAssistant) -> None:
    """Stand in for the usb integration, which serves the serial port selector."""
    mock_integration(hass, MockModule("usb"))


@pytest.fixture
def short_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let a silent station and a reconnect take a moment instead of seconds."""
    monkeypatch.setattr(connection, "STALE_AFTER", 0.3)
    monkeypatch.setattr(const, "RECONNECT_DELAY_MIN", 0.05)
    monkeypatch.setattr(const, "RECONNECT_DELAY_MAX", 0.1)


@pytest.fixture
def entry(hass: HomeAssistant, station: FakeStation) -> MockConfigEntry:
    """Add a config entry for the station that passes on every telegram."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Clima Sensor D",
        data={
            CONF_MODEL: "clima_sensor_d",
            CONF_DEVICE: station.url,
            CONF_BAUDRATE: 9600,
        },
        options={CONF_UPDATE_INTERVAL: 0},
    )
    config_entry.add_to_hass(hass)
    return config_entry
