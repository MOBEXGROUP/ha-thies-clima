"""Tests for the telegrams."""

from __future__ import annotations

import pytest

from custom_components.thies_clima.telegram import (
    TelegramError,
    TelegramFramer,
    parse_clima_sensor_d,
)

from . import telegrams


def _payload(raw: bytes) -> bytes:
    (payload,) = TelegramFramer().feed(raw)
    return payload


def test_captured_telegram() -> None:
    """Brightness comes in lx; twilight above its range has no value."""
    reading = parse_clima_sensor_d(_payload(telegrams.CALM))
    assert reading.brightness_east == pytest.approx(3100)
    assert reading.brightness_south == pytest.approx(3300)
    assert reading.brightness_west == pytest.approx(3800)
    assert reading.twilight is None
    assert reading.brightness == pytest.approx(3800)
    assert reading.humidity == 89
    assert reading.temperature == pytest.approx(7.1)
    assert reading.precipitation is False
    assert reading.wind_speed == 0
    assert reading.status == 0


def test_wind_and_rain() -> None:
    """Wind speed and precipitation are read from their fields."""
    assert parse_clima_sensor_d(_payload(telegrams.WINDY)).wind_speed == pytest.approx(
        4.3
    )
    assert parse_clima_sensor_d(_payload(telegrams.RAIN)).precipitation is True


def test_night_with_frost() -> None:
    """Twilight within range, negative temperature and the heating bit."""
    reading = parse_clima_sensor_d(_payload(telegrams.NIGHT))
    assert reading.twilight == 12
    assert reading.brightness == 12
    assert reading.temperature == pytest.approx(-3.4)
    assert reading.wind_speed == pytest.approx(2.6)
    assert reading.heating is True
    assert reading.supply_voltage_low is False


@pytest.mark.parametrize(
    ("fields", "brightness"),
    [
        ("000.0;000.0;000.0;012", 12),
        ("000.1;000.2;000.3;180", 180),
        ("000.3;???.?;000.4;!!!", 400),
        ("???.?;???.?;???.?;!!!", None),
    ],
)
def test_brightness_covers_both_ranges(fields: str, brightness: float | None) -> None:
    """Twilight within its range, above it the brightest side that has a value."""
    raw = telegrams.telegram(f"24.12.26 08:10:05;{fields};090;+05.0;0;01.0;00;")
    assert parse_clima_sensor_d(_payload(raw)).brightness == brightness


def test_model_without_temperature_and_humidity() -> None:
    """Fields the station fills with question marks have no value."""
    reading = parse_clima_sensor_d(_payload(telegrams.WITHOUT_CLIMATE))
    assert reading.humidity is None
    assert reading.temperature is None
    assert reading.twilight == 180
    assert reading.brightness == 180


def test_low_supply_voltage() -> None:
    """With low voltage the precipitation is unknown and the status bit is set."""
    reading = parse_clima_sensor_d(_payload(telegrams.LOW_VOLTAGE))
    assert reading.precipitation is None
    assert reading.supply_voltage_low is True


@pytest.mark.parametrize(
    "payload",
    [
        b"",
        b"0A",
        _payload(telegrams.CALM).replace(b"+07.1", b"+17.1"),
        _payload(telegrams.CALM)[:-2] + b"ZZ",
        _payload(telegrams.telegram("01.01.00 00:00:00;003.1;00;")),
        _payload(telegrams.telegram("a;1;2;3;4;5;6;7;8;zz;")),
        _payload(telegrams.telegram("a;x;2;3;4;5;6;7;8;00;")),
        _payload(telegrams.telegram("a;1;2;3;4;5;6;2;8;00;")),
        b"\xff\xfe;" + b"01",
    ],
)
def test_damaged_telegrams_are_refused(payload: bytes) -> None:
    """A telegram that does not add up is an error, never a reading."""
    with pytest.raises(TelegramError):
        parse_clima_sensor_d(payload)


def test_framer_handles_pieces_and_noise() -> None:
    """Telegrams may arrive in pieces, with noise in between."""
    framer = TelegramFramer()
    stream = b"\xff\x00garbage" + telegrams.CALM + b"\x80" + telegrams.RAIN
    payloads: list[bytes] = []
    for index in range(0, len(stream), 7):
        payloads += framer.feed(stream[index : index + 7])
    assert payloads == [_payload(telegrams.CALM), _payload(telegrams.RAIN)]


def test_framer_drops_a_telegram_without_end() -> None:
    """A telegram that lost its end does not swallow the next one."""
    framer = TelegramFramer()
    broken = telegrams.CALM[:30]
    assert framer.feed(broken + telegrams.RAIN) == [_payload(telegrams.RAIN)]


def test_framer_forgets_endless_noise() -> None:
    """Noise without an end does not pile up."""
    framer = TelegramFramer()
    assert framer.feed(b"\x02" + b"x" * 5000) == []
    assert framer.feed(telegrams.CALM) == [_payload(telegrams.CALM)]
