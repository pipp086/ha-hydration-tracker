"""Base entity for the Hydration Tracker."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, MANUFACTURER, VERSION
from .tracker import HydrationTracker


class HydrationEntity(Entity):
    """An entity that mirrors a HydrationTracker."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, tracker: HydrationTracker, key: str) -> None:
        self.tracker = tracker
        self._key = key
        self._attr_translation_key = key
        self._attr_unique_id = f"{tracker.entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, tracker.entry.entry_id)},
            name=tracker.name,
            manufacturer=MANUFACTURER,
            model="Trinkerinnerung",
            sw_version=VERSION,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        self.tracker.entity_ids[self._key] = self.entity_id
        # refresh the others so the today sensor lists this entity for the card
        self.tracker._changed(save=False)
        self.async_on_remove(self.tracker.async_add_listener(self.async_write_ha_state))

    async def async_will_remove_from_hass(self) -> None:
        self.tracker.entity_ids.pop(self._key, None)
