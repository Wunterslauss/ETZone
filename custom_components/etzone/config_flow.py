"""Config and options flow for ETZone."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_ADOPT,
    CONF_BOOST,
    CONF_DELAY_OFF,
    CONF_DELAY_ON,
    CONF_ETWIST,
    CONF_HYSTERESIS,
    CONF_MAX_SETPOINT,
    CONF_MIN_WRITE_INTERVAL,
    CONF_ROOMS,
    DEFAULT_ADOPT,
    DEFAULT_BOOST,
    DEFAULT_DELAY_OFF,
    DEFAULT_DELAY_ON,
    DEFAULT_HYSTERESIS,
    DEFAULT_MAX_SETPOINT,
    DEFAULT_MIN_WRITE_INTERVAL,
    DOMAIN,
)


def _climate_selector(multiple: bool = False) -> selector.EntitySelector:
    return selector.EntitySelector(
        selector.EntitySelectorConfig(domain="climate", multiple=multiple)
    )


def _number(minimum: float, maximum: float, step: float, unit: str) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=minimum,
            max=maximum,
            step=step,
            unit_of_measurement=unit,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def _validate(user_input: dict[str, Any], etwist: str) -> dict[str, str]:
    errors: dict[str, str] = {}
    rooms = user_input.get(CONF_ROOMS) or []
    if not rooms:
        errors[CONF_ROOMS] = "no_rooms"
    elif etwist in rooms:
        errors[CONF_ROOMS] = "etwist_in_rooms"
    return errors


class ZonesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial setup."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate(user_input, user_input[CONF_ETWIST])
            if not errors:
                return self.async_create_entry(
                    title="ETZone", data=user_input
                )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_ETWIST,
                    default=(user_input or {}).get(CONF_ETWIST, vol.UNDEFINED),
                ): _climate_selector(),
                vol.Required(
                    CONF_ROOMS,
                    default=(user_input or {}).get(CONF_ROOMS, []),
                ): _climate_selector(multiple=True),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:  # noqa: ANN001
        return ZonesOptionsFlow()


class ZonesOptionsFlow(OptionsFlow):
    """Change rooms and tuning after setup."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        current = {**self.config_entry.data, **self.config_entry.options}
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate(user_input, current[CONF_ETWIST])
            if not errors:
                return self.async_create_entry(data=user_input)
            current = {**current, **user_input}

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_ROOMS, default=current.get(CONF_ROOMS, [])
                ): _climate_selector(multiple=True),
                vol.Required(
                    CONF_ADOPT, default=current.get(CONF_ADOPT, DEFAULT_ADOPT)
                ): selector.BooleanSelector(),
                vol.Required(
                    CONF_HYSTERESIS,
                    default=current.get(CONF_HYSTERESIS, DEFAULT_HYSTERESIS),
                ): _number(0.1, 2, 0.1, "°C"),
                vol.Required(
                    CONF_BOOST, default=current.get(CONF_BOOST, DEFAULT_BOOST)
                ): _number(0.5, 3, 0.5, "°C"),
                vol.Required(
                    CONF_MAX_SETPOINT,
                    default=current.get(CONF_MAX_SETPOINT, DEFAULT_MAX_SETPOINT),
                ): _number(18, 25, 0.5, "°C"),
                vol.Required(
                    CONF_DELAY_ON, default=current.get(CONF_DELAY_ON, DEFAULT_DELAY_ON)
                ): _number(0, 30, 1, "min"),
                vol.Required(
                    CONF_DELAY_OFF,
                    default=current.get(CONF_DELAY_OFF, DEFAULT_DELAY_OFF),
                ): _number(0, 60, 1, "min"),
                vol.Required(
                    CONF_MIN_WRITE_INTERVAL,
                    default=current.get(
                        CONF_MIN_WRITE_INTERVAL, DEFAULT_MIN_WRITE_INTERVAL
                    ),
                ): _number(1, 60, 1, "min"),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
