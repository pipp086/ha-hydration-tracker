"""Number entities: daily goal and reminder interval."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfTime, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import HydrationEntity
from .tracker import HydrationTracker


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    tracker: HydrationTracker = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([GoalNumber(tracker), IntervalNumber(tracker)])


class GoalNumber(HydrationEntity, NumberEntity):
    _attr_icon = "mdi:flag-checkered"
    _attr_native_min_value = 500
    _attr_native_max_value = 6000
    _attr_native_step = 100
    _attr_mode = NumberMode.BOX
    _attr_native_unit_of_measurement = UnitOfVolume.MILLILITERS
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, tracker: HydrationTracker) -> None:
        super().__init__(tracker, "goal")

    @property
    def native_value(self) -> float:
        return self.tracker.goal

    async def async_set_native_value(self, value: float) -> None:
        await self.tracker.async_set("goal", int(value))


class IntervalNumber(HydrationEntity, NumberEntity):
    _attr_icon = "mdi:timer-outline"
    _attr_native_min_value = 15
    _attr_native_max_value = 360
    _attr_native_step = 15
    _attr_mode = NumberMode.BOX
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, tracker: HydrationTracker) -> None:
        super().__init__(tracker, "interval")

    @property
    def native_value(self) -> float:
        return self.tracker.interval

    async def async_set_native_value(self, value: float) -> None:
        await self.tracker.async_set("interval", int(value))
