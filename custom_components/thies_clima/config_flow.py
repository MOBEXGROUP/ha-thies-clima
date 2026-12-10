"""Config flow for the Thies Clima integration."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_DEVICE, CONF_MODEL
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    SerialPortSelector,
)
import probatio
from serialx import SerialException

from . import connection
from .connection import NoTelegramError
from .const import CONF_BAUDRATE, DOMAIN, LOGGER
from .telegram import CLIMA_SENSOR_D, MODELS


async def _async_check(user_input: dict[str, Any]) -> str | None:
    """Wait for a telegram on the port; return an error key if none arrives."""
    try:
        await connection.read_once(
            user_input[CONF_DEVICE],
            user_input[CONF_BAUDRATE],
            MODELS[user_input[CONF_MODEL]],
        )
    except NoTelegramError:
        return "no_telegram"
    except OSError, SerialException, ValueError:
        # ValueError: the address of the port is malformed.
        return "cannot_connect"
    except Exception:  # noqa: BLE001
        LOGGER.exception("Unexpected error while checking the port")
        return "unknown"
    return None


class ThiesClimaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for the port of a station and check that it sends telegrams."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the only step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            user_input[CONF_BAUDRATE] = int(user_input[CONF_BAUDRATE])
            self._async_abort_entries_match({CONF_DEVICE: user_input[CONF_DEVICE]})
            error = await _async_check(user_input)
            if error is None:
                return self.async_create_entry(
                    title=MODELS[user_input[CONF_MODEL]].name, data=user_input
                )
            errors["base"] = error

        suggested = user_input or {
            CONF_MODEL: CLIMA_SENSOR_D.key,
            CONF_BAUDRATE: CLIMA_SENSOR_D.baudrate,
        }
        baudrates = sorted(
            {rate for model in MODELS.values() for rate in model.baudrates}
        )
        schema = probatio.Schema(
            {
                probatio.Required(CONF_MODEL): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            SelectOptionDict(value=model.key, label=model.name)
                            for model in MODELS.values()
                        ],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                probatio.Required(CONF_DEVICE): SerialPortSelector(),
                probatio.Required(CONF_BAUDRATE): SelectSelector(
                    SelectSelectorConfig(
                        options=[str(rate) for rate in baudrates],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                schema, {**suggested, CONF_BAUDRATE: str(suggested[CONF_BAUDRATE])}
            ),
            errors=errors,
        )
