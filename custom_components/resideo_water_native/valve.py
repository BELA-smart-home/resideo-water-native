"""Experimental opt-in L5 valve entity. No automatic valve actions."""
from homeassistant.components.valve import ValveDeviceClass, ValveEntity, ValveEntityFeature
from homeassistant.exceptions import HomeAssistantError

from .sensor import WaterEntity
from .protocol.errors import ResideoError


class WaterValve(WaterEntity, ValveEntity):
    _attr_device_class = ValveDeviceClass.WATER
    _attr_reports_position = False
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator):
        super().__init__(coordinator, "valve", "Valve control (experimental)")
        self._attr_unique_id = coordinator.entry.unique_id + ":control_valve"
        self._attr_supported_features = ValveEntityFeature.CLOSE
        if coordinator.entry.options.get("allow_open") is True:
            self._attr_supported_features |= ValveEntityFeature.OPEN

    @property
    def available(self):
        return (super().available and self.coordinator.data.get("online") is True
                and self.coordinator.data.get("valve") in ("open", "closed", "opening", "closing"))

    @property
    def is_closed(self):
        state = self.coordinator.data.get("valve")
        return {"open": False, "closed": True}.get(state)

    @property
    def is_opening(self):
        return self.coordinator.data.get("valve") == "opening"

    @property
    def is_closing(self):
        return self.coordinator.data.get("valve") == "closing"

    async def _change(self, goal):
        entry = self.coordinator.entry
        try:
            data = await self.coordinator.client.change_valve(
                entry.data["location_id"], entry.data["titan_id"], goal,
                allow_open=entry.options.get("allow_open") is True)
        except ResideoError as err:
            # Protocol exceptions deliberately omit token, IDs and response bodies.
            await self.coordinator.async_request_refresh()
            raise HomeAssistantError(str(err)) from None
        self.coordinator.async_set_updated_data(data)

    async def async_close_valve(self, **kwargs):
        await self._change("closed")

    async def async_open_valve(self, **kwargs):
        await self._change("open")


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([WaterValve(entry.runtime_data)])
