"""Constants of the Thies Clima integration."""

import logging

DOMAIN = "thies_clima"
LOGGER = logging.getLogger(__package__)

CONF_BAUDRATE = "baudrate"

MANUFACTURER = "Thies Clima"

# Pause before the port is opened again after a failure.
RECONNECT_DELAY_MIN = 5.0
RECONNECT_DELAY_MAX = 60.0
