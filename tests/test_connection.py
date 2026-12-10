"""Tests for reading a station from a serial port."""

from __future__ import annotations

import asyncio

import pytest

from custom_components.thies_clima import connection
from custom_components.thies_clima.connection import (
    NoTelegramError,
    Statistics,
    read_once,
    read_station,
)
from custom_components.thies_clima.telegram import CLIMA_SENSOR_D, Reading

from . import telegrams
from .fake_station import FakeStation


async def test_reports_valid_telegrams_and_counts_damaged_ones(
    station: FakeStation,
) -> None:
    """Every valid telegram is reported, damaged ones are only counted."""
    readings: list[Reading] = []
    stats = Statistics()
    task = asyncio.create_task(
        read_station(station.url, 9600, CLIMA_SENSOR_D, readings.append, stats)
    )
    await station.connected()

    station.send(telegrams.CALM + telegrams.CALM.replace(b"089", b"099") + b"\xff")
    station.send(telegrams.WINDY)
    async with asyncio.timeout(5):
        while len(readings) < 2:
            await asyncio.sleep(0.01)

    assert [reading.wind_speed for reading in readings] == [0, pytest.approx(4.3)]
    assert (stats.connections, stats.valid_telegrams, stats.invalid_telegrams) == (
        1,
        2,
        1,
    )
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_silent_station_is_an_error(
    station: FakeStation, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without a valid telegram in time, reading ends with an error."""
    monkeypatch.setattr(connection, "STALE_AFTER", 0.2)
    task = asyncio.create_task(
        read_station(station.url, 9600, CLIMA_SENSOR_D, lambda reading: None)
    )
    await station.connected()
    # Noise does not count as a sign of life.
    station.send(b"\x02noise\x03")
    with pytest.raises(NoTelegramError):
        async with asyncio.timeout(5):
            await task


async def test_lost_port_is_an_error(station: FakeStation) -> None:
    """A port that goes away ends reading with an OSError."""
    task = asyncio.create_task(
        read_station(station.url, 9600, CLIMA_SENSOR_D, lambda reading: None)
    )
    await station.connected()
    station.drop_connections()
    with pytest.raises(OSError):
        async with asyncio.timeout(5):
            await task


async def test_read_once_returns_the_first_reading(station: FakeStation) -> None:
    """The check during setup returns as soon as a telegram is valid."""
    task = asyncio.create_task(read_once(station.url, 9600, CLIMA_SENSOR_D))
    await station.connected()
    station.send(telegrams.RAIN)
    async with asyncio.timeout(5):
        reading = await task
    assert reading.precipitation is True


async def test_read_once_fails_without_a_port(station: FakeStation) -> None:
    """Nothing listening is an OSError."""
    url = station.url
    await station.stop()
    with pytest.raises(OSError):
        await read_once(url, 9600, CLIMA_SENSOR_D)
