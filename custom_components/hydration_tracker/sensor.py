"""Sensors of the Hydration Tracker."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfVolume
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
        [
            TodaySensor(tracker),
            StreakSensor(tracker),
            LastDrinkSensor(tracker),
            NextReminderSensor(tracker),
        ]
    )


class TodaySensor(HydrationEntity, SensorEntity):
    """Amount drunk today. Carries everything the dashboard card needs."""

    _attr_device_class = SensorDeviceClass.VOLUME
    _attr_state_class = SensorStateClass.TOTAL
    _attr_native_unit_of_measurement = UnitOfVolume.MILLILITERS
    _attr_suggested_display_precision = 0
    _attr_icon = "mdi:cup-water"

    def __init__(self, tracker: HydrationTracker) -> None:
        super().__init__(tracker, "today")

    @property
    def native_value(self) -> int:
        return self.tracker.total

    @property
    def last_reset(self) -> datetime:
        return self.tracker.day_start

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.tracker.as_attributes()


class StreakSensor(HydrationEntity, SensorEntity):
    """Days in a row the goal was reached."""

    _attr_icon = "mdi:fire"
    _attr_native_unit_of_measurement = "d"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, tracker: HydrationTracker) -> None:
        super().__init__(tracker, "streak")

    @property
    def native_value(self) -> int:
        return self.tracker.streak


class LastDrinkSensor(HydrationEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:clock-check-outline"

    def __init__(self, tracker: HydrationTracker) -> None:
        super().__init__(tracker, "last_drink")

    @property
    def native_value(self) -> datetime | None:
        return self.tracker.last_drink


class NextReminderSensor(HydrationEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:bell-ring-outline"

    def __init__(self, tracker: HydrationTracker) -> None:
        super().__init__(tracker, "next_reminder")

    @property
    def native_value(self) -> datetime | None:
        return self.tracker.next_reminder
