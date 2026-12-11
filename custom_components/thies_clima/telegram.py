"""Data telegrams of Thies Clima weather stations.

A station sends its measurements on its own as ASCII telegrams framed by STX
and ETX. This module turns the byte stream into readings and knows nothing
about Home Assistant or the serial port.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import reduce
from operator import xor

STX = 0x02
ETX = 0x03

# Longest telegram of a supported model, with room for noise in front of it.
_MAX_BUFFER = 256

_STATUS_SUPPLY_VOLTAGE_LOW = 0x01
_STATUS_TIME_SYNC_FAILED = 0x02
_STATUS_HEATING = 0x04
_STATUS_TIME_SYNC_ACTIVE = 0x08


class TelegramError(ValueError):
    """A telegram is damaged or not from a supported model."""


@dataclass(frozen=True, slots=True)
class Reading:
    """Measurements of one telegram. ``None`` marks a value the station left out."""

    brightness_east: float | None
    """Brightness to the east in lx."""
    brightness_south: float | None
    """Brightness to the south in lx."""
    brightness_west: float | None
    """Brightness to the west in lx."""
    twilight: float | None
    """Twilight brightness in lx; ``None`` above the range of the sensor."""
    brightness: float | None
    """Brightness in lx: twilight within its range, above it the brightest side."""
    humidity: float | None
    """Relative humidity in percent."""
    temperature: float | None
    """Air temperature in °C."""
    precipitation: bool | None
    """Whether precipitation is detected."""
    wind_speed: float | None
    """Wind speed in m/s."""
    status: int
    """Sensor status bits as sent by the station."""

    @property
    def supply_voltage_low(self) -> bool:
        """Return whether the internal supply voltage is too low."""
        return bool(self.status & _STATUS_SUPPLY_VOLTAGE_LOW)

    @property
    def time_sync_failed(self) -> bool:
        """Return whether the last time synchronisation failed."""
        return bool(self.status & _STATUS_TIME_SYNC_FAILED)

    @property
    def heating(self) -> bool:
        """Return whether the heating of the station is on."""
        return bool(self.status & _STATUS_HEATING)

    @property
    def time_sync_active(self) -> bool:
        """Return whether the station is synchronising its clock."""
        return bool(self.status & _STATUS_TIME_SYNC_ACTIVE)


class TelegramFramer:
    """Cut a byte stream into the payloads between STX and ETX."""

    def __init__(self) -> None:
        """Start outside of a telegram."""
        self._buffer = bytearray()

    def feed(self, data: bytes) -> list[bytes]:
        """Add received bytes and return the payloads they complete."""
        self._buffer += data
        payloads: list[bytes] = []
        while True:
            end = self._buffer.find(ETX)
            if end < 0:
                break
            # A second STX means the first telegram lost its end.
            start = self._buffer.rfind(STX, 0, end)
            if start >= 0:
                payloads.append(bytes(self._buffer[start + 1 : end]))
            del self._buffer[: end + 1]

        # Keep an unfinished telegram, drop noise that will never complete.
        start = self._buffer.rfind(STX)
        if start < 0:
            self._buffer.clear()
        elif len(self._buffer) - start > _MAX_BUFFER:
            self._buffer.clear()
        else:
            del self._buffer[:start]
        return payloads


def _number(text: str, scale: float = 1.0) -> float | None:
    """Read a measurement; the station fills fields without a value with ! or ?."""
    marks = set(text)
    if marks & {"!", "?"} and marks <= {"!", "?", "."}:
        return None
    try:
        return float(text) * scale
    except ValueError as err:
        raise TelegramError(f"Not a number: {text!r}") from err


def _flag(text: str) -> bool | None:
    if text == "0":
        return False
    if text == "1":
        return True
    if text == "!":
        return None
    raise TelegramError(f"Not a flag: {text!r}")


def _combined_brightness(
    twilight: float | None, sides: tuple[float | None, ...]
) -> float | None:
    """Return one brightness for both measuring ranges.

    The twilight sensor measures low brightness in steps of 1 lx and has no
    value above its range. There the brightest side takes over, which the
    station measures in steps of 100 lx.
    """
    if twilight is not None:
        return twilight
    return max((side for side in sides if side is not None), default=None)


def parse_clima_sensor_d(payload: bytes) -> Reading:
    """Parse the payload of a Clima Sensor D telegram.

    Layout: date and time; brightness east; south; west (klx); twilight (lx);
    humidity (%); temperature (°C); precipitation; wind speed (m/s); sensor
    status (hex); checksum (hex). The checksum is the XOR of every character
    up to and including the semicolon in front of it.
    """
    body, checksum = payload[:-2], payload[-2:]
    try:
        expected = int(checksum, 16)
    except ValueError as err:
        raise TelegramError(f"Checksum is not hexadecimal: {checksum!r}") from err
    if reduce(xor, body, 0) != expected:
        raise TelegramError("Checksum does not match")

    try:
        fields = body.decode("ascii").split(";")
    except UnicodeDecodeError as err:
        raise TelegramError("Telegram is not ASCII") from err
    # The body ends with a semicolon, so the last part is empty.
    if len(fields) != 11 or fields[-1]:
        raise TelegramError(f"Expected 10 fields, got {len(fields) - 1}")

    (_, east, south, west, twilight, humidity, temperature, rain, wind, status, _) = (
        fields
    )
    try:
        status_bits = int(status, 16)
    except ValueError as err:
        raise TelegramError(f"Status is not hexadecimal: {status!r}") from err

    sides = (_number(east, 1000), _number(south, 1000), _number(west, 1000))
    twilight_lx = _number(twilight)
    return Reading(
        brightness_east=sides[0],
        brightness_south=sides[1],
        brightness_west=sides[2],
        twilight=twilight_lx,
        brightness=_combined_brightness(twilight_lx, sides),
        humidity=_number(humidity),
        temperature=_number(temperature),
        precipitation=_flag(rain),
        wind_speed=_number(wind),
        status=status_bits,
    )


@dataclass(frozen=True, slots=True)
class Model:
    """A station model and how to read it."""

    key: str
    name: str
    baudrate: int
    baudrates: tuple[int, ...]
    parse: Callable[[bytes], Reading]


CLIMA_SENSOR_D = Model(
    key="clima_sensor_d",
    name="Clima Sensor D",
    baudrate=9600,
    baudrates=(1200, 2400, 4800, 9600, 19200),
    parse=parse_clima_sensor_d,
)

MODELS: dict[str, Model] = {CLIMA_SENSOR_D.key: CLIMA_SENSOR_D}
