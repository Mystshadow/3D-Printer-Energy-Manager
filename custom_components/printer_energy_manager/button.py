"""Non-mutating test notification."""
from homeassistant.components.button import ButtonEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([TestNotification(entry.runtime_data)])


class TestNotification(ButtonEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "test_notification"
    _attr_icon = "mdi:bell-check-outline"

    def __init__(self, tracker):
        self.tracker = tracker
        self._attr_unique_id = f"{tracker.entry.entry_id}_test_notification"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, tracker.entry.entry_id)},
                                           name=tracker.entry.title, manufacturer="3D Printer Energy Manager")

    async def async_press(self):
        sample = {"name": "Test", "seconds": 1800, "kwh": .1, "watts": 200,
                  "cost": .1 * self.tracker.rate}
        if not await self.tracker.notify(sample, test=True):
            raise HomeAssistantError("No notification destination or notification failed.")
