"""Switch to turn reminders on and off."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import HydrationEntity
from .tracker import HydrationTracker


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    tracker: HydrationTracker = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([RemindersSwitch(tracker)])


class RemindersSwitch(HydrationEntity, SwitchEntity):
    _attr_icon = "mdi:bell-ring-outline"

    def __init__(self, tracker: HydrationTracker) -> None:
        super().__init__(tracker, "reminders")

    @property
    def is_on(self) -> bool:
        return self.tracker.enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.tracker.async_set("enabled", True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.tracker.async_set("enabled", False)
