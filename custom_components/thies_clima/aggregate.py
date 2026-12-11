"""Summarises the readings of a time span into one.

A station sends a telegram about every second. Passing every one on fills the
history of Home Assistant, so the readings of a time span become one reading.
This module knows nothing about Home Assistant.
"""

from __future__ import annotations

from statistics import fmean

from .telegram import Reading


def _urgent(reading: Reading) -> tuple[bool | None, bool]:
    """Return what is passed on at once when it changes."""
    return (reading.precipitation, reading.supply_voltage_low)


def _mean(values: list[float | None], digits: int) -> float | None:
    """Average the values the station sent; ``None`` if it sent none."""
    valid = [value for value in values if value is not None]
    if not valid:
        return None
    return round(fmean(valid), digits)


def _highest(values: list[float | None]) -> float | None:
    valid = [value for value in values if value is not None]
    return max(valid, default=None)


def summarise(readings: list[Reading]) -> Reading:
    """Combine readings into one.

    Wind speed is the highest value, so that no gust is lost. The other
    measurements are averaged. Precipitation and the status are those of the
    latest reading.
    """
    latest = readings[-1]
    return Reading(
        brightness_east=_mean([r.brightness_east for r in readings], 0),
        brightness_south=_mean([r.brightness_south for r in readings], 0),
        brightness_west=_mean([r.brightness_west for r in readings], 0),
        twilight=_mean([r.twilight for r in readings], 1),
        brightness=_mean([r.brightness for r in readings], 1),
        humidity=_mean([r.humidity for r in readings], 1),
        temperature=_mean([r.temperature for r in readings], 1),
        precipitation=latest.precipitation,
        wind_speed=_highest([r.wind_speed for r in readings]),
        status=latest.status,
    )


class ReadingAggregator:
    """Collects readings and hands out a summary when one is due."""

    def __init__(self, interval: float) -> None:
        """Set the least time between two summaries, in seconds."""
        self._interval = interval
        self._pending: list[Reading] = []
        self._passed_on: Reading | None = None
        self._passed_on_at = 0.0

    def reset(self) -> None:
        """Forget everything, so that the next reading is passed on at once."""
        self._pending.clear()
        self._passed_on = None

    def add(self, reading: Reading, now: float) -> Reading | None:
        """Take a reading taken at ``now``; return the summary if it is due.

        A summary is due with the first reading, when the interval has passed
        and when precipitation or the supply voltage flag changes.
        """
        self._pending.append(reading)
        if (
            self._passed_on is not None
            and now - self._passed_on_at < self._interval
            and _urgent(reading) == _urgent(self._passed_on)
        ):
            return None

        summary = summarise(self._pending)
        self._pending.clear()
        self._passed_on = summary
        self._passed_on_at = now
        return summary
