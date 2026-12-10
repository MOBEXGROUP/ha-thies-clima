"""Reading a station from a serial port."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from typing import Never

from serialx import SerialException, open_serial_connection

from .telegram import Model, Reading, TelegramError, TelegramFramer

# Without a valid telegram for this long the station counts as gone.
STALE_AFTER = 15.0

_READ_SIZE = 256


class NoTelegramError(TimeoutError):
    """The port is open, but no valid telegram arrived in time."""


@dataclass(slots=True)
class Statistics:
    """Counters for diagnostics."""

    connections: int = 0
    valid_telegrams: int = 0
    invalid_telegrams: int = 0
    last_error: str | None = None


async def read_station(
    device: str,
    baudrate: int,
    model: Model,
    on_reading: Callable[[Reading], None],
    statistics: Statistics | None = None,
) -> Never:
    """Open the port and report every valid telegram until something fails.

    Raises ``OSError`` or ``serialx.SerialException`` when the port fails and
    :class:`NoTelegramError` when the station stays silent.
    """
    stats = statistics if statistics is not None else Statistics()
    reader, writer = await open_serial_connection(device, baudrate=baudrate)
    stats.connections += 1
    try:
        framer = TelegramFramer()
        loop = asyncio.get_running_loop()
        deadline = loop.time() + STALE_AFTER
        while True:
            try:
                async with asyncio.timeout_at(deadline):
                    data = await reader.read(_READ_SIZE)
            except TimeoutError as err:
                raise NoTelegramError(
                    f"No valid telegram for {STALE_AFTER:g} seconds"
                ) from err
            if not data:
                raise ConnectionError("Serial port was closed")
            for payload in framer.feed(data):
                try:
                    reading = model.parse(payload)
                except TelegramError:
                    stats.invalid_telegrams += 1
                    continue
                stats.valid_telegrams += 1
                deadline = loop.time() + STALE_AFTER
                on_reading(reading)
    finally:
        writer.close()
        # asyncio reports the reason for a lost connection once more here.
        with suppress(OSError, SerialException):
            await writer.wait_closed()


async def read_once(device: str, baudrate: int, model: Model) -> Reading:
    """Return the first valid telegram, to check a port during setup."""
    done = asyncio.Event()
    readings: list[Reading] = []

    def on_reading(reading: Reading) -> None:
        readings.append(reading)
        done.set()

    task = asyncio.create_task(read_station(device, baudrate, model, on_reading))
    waiter = asyncio.create_task(done.wait())
    try:
        await asyncio.wait({task, waiter}, return_when=asyncio.FIRST_COMPLETED)
        if readings:
            return readings[0]
        # read_station never returns, so it ended with an error.
        return await task
    finally:
        waiter.cancel()
        task.cancel()
        with suppress(asyncio.CancelledError, OSError, SerialException):
            await task
