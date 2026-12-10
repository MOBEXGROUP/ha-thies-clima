"""Telegrams of a Clima Sensor D."""

from __future__ import annotations

from functools import reduce
from operator import xor


def telegram(body: str) -> bytes:
    """Frame a telegram body and add its checksum."""
    raw = body.encode("ascii")
    return b"\x02" + raw + f"{reduce(xor, raw, 0):02X}".encode() + b"\x03\r\n"


# Captured from a station.
CALM = b"\x0201.01.00 00:00:00;003.1;003.3;003.8;!!!;089;+07.1;0;00.0;00;0A\x03\r\n"
WINDY = b"\x0201.01.00 00:00:00;002.9;003.1;003.6;!!!;089;+07.1;0;04.3;00;08\x03\r\n"
RAIN = b"\x0201.01.00 00:00:00;002.9;002.8;003.6;!!!;090;+07.0;1;00.0;00;0F\x03\r\n"

NIGHT = telegram("24.12.26 22:10:05;000.0;000.0;000.0;012;095;-03.4;0;02.6;04;")
WITHOUT_CLIMATE = telegram(
    "24.12.26 22:10:05;000.1;000.2;000.3;180;???;???.?;0;01.0;00;"
)
LOW_VOLTAGE = telegram("24.12.26 22:10:05;000.1;000.2;000.3;180;050;+10.0;!;01.0;01;")
