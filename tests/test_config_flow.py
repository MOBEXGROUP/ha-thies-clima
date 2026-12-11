"""Tests for the config flow."""

from __future__ import annotations

import asyncio

from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_DEVICE, CONF_MODEL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.thies_clima import connection
from custom_components.thies_clima.const import (
    CONF_BAUDRATE,
    CONF_UPDATE_INTERVAL,
    DOMAIN,
)

from . import telegrams
from .fake_station import FakeStation

pytestmark = pytest.mark.usefixtures("usb")

TEMPERATURE = "sensor.clima_sensor_d_temperature"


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


async def _loaded_entry(
    hass: HomeAssistant, station: FakeStation, entry: MockConfigEntry
) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await station.connected()
    station.send(telegrams.CALM)
    async with asyncio.timeout(5):
        while hass.states.get(TEMPERATURE).state != "7.1":
            await asyncio.sleep(0.01)


async def test_reconfigure_moves_the_station_to_another_port(
    hass: HomeAssistant, station: FakeStation, entry: MockConfigEntry
) -> None:
    """The entry reads from the new port and keeps its entities."""
    await _loaded_entry(hass, station, entry)
    entity_id_before = er.async_get(hass).async_get(TEMPERATURE).id
    other = FakeStation()
    await other.start()

    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"

    configure = hass.async_create_task(
        hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_DEVICE: other.url, CONF_BAUDRATE: "19200"}
        )
    )
    await other.connected()
    other.send(telegrams.NIGHT)
    async with asyncio.timeout(5):
        result = await configure
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {
        CONF_MODEL: "clima_sensor_d",
        CONF_DEVICE: other.url,
        CONF_BAUDRATE: 19200,
    }

    await hass.async_block_till_done()
    async with asyncio.timeout(5):
        while hass.states.get(TEMPERATURE).state != "-3.4":
            other.send(telegrams.NIGHT)
            await asyncio.sleep(0.02)
    assert er.async_get(hass).async_get(TEMPERATURE).id == entity_id_before
    await other.stop()


async def test_reconfigure_keeps_the_old_port_when_the_new_one_fails(
    hass: HomeAssistant, station: FakeStation, entry: MockConfigEntry
) -> None:
    """A port that cannot be opened is reported; the station is read again."""
    await _loaded_entry(hass, station, entry)
    connections = station.connections

    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_DEVICE: "nosuchscheme://x", CONF_BAUDRATE: "9600"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    assert entry.data[CONF_DEVICE] == station.url

    async with asyncio.timeout(5):
        while station.connections == connections:
            await asyncio.sleep(0.01)
    await station.connected()
    async with asyncio.timeout(5):
        while hass.states.get(TEMPERATURE).state != "-3.4":
            station.send(telegrams.NIGHT)
            await asyncio.sleep(0.02)


async def test_reconfigure_refuses_the_port_of_another_station(
    hass: HomeAssistant, station: FakeStation, entry: MockConfigEntry
) -> None:
    """Two entries never share a port."""
    second = MockConfigEntry(
        domain=DOMAIN,
        title="Clima Sensor D",
        data={
            CONF_MODEL: "clima_sensor_d",
            CONF_DEVICE: "socket://192.0.2.10:4001",
            CONF_BAUDRATE: 9600,
        },
    )
    second.add_to_hass(hass)

    result = await second.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_DEVICE: station.url, CONF_BAUDRATE: "9600"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert second.data[CONF_DEVICE] == "socket://192.0.2.10:4001"


async def test_options_set_the_update_interval(
    hass: HomeAssistant, station: FakeStation, entry: MockConfigEntry
) -> None:
    """Saving the options reloads the entry with the new interval."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_UPDATE_INTERVAL: 30}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    assert entry.options == {CONF_UPDATE_INTERVAL: 30}
    assert entry.runtime_data.interval == 30
