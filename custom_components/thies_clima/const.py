"""Constants of the Thies Clima integration."""

import logging

DOMAIN = "thies_clima"
LOGGER = logging.getLogger(__package__)

CONF_BAUDRATE = "baudrate"
CONF_UPDATE_INTERVAL = "update_interval"

# Seconds between two updates of the entities; 0 passes on every telegram.
DEFAULT_UPDATE_INTERVAL = 10
MAX_UPDATE_INTERVAL = 3600

MANUFACTURER = "Thies Clima"

# Pause before the port is opened again after a failure.
RECONNECT_DELAY_MIN = 5.0
RECONNECT_DELAY_MAX = 60.0
