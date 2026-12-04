"""Hydration Tracker – drink reminders and a drink log per person."""

from __future__ import annotations

import logging
from pathlib import Path

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import (
    ATTR_DATE,
    ATTR_AMOUNT,
    ATTR_CONFIG_ENTRY,
    ATTR_DRINK,
    ATTR_NOTIFY,
    CARD_FILENAME,
    CARD_URL,
    DOMAIN,
    SERVICE_ADD_DRINK,
    SERVICE_GET_DAY,
    SERVICE_RESET_TODAY,
    SERVICE_SEND_REMINDER,
    SERVICE_UNDO_LAST,
    VERSION,
)
from .tracker import HydrationTracker

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TIME,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

ENTRY_SCHEMA = vol.Schema({vol.Required(ATTR_CONFIG_ENTRY): cv.string})
ADD_SCHEMA = ENTRY_SCHEMA.extend(
    {
        vol.Optional(ATTR_DRINK): cv.string,
        vol.Required(ATTR_AMOUNT): vol.All(vol.Coerce(int), vol.Range(min=1, max=5000)),
        vol.Optional(ATTR_NOTIFY, default=False): cv.boolean,
    }
)
DAY_SCHEMA = ENTRY_SCHEMA.extend({vol.Optional(ATTR_DATE): cv.date})


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the dashboard card and the services once."""
    hass.data.setdefault(DOMAIN, {})
    await _async_register_card(hass)

    def _tracker(call: ServiceCall) -> HydrationTracker:
        entry_id = call.data[ATTR_CONFIG_ENTRY]
        tracker = hass.data[DOMAIN].get(entry_id)
        if tracker is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_entry",
                translation_placeholders={"entry": entry_id},
            )
        return tracker

    async def add_drink(call: ServiceCall) -> dict:
        tracker = _tracker(call)
        await tracker.async_add_drink(
            call.data.get(ATTR_DRINK), call.data[ATTR_AMOUNT], call.data[ATTR_NOTIFY]
        )
        return {"total": tracker.total, "goal": tracker.goal}

    async def undo_last(call: ServiceCall) -> None:
        await _tracker(call).async_undo_last()

    async def reset_today(call: ServiceCall) -> None:
        await _tracker(call).async_reset_today()

    async def send_reminder(call: ServiceCall) -> None:
        await _tracker(call).async_send_reminder()

    hass.services.async_register(
        DOMAIN, SERVICE_ADD_DRINK, add_drink, ADD_SCHEMA, supports_response=SupportsResponse.OPTIONAL
    )
    hass.services.async_register(DOMAIN, SERVICE_UNDO_LAST, undo_last, ENTRY_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_RESET_TODAY, reset_today, ENTRY_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_SEND_REMINDER, send_reminder, ENTRY_SCHEMA)

    async def get_day(call: ServiceCall) -> dict:
        return await _tracker(call).async_day_details(call.data.get(ATTR_DATE))

    hass.services.async_register(
        DOMAIN, SERVICE_GET_DAY, get_day, DAY_SCHEMA, supports_response=SupportsResponse.ONLY
    )
    return True


async def _async_register_card(hass: HomeAssistant) -> None:
    """Serve the bundled Lovelace card and load it on every dashboard."""
    if getattr(hass, "http", None) is None:
        return
    path = Path(__file__).parent / "frontend" / CARD_FILENAME
    try:
        from homeassistant.components.http import StaticPathConfig

        await hass.http.async_register_static_paths(
            [StaticPathConfig(CARD_URL, str(path), False)]
        )
    except (ImportError, AttributeError):  # older Home Assistant
        hass.http.register_static_path(CARD_URL, str(path), False)
    except RuntimeError:  # already registered after a reload
        pass
    try:
        from homeassistant.components.frontend import add_extra_js_url

        add_extra_js_url(hass, f"{CARD_URL}?v={VERSION}")
    except ImportError:
        _LOGGER.warning("Could not register the card automatically; add %s as a resource", CARD_URL)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    tracker = HydrationTracker(hass, entry)
    await tracker.async_start()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = tracker
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        tracker: HydrationTracker = hass.data[DOMAIN].pop(entry.entry_id)
        await tracker.async_stop()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Delete the stored drink log when the person is removed."""
    tracker = HydrationTracker(hass, entry)
    await tracker.async_remove_store()
