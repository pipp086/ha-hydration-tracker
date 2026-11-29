"""Time entities: start and end of the reminder window."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import HydrationEntity
from .tracker import HydrationTracker


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    tracker: HydrationTracker = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [WindowTime(tracker, "window_start", "mdi:weather-sunset-up"),
         WindowTime(tracker, "window_end", "mdi:weather-sunset-down")]
    )


class WindowTime(HydrationEntity, TimeEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, tracker: HydrationTracker, key: str, icon: str) -> None:
        super().__init__(tracker, key)
        self._attr_icon = icon

    @property
    def native_value(self) -> time:
        return self.tracker.window_start if self._key == "window_start" else self.tracker.window_end

    async def async_set_value(self, value: time) -> None:
        await self.tracker.async_set(self._key, value)
