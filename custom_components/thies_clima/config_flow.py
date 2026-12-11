"""Config flow for the Thies Clima integration."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_DEVICE, CONF_MODEL, UnitOfTime
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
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
from .const import (
    CONF_BAUDRATE,
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    LOGGER,
    MAX_UPDATE_INTERVAL,
)
from .telegram import CLIMA_SENSOR_D, MODELS


async def _async_check(data: dict[str, Any]) -> str | None:
    """Wait for a telegram on the port; return an error key if none arrives."""
    device = data[CONF_DEVICE]
    try:
        await connection.read_once(
            device, data[CONF_BAUDRATE], MODELS[data[CONF_MODEL]]
        )
    except NoTelegramError:
        LOGGER.debug("No valid telegram on %s", device)
        return "no_telegram"
    except (OSError, SerialException, ValueError) as err:
        # ValueError: the address of the port is malformed.
        LOGGER.debug("Cannot open %s: %r", device, err)
        return "cannot_connect"
    except Exception:  # noqa: BLE001
        LOGGER.exception("Unexpected error while checking %s", device)
        return "unknown"
    return None


def _port_fields() -> dict[Any, Any]:
    """Return the fields that describe the serial port."""
    baudrates = sorted({rate for model in MODELS.values() for rate in model.baudrates})
    return {
        probatio.Required(CONF_DEVICE): SerialPortSelector(),
        probatio.Required(CONF_BAUDRATE): SelectSelector(
            SelectSelectorConfig(
                options=[str(rate) for rate in baudrates],
                mode=SelectSelectorMode.DROPDOWN,
            )
        ),
    }


class ThiesClimaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for the port of a station and check that it sends telegrams."""

    VERSION = 1
    MINOR_VERSION = 2

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> ThiesClimaOptionsFlow:
        """Return the flow for the options of a station."""
        return ThiesClimaOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set up a station."""
        errors: dict[str, str] = {}

        if user_input is not None:
            data = {**user_input, CONF_BAUDRATE: int(user_input[CONF_BAUDRATE])}
            self._async_abort_entries_match({CONF_DEVICE: data[CONF_DEVICE]})
            error = await _async_check(data)
            if error is None:
                return self.async_create_entry(
                    title=MODELS[data[CONF_MODEL]].name, data=data
                )
            errors["base"] = error

        suggested = user_input or {
            CONF_MODEL: CLIMA_SENSOR_D.key,
            CONF_BAUDRATE: str(CLIMA_SENSOR_D.baudrate),
        }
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
                **_port_fields(),
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, suggested),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Move a station to another serial port; its entities stay."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            data = {
                **entry.data,
                CONF_DEVICE: user_input[CONF_DEVICE],
                CONF_BAUDRATE: int(user_input[CONF_BAUDRATE]),
            }
            if any(
                other.entry_id != entry.entry_id
                and other.data[CONF_DEVICE] == data[CONF_DEVICE]
                for other in self._async_current_entries()
            ):
                return self.async_abort(reason="already_configured")

            # A serial port serves one reader, so the running entry has to let
            # go of it before the new settings can be checked.
            was_loaded = entry.state is ConfigEntryState.LOADED
            if was_loaded:
                await self.hass.config_entries.async_unload(entry.entry_id)
            error = await _async_check(data)
            if error is None:
                return self.async_update_reload_and_abort(entry, data=data)
            if was_loaded:
                await self.hass.config_entries.async_setup(entry.entry_id)
            errors["base"] = error

        suggested = user_input or {
            CONF_DEVICE: entry.data[CONF_DEVICE],
            CONF_BAUDRATE: str(entry.data[CONF_BAUDRATE]),
        }
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                probatio.Schema(_port_fields()), suggested
            ),
            errors=errors,
        )


class ThiesClimaOptionsFlow(OptionsFlowWithReload):
    """Set how often the entities of a station are updated."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the update interval."""
        if user_input is not None:
            return self.async_create_entry(
                data={CONF_UPDATE_INTERVAL: int(user_input[CONF_UPDATE_INTERVAL])}
            )

        schema = probatio.Schema(
            {
                probatio.Required(CONF_UPDATE_INTERVAL): NumberSelector(
                    NumberSelectorConfig(
                        min=0,
                        max=MAX_UPDATE_INTERVAL,
                        step=1,
                        unit_of_measurement=UnitOfTime.SECONDS,
                        mode=NumberSelectorMode.BOX,
                    )
                )
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                schema,
                {CONF_UPDATE_INTERVAL: DEFAULT_UPDATE_INTERVAL}
                | self.config_entry.options,
            ),
        )
