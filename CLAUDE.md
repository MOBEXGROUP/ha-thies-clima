# ha-thies-clima

Home Assistant custom integration `thies_clima`. Reads the data telegrams of a
Thies Clima weather station from a serial port (anything serialx can open) and
provides sensors.

## Layout

- `custom_components/thies_clima/telegram.py`: framing (STX/ETX), checksum,
  parsing, `Reading`, model registry `MODELS`. No Home Assistant, no I/O.
- `connection.py`: `read_station()` opens the port and reports valid telegrams
  until the port fails or stays silent for `STALE_AFTER`; `read_once()` for the
  config flow.
- `aggregate.py`: `ReadingAggregator` turns the readings of an update interval
  into one (`summarise()`). No Home Assistant, no I/O.
- `coordinator.py`: background task that reopens the port with a growing pause;
  pushes the summary of each interval into a `DataUpdateCoordinator`.
- `sensor.py`, `binary_sensor.py`, `entity.py`, `diagnostics.py`, `config_flow.py`.
- `tests/telegrams.py`: telegrams captured from a real station plus built ones.
- `tests/fake_station.py`: TCP server used through `socket://`.

## Commands

```bash
.venv/bin/python -m ruff check . && .venv/bin/python -m ruff format --check .
.venv/bin/python -m pytest
```

## Decisions

- 2026-12-10 (owner): The station gets its own integration. It takes a serial
  port and knows nothing about the device that provides the port (USB adapter,
  LAN adapter, myGEKKO NODE).
- 2026-12-10 (owner): No helper scripts or YAML template constructions on the
  Home Assistant host; device support is a proper integration.
- 2026-12-10 (owner): Public repository at `github.com/MOBEXGROUP`, installable
  through HACS. Keep site specific addresses and names out of the repository.
- 2026-12-10 (owner): A reconfigure dialog changes the serial port of an
  existing entry, so that moving the station to other hardware keeps its
  entities. The entry is unloaded while the new port is checked, because a
  serial port serves one reader.
- 2026-12-11 (owner): One brightness entity instead of a separate twilight
  entity, because the two only differ by the measuring range of the station.
  It replaces the earlier decision that twilight stays *unknown* above
  250 lx; showing 250 lx there would still be a wrong value.
- 2026-12-11 (Claude): Brightness is the twilight value up to 250 lx and the
  brightest of east, south and west above it. The three sides stay entities
  of their own (shading per facade). The migration of the config entry to
  minor version 2 removes the old twilight entity from the registry.
- 2026-12-11 (owner): The heating entity is disabled by default, because it
  changes state very often.
- 2026-12-11 (owner): The entities are updated once per interval instead of
  with every telegram, because a telegram about every second wrote more than
  100,000 history entries a day. The interval is a time in seconds, not a
  number of telegrams: it means the same for every telegram rate and stays
  the same when telegrams are lost.
- 2026-12-11 (owner): Within an interval wind speed is the highest value (no
  gust is lost for a wind alarm), the other measurements are averaged.
  Precipitation and low supply voltage do not wait for the interval.
- 2026-12-11 (Claude): Default interval 10 seconds, 0 passes on every
  telegram, upper limit one hour. The heating flag waits for the interval; it
  switches about every ten seconds.
- 2026-12-11 (owner): The time of the DCF77 receiver is not shown. The
  station sends `01.01.00 00:00:00` until a synchronisation is started, a
  synchronisation stops the measurements for up to three minutes, and Home
  Assistant has an exact clock of its own.
- 2026-12-10 (Claude): Domain `thies_clima` with a model registry instead of a
  name tied to one model; first model Clima Sensor D. Entities go unavailable
  after 15 s without a valid telegram. Brightness in lx, wind speed in m/s.
  MIT licence. Initial implementation straight to `main`, as in
  ha-mygekko-node.

## Notes

- After the initial commit, changes go through branches and pull requests.
- The telegram example in the Thies manual (021497) has a checksum that does
  not match its content; the captured telegrams in `tests/telegrams.py` do.
- `00GT2` (sent by a myGEKKO controller after opening the port) only starts
  the DCF77 time synchronisation. The integration sends nothing to the station.
- Tests replace the `usb` integration with a stand-in; the real one needs
  packages that are not part of `pytest-homeassistant`.
- Home Assistant shows wind speed in km/h in the metric system; tests compare
  converted values.
