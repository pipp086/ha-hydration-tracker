"""Config flow: one entry per person."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector
from homeassistant.util import slugify

from .const import (
    CONF_GLASS_SIZE,
    CONF_GOAL,
    CONF_INTERVAL,
    CONF_NOTIFY_SERVICE,
    CONF_PERSON_NAME,
    CONF_QUICK_DRINKS,
    CONF_STOP_AT_GOAL,
    CONF_WINDOW_END,
    CONF_WINDOW_START,
    DEFAULT_GLASS_SIZE,
    DEFAULT_GOAL,
    DEFAULT_INTERVAL,
    DEFAULT_QUICK_DRINKS,
    DEFAULT_WINDOW_END,
    DEFAULT_WINDOW_START,
    DOMAIN,
)
from .tracker import parse_quick_drinks


def _notify_options(hass: HomeAssistant) -> list[str]:
    """Notify services, phones (mobile_app_*) first."""
    services = sorted(hass.services.async_services().get("notify", {}))
    phones = [s for s in services if s.startswith("mobile_app_")]
    others = [s for s in services if s not in phones and s not in ("notify", "send_message", "persistent_notification")]
    return [f"notify.{s}" for s in phones + others]


def _common_fields(hass: HomeAssistant, values: dict[str, Any]) -> dict:
    return {
        vol.Optional(
            CONF_NOTIFY_SERVICE,
            description={"suggested_value": values.get(CONF_NOTIFY_SERVICE)},
        ): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=_notify_options(hass),
                custom_value=True,
                mode=selector.SelectSelectorMode.DROPDOWN,
            )
        ),
        vol.Required(
            CONF_STOP_AT_GOAL, default=values.get(CONF_STOP_AT_GOAL, True)
        ): selector.BooleanSelector(),
        vol.Required(
            CONF_QUICK_DRINKS, default=values.get(CONF_QUICK_DRINKS, DEFAULT_QUICK_DRINKS)
        ): selector.TextSelector(),
        vol.Required(
            CONF_GLASS_SIZE, default=values.get(CONF_GLASS_SIZE, DEFAULT_GLASS_SIZE)
        ): selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=100, max=1000, step=50, unit_of_measurement="ml",
                mode=selector.NumberSelectorMode.BOX,
            )
        ),
    }


def _validate(user_input: dict[str, Any]) -> dict[str, str]:
    errors: dict[str, str] = {}
    if not parse_quick_drinks(user_input.get(CONF_QUICK_DRINKS)):
        errors[CONF_QUICK_DRINKS] = "invalid_quick_drinks"
    return errors


class HydrationConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a person."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input[CONF_PERSON_NAME].strip()
            await self.async_set_unique_id(slugify(name))
            self._abort_if_unique_id_configured()
            errors = _validate(user_input)
            if not errors:
                user_input[CONF_GLASS_SIZE] = int(user_input[CONF_GLASS_SIZE])
                user_input[CONF_GOAL] = int(user_input[CONF_GOAL])
                user_input[CONF_INTERVAL] = int(user_input[CONF_INTERVAL])
                return self.async_create_entry(title=name, data=user_input)

        values = user_input or {}
        schema = vol.Schema(
            {
                vol.Required(CONF_PERSON_NAME, default=values.get(CONF_PERSON_NAME, "")): selector.TextSelector(),
                vol.Required(CONF_GOAL, default=values.get(CONF_GOAL, DEFAULT_GOAL)): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=500, max=6000, step=100, unit_of_measurement="ml",
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(CONF_INTERVAL, default=values.get(CONF_INTERVAL, DEFAULT_INTERVAL)): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=15, max=360, step=15, unit_of_measurement="min",
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(
                    CONF_WINDOW_START, default=values.get(CONF_WINDOW_START, DEFAULT_WINDOW_START)
                ): selector.TimeSelector(),
                vol.Required(
                    CONF_WINDOW_END, default=values.get(CONF_WINDOW_END, DEFAULT_WINDOW_END)
                ): selector.TimeSelector(),
                **_common_fields(self.hass, values),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return HydrationOptionsFlow()


class HydrationOptionsFlow(OptionsFlow):
    """Change phone, quick drinks and behaviour. Goal, interval and the
    reminder window are changed live through their entities."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate(user_input)
            if not errors:
                user_input[CONF_GLASS_SIZE] = int(user_input[CONF_GLASS_SIZE])
                user_input.setdefault(CONF_NOTIFY_SERVICE, "")
                return self.async_create_entry(data=user_input)
        values = {**self.config_entry.data, **self.config_entry.options, **(user_input or {})}
        return self.async_show_form(
            step_id="init", data_schema=vol.Schema(_common_fields(self.hass, values)), errors=errors
        )
