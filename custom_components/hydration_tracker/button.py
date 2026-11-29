"""Buttons: undo last drink, send a test reminder."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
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
    async_add_entities([UndoButton(tracker), TestReminderButton(tracker)])


class UndoButton(HydrationEntity, ButtonEntity):
    _attr_icon = "mdi:undo-variant"

    def __init__(self, tracker: HydrationTracker) -> None:
        super().__init__(tracker, "undo_last")

    async def async_press(self) -> None:
        await self.tracker.async_undo_last()


class TestReminderButton(HydrationEntity, ButtonEntity):
    _attr_icon = "mdi:bell-ring"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, tracker: HydrationTracker) -> None:
        super().__init__(tracker, "send_reminder")

    async def async_press(self) -> None:
        await self.tracker.async_send_reminder()
