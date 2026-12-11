"""Tests for the entities and their availability."""

from __future__ import annotations

import asyncio

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.thies_clima.const import CONF_UPDATE_INTERVAL, DOMAIN
from custom_components.thies_clima.diagnostics import (
    async_get_config_entry_diagnostics,
)

from . import telegrams
from .fake_station import FakeStation

pytestmark = pytest.mark.usefixtures("usb")

TEMPERATURE = "sensor.clima_sensor_d_temperature"
WIND = "sensor.clima_sensor_d_wind_speed"
HEATING = "binary_sensor.clima_sensor_d_heating"
# Home Assistant shows wind speed in km/h; the station sends 4.3 m/s.
WINDY_KMH = "15.48"


def _data(station: FakeStation) -> dict[str, object]:
    return {"model": "clima_sensor_d", "device": station.url, "baudrate": 9600}


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


async def _wait_for(hass: HomeAssistant, entity_id: str, state: str) -> None:
    async with asyncio.timeout(5):
        while hass.states.get(entity_id).state != state:
            await asyncio.sleep(0.01)


def _states(hass: HomeAssistant) -> dict[str, str]:
    return {
        state.entity_id.split(".", 1)[1].removeprefix("clima_sensor_d_"): state.state
        for state in hass.states.async_all()
    }


async def test_entities_follow_the_telegrams(
    hass: HomeAssistant, station: FakeStation, entry: MockConfigEntry
) -> None:
    """Every telegram updates the entities."""
    await _setup(hass, entry)
    assert hass.states.get(TEMPERATURE).state == STATE_UNAVAILABLE

    await station.connected()
    station.send(telegrams.CALM)
    await _wait_for(hass, TEMPERATURE, "7.1")
    assert _states(hass) == {
        "temperature": "7.1",
        "humidity": "89.0",
        "wind_speed": "0.0",
        "brightness": "3800.0",
        "brightness_east": "3100.0",
        "brightness_south": "3300.0",
        "brightness_west": "3800.0",
        "precipitation": STATE_OFF,
        "supply_voltage": STATE_OFF,
    }

    station.send(telegrams.NIGHT)
    await _wait_for(hass, TEMPERATURE, "-3.4")
    states = _states(hass)
    assert states["brightness"] == "12.0"
    assert states["wind_speed"] == "9.36"

    station.send(telegrams.LOW_VOLTAGE)
    await _wait_for(hass, "binary_sensor.clima_sensor_d_supply_voltage", STATE_ON)
    assert _states(hass)["precipitation"] == STATE_UNKNOWN


async def test_heating_is_disabled_by_default(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    station: FakeStation,
    entry: MockConfigEntry,
) -> None:
    """The heating switches often, so its entity has to be enabled by hand."""
    await _setup(hass, entry)

    registered = entity_registry.async_get(HEATING)
    assert registered.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert hass.states.get(HEATING) is None


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_enabled_heating_follows_the_telegrams(
    hass: HomeAssistant, station: FakeStation, entry: MockConfigEntry
) -> None:
    """Once enabled, the heating entity shows bit 2 of the sensor status."""
    await _setup(hass, entry)
    await station.connected()
    station.send(telegrams.CALM)
    await _wait_for(hass, HEATING, STATE_OFF)

    station.send(telegrams.NIGHT)
    await _wait_for(hass, HEATING, STATE_ON)


async def _wait_for_telegrams(entry: MockConfigEntry, count: int) -> None:
    async with asyncio.timeout(5):
        while entry.runtime_data.statistics.valid_telegrams < count:
            await asyncio.sleep(0.01)


async def test_readings_of_an_interval_become_one_update(
    hass: HomeAssistant, station: FakeStation, entry: MockConfigEntry
) -> None:
    """Between two updates the entities keep their state; no gust is lost."""
    hass.config_entries.async_update_entry(entry, options={CONF_UPDATE_INTERVAL: 0.5})
    await _setup(hass, entry)
    await station.connected()
    station.send(telegrams.CALM)
    await _wait_for(hass, WIND, "0.0")

    station.send(telegrams.WINDY)
    station.send(telegrams.CALM)
    await _wait_for_telegrams(entry, 3)
    assert hass.states.get(WIND).state == "0.0"

    await asyncio.sleep(0.5)
    station.send(telegrams.CALM)
    await _wait_for(hass, WIND, WINDY_KMH)


async def test_precipitation_does_not_wait_for_the_interval(
    hass: HomeAssistant, station: FakeStation, entry: MockConfigEntry
) -> None:
    """Rain is reported with the telegram that carries it."""
    hass.config_entries.async_update_entry(entry, options={CONF_UPDATE_INTERVAL: 600})
    await _setup(hass, entry)
    await station.connected()
    station.send(telegrams.CALM)
    await _wait_for(hass, "binary_sensor.clima_sensor_d_precipitation", STATE_OFF)

    station.send(telegrams.RAIN)
    await _wait_for(hass, "binary_sensor.clima_sensor_d_precipitation", STATE_ON)


