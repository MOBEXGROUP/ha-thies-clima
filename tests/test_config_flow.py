"""Tests for the config flow."""

from __future__ import annotations

import asyncio

from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_DEVICE, CONF_MODEL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.thies_clima import connection
from custom_components.thies_clima.const import CONF_BAUDRATE, DOMAIN

from . import telegrams
from .fake_station import FakeStation

pytestmark = pytest.mark.usefixtures("usb")


def _input(station: FakeStation) -> dict[str, str]:
    return {
        CONF_MODEL: "clima_sensor_d",
        CONF_DEVICE: station.url,
        CONF_BAUDRATE: "9600",
    }


async def test_creates_an_entry_once_a_telegram_arrives(
    hass: HomeAssistant, station: FakeStation
) -> None:
    """The flow waits for a valid telegram and stores the settings."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}

    configure = hass.async_create_task(
        hass.config_entries.flow.async_configure(result["flow_id"], _input(station))
    )
    await station.connected()
    station.send(telegrams.CALM)
    async with asyncio.timeout(5):
        result = await configure

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Clima Sensor D"
    assert result["data"] == {
        CONF_MODEL: "clima_sensor_d",
        CONF_DEVICE: station.url,
        CONF_BAUDRATE: 9600,
    }


async def test_silent_port(
    hass: HomeAssistant, station: FakeStation, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A port without telegrams is reported and can be corrected."""
    monkeypatch.setattr(connection, "STALE_AFTER", 0.2)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], _input(station)
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "no_telegram"}


async def test_port_that_cannot_be_opened(
    hass: HomeAssistant, station: FakeStation
) -> None:
    """A port that does not exist is reported."""
    user_input = _input(station)
    await station.stop()
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**user_input, CONF_DEVICE: "nosuchscheme://x"}
    )
    assert result["errors"] == {"base": "cannot_connect"}


async def test_port_is_configured_only_once(
    hass: HomeAssistant, station: FakeStation, entry: MockConfigEntry
) -> None:
    """A second entry for the same port is refused."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], _input(station)
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
