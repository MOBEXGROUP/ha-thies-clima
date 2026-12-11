"""Tests for summarising readings."""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.thies_clima.aggregate import ReadingAggregator, summarise
from custom_components.thies_clima.telegram import Reading

READING = Reading(
    brightness_east=3100.0,
    brightness_south=3300.0,
    brightness_west=3800.0,
    twilight=None,
    brightness=3800.0,
    humidity=89.0,
    temperature=7.1,
    precipitation=False,
    wind_speed=0.0,
    status=0,
)


def test_one_reading_stays_as_it_is() -> None:
    """A summary of a single reading equals that reading."""
    assert summarise([READING]) == READING


def test_wind_is_the_highest_value_and_the_rest_the_average() -> None:
    """No gust is lost; the other measurements are smoothed."""
    summary = summarise(
        [
            replace(
                READING,
                wind_speed=2.0,
                temperature=7.1,
                brightness_east=3100.0,
                brightness=40.0,
            ),
            replace(
                READING,
                wind_speed=9.5,
                temperature=7.2,
                brightness_east=3200.0,
                brightness=45.0,
            ),
            replace(
                READING,
                wind_speed=4.0,
                temperature=7.2,
                brightness_east=3200.0,
                brightness=47.0,
            ),
        ]
    )
    assert summary.wind_speed == 9.5
    assert summary.temperature == pytest.approx(7.2)
    assert summary.brightness_east == pytest.approx(3167.0)
    assert summary.brightness == pytest.approx(44.0)
    assert summary.humidity == pytest.approx(89.0)


def test_values_the_station_left_out_do_not_count() -> None:
    """Missing values are skipped; a value missing throughout stays missing."""
    summary = summarise(
        [
            replace(READING, twilight=200.0, humidity=None, wind_speed=None),
            replace(READING, twilight=None, humidity=None, wind_speed=3.0),
            replace(READING, twilight=240.0, humidity=None, wind_speed=None),
        ]
    )
    assert summary.twilight == pytest.approx(220.0)
    assert summary.humidity is None
    assert summary.wind_speed == 3.0


def test_flags_are_those_of_the_latest_reading() -> None:
    """Precipitation and status are not averaged."""
    summary = summarise(
        [
            replace(READING, precipitation=True, status=0x04),
            replace(READING, precipitation=False, status=0x00),
        ]
    )
    assert summary.precipitation is False
    assert summary.heating is False


def test_summary_is_due_when_the_interval_has_passed() -> None:
    """The first reading goes out at once, the next ones together."""
    aggregator = ReadingAggregator(10)
    assert aggregator.add(replace(READING, wind_speed=1.0), 100.0) is not None
    assert aggregator.add(replace(READING, wind_speed=8.0), 101.6) is None
    assert aggregator.add(replace(READING, wind_speed=2.0), 108.0) is None

    summary = aggregator.add(replace(READING, wind_speed=3.0), 110.4)
    assert summary is not None
    assert summary.wind_speed == 8.0
    assert aggregator.add(replace(READING, wind_speed=1.0), 112.0) is None


def test_interval_zero_passes_on_every_reading() -> None:
    """Without an interval nothing is held back."""
    aggregator = ReadingAggregator(0)
    assert aggregator.add(READING, 100.0) == READING
    windy = replace(READING, wind_speed=4.3)
    assert aggregator.add(windy, 100.0) == windy


@pytest.mark.parametrize(
    "change",
    [{"precipitation": True}, {"precipitation": None}, {"status": 0x01}],
)
def test_precipitation_and_supply_voltage_do_not_wait(
    change: dict[str, bool | int | None],
) -> None:
    """A change of these goes out at once, with what was collected so far."""
    aggregator = ReadingAggregator(60)
    aggregator.add(READING, 100.0)
    assert aggregator.add(replace(READING, wind_speed=6.0), 101.0) is None

    summary = aggregator.add(replace(READING, **change), 102.0)
    assert summary is not None
    assert summary.wind_speed == 6.0
    # The interval starts again with what was passed on.
    assert aggregator.add(replace(READING, **change), 103.0) is None


def test_heating_waits_for_the_interval() -> None:
    """The heating switches often and is no reason to pass on early."""
    aggregator = ReadingAggregator(60)
    aggregator.add(READING, 100.0)
    assert aggregator.add(replace(READING, status=0x04), 101.0) is None


def test_reset_passes_on_the_next_reading() -> None:
    """After a failure the first reading goes out at once, without old values."""
    aggregator = ReadingAggregator(60)
    aggregator.add(READING, 100.0)
    aggregator.add(replace(READING, wind_speed=9.0), 101.0)
    aggregator.reset()

    summary = aggregator.add(replace(READING, wind_speed=1.0), 102.0)
    assert summary is not None
    assert summary.wind_speed == 1.0