async def test_station_is_available_again_without_waiting(
    hass: HomeAssistant,
    station: FakeStation,
    entry: MockConfigEntry,
    short_waits: None,
) -> None:
    """After a silent phase the first telegram updates the entities."""
    hass.config_entries.async_update_entry(entry, options={CONF_UPDATE_INTERVAL: 600})
    await _setup(hass, entry)
    await station.connected()
    station.send(telegrams.CALM)
    await _wait_for(hass, TEMPERATURE, "7.1")
    await _wait_for(hass, TEMPERATURE, STATE_UNAVAILABLE)

    async with asyncio.timeout(5):
        while hass.states.get(WIND).state != WINDY_KMH:
            station.send(telegrams.WINDY)
            await asyncio.sleep(0.02)


async def test_default_interval(hass: HomeAssistant, station: FakeStation) -> None:
    """An entry without options updates its entities every ten seconds."""
    entry = MockConfigEntry(domain="thies_clima", data=_data(station))
    entry.add_to_hass(hass)
    await _setup(hass, entry)
    assert entry.runtime_data.interval == 10


async def test_damaged_telegram_changes_nothing(
    hass: HomeAssistant, station: FakeStation, entry: MockConfigEntry
) -> None:
    """A telegram with a wrong checksum never reaches the entities."""
    await _setup(hass, entry)
    await station.connected()
    station.send(telegrams.CALM)
    await _wait_for(hass, TEMPERATURE, "7.1")

    station.send(telegrams.CALM.replace(b"00.0", b"35.0") + b"\xff\x80")
    station.send(telegrams.WINDY)
    await _wait_for(hass, WIND, WINDY_KMH)
    assert entry.runtime_data.statistics.invalid_telegrams == 1


async def test_silent_station_becomes_unavailable_and_recovers(
    hass: HomeAssistant,
    station: FakeStation,
    entry: MockConfigEntry,
    short_waits: None,
) -> None:
    """Without telegrams the entities go unavailable until telegrams return."""
    await _setup(hass, entry)
    await station.connected()
    station.send(telegrams.CALM)
    await _wait_for(hass, TEMPERATURE, "7.1")

    await _wait_for(hass, TEMPERATURE, STATE_UNAVAILABLE)

    async with asyncio.timeout(5):
        while hass.states.get(WIND).state != WINDY_KMH:
            station.send(telegrams.WINDY)
            await asyncio.sleep(0.02)


async def test_lost_port_becomes_unavailable_and_recovers(
    hass: HomeAssistant,
    station: FakeStation,
    entry: MockConfigEntry,
    short_waits: None,
) -> None:
    """When the port goes away it is opened again until it works."""
    await _setup(hass, entry)
    await station.connected()
    station.send(telegrams.CALM)
    await _wait_for(hass, TEMPERATURE, "7.1")

    await station.stop()
    await _wait_for(hass, TEMPERATURE, STATE_UNAVAILABLE)

    await station.start()
    async with asyncio.timeout(5):
        while hass.states.get(WIND).state != WINDY_KMH:
            station.send(telegrams.WINDY)
            await asyncio.sleep(0.02)
    assert entry.runtime_data.statistics.connections >= 2


async def test_unload_closes_the_port(
    hass: HomeAssistant, station: FakeStation, entry: MockConfigEntry
) -> None:
    """Unloading the entry stops reading."""
    await _setup(hass, entry)
    await station.connected()
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_diagnostics(
    hass: HomeAssistant, station: FakeStation, entry: MockConfigEntry
) -> None:
    """Diagnostics show settings, counters and the latest reading."""
    await _setup(hass, entry)
    await station.connected()
    station.send(telegrams.CALM)
    await _wait_for(hass, TEMPERATURE, "7.1")

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["device"] == station.url
    assert diagnostics["model"] == "clima_sensor_d"
    assert diagnostics["update_interval"] == 0
    assert diagnostics["available"] is True
    assert diagnostics["statistics"]["valid_telegrams"] == 1
    assert diagnostics["reading"]["temperature"] == pytest.approx(7.1)


async def test_update_removes_the_twilight_entity(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    station: FakeStation,
    entry: MockConfigEntry,
) -> None:
    """An entry from before brightness loses its twilight entity once."""
    hass.config_entries.async_update_entry(entry, minor_version=1)
    twilight = entity_registry.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{entry.entry_id}_twilight",
        config_entry=entry,
        suggested_object_id="clima_sensor_d_twilight",
    )

    await _setup(hass, entry)

    assert entity_registry.async_get(twilight.entity_id) is None
    assert entry.minor_version == 2
    assert entity_registry.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_brightness"
    )
