# Thies Clima for Home Assistant

Reads a [Thies Clima](https://www.thiesclima.com) weather station from a
serial port and provides its measurements as sensors.

The station sends a data telegram on its own every one to two seconds. The
integration validates the checksum of every telegram and updates the entities
with each valid one.

Community project. Thies Clima and its logo are trademarks of Adolf Thies GmbH & Co. KG.

## Supported models

| Model | Order numbers | Interface |
|---|---|---|
| Clima Sensor D | 4.9100.00.061, 4.9101.00.061, 4.9110.00.061 | RS485/RS422, ASCII telegram |

## Installation

1. In HACS, add `https://github.com/MOBEXGROUP/ha-thies-clima` as a custom
   repository of type *Integration*.
2. Install *Thies Clima* and restart Home Assistant.
3. Go to *Settings → Devices & services → Add integration* and add
   *Thies Clima*.

## Setup

| Field | Default | Meaning |
|---|---|---|
| Model | Clima Sensor D | Station model |
| Serial port | – | Local port or address of a network port |
| Baud rate | 9600 | Baud rate set on the station (8 data bits, no parity, 1 stop bit) |

The dialog opens the port and waits up to 15 seconds for a valid telegram.

Serial port examples:

| Connection | Serial port |
|---|---|
| USB RS485 adapter | `/dev/serial/by-id/usb-...` |
| RS485 to LAN adapter in TCP server mode | `socket://192.0.2.10:4001` |
| myGEKKO NODE, with [ha-mygekko-node](https://github.com/MOBEXGROUP/ha-mygekko-node) | `mygekko-node://192.0.2.10?com=1` |

## Changing the serial port

*Reconfigure* in the menu of the integration entry changes the serial port and
the baud rate, for example after replacing the adapter.

1. The integration stops reading the station.
2. It opens the new port and waits up to 15 seconds for a valid telegram.
3. With a valid telegram the entry uses the new port; entities and their
   history stay.
4. Without one the dialog reports the error and the station is read from the
   previous port again.

## Entities

| Entity | Type | Unit | Telegram field | Enabled by default |
|---|---|---|---|---|
| Temperature | sensor | °C | Temperature | yes |
| Humidity | sensor | % | Humidity | yes |
| Wind speed | sensor | m/s | Wind speed | yes |
| Brightness | sensor | lx | Twilight, brightness east, south, west | yes |
| Brightness east | sensor | lx | Brightness east (klx × 1000) | yes |
| Brightness south | sensor | lx | Brightness south (klx × 1000) | yes |
| Brightness west | sensor | lx | Brightness west (klx × 1000) | yes |
| Precipitation | binary sensor | – | Precipitation | yes |
| Heating | binary sensor (diagnostic) | – | Sensor status, bit 2 | no |
| Supply voltage | binary sensor (diagnostic) | – | Sensor status, bit 0 | yes |

- Home Assistant converts wind speed to the unit of its unit system (km/h in
  the metric system). The unit can be changed per entity.
- Heating changes state often. Enable the entity on the device page when it
  is needed.
- *Brightness* combines both measuring ranges of the station. Up to 250 lx
  it shows the twilight sensor in steps of 1 lx. Above that it shows the
  brightest of the three sides, which the station measures in steps of
  100 lx.
- Stations without temperature and humidity measurement send `???` in these
  fields; the entities are *unknown*.
- With low supply voltage the station sends `!` for precipitation; the entity
  is *unknown* and *Supply voltage* reports a problem.

## Update interval

A station sends a telegram about every second. The integration reads all of
them and updates the entities once per interval. *Configure* on the entry of
the station sets the interval; the default is 10 seconds.

| Value | Within an interval |
|---|---|
| Wind speed | highest value |
| Temperature | average |
| Humidity | average |
| Brightness | average |
| Brightness east, south, west | average |
| Precipitation | latest value |
| Heating | latest value |
| Supply voltage | latest value |

- The interval is the least time between two updates. An update happens with
  the first telegram after it has passed.
- A change of *Precipitation* or *Supply voltage* updates the entities at
  once, with the values collected so far.
- The first telegram after the station became available updates the entities
  at once.
- An interval of 0 passes on every telegram.

## Availability

1. A telegram with a wrong checksum is dropped; the entities keep their values.
2. After 15 seconds without a valid telegram all entities become *unavailable*
   and the port is closed.
3. The port is opened again after 5 seconds. The pause doubles after each
   failed attempt, up to 60 seconds.
4. The first valid telegram makes the entities available again.

Automations that protect blinds or awnings from wind should treat
*unavailable* like strong wind.

## Diagnostics

*Download diagnostics* on the device page contains the settings, the latest
reading and counters for connections, valid and damaged telegrams.

## Development

```bash
python3.14 -m venv .venv
.venv/bin/pip install -r requirements_test.txt
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m pytest
```
