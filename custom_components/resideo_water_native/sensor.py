"""Valve and raw diagnostic readings."""
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN


class WaterEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key, title):
        super().__init__(coordinator)
        entry = coordinator.entry
        self.key = key
        self._attr_name = title
        self._attr_unique_id = entry.unique_id + ":" + key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)}, name="Resideo L5 — " + entry.data["name"],
            manufacturer="Resideo", model="L5")
   
    @property
    def available(self):
        return super().available and self.coordinator.data.get(self.key) is not None


class WaterSensor(WaterEntity, SensorEntity):
    def __init__(self, coordinator, key, title, diagnostic=False):
        super().__init__(coordinator, key, title)
        if diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        return self.coordinator.data.get(self.key)


async def async_setup_entry(hass, entry, async_add_entities):
    c = entry.runtime_data
    async_add_entities([
        WaterSensor(c, "valve", "Vožtuvo būsena"),
        WaterSensor(c, "deviceTemperature", "Įrenginio temperatūra (API)", True),
        WaterSensor(c, "motorCurrentAverage", "Variklio vidutinė srovė (API)", True),
        WaterSensor(c, "motorCurrentMax", "Variklio didžiausia srovė (API)", True),
        WaterSensor(c, "motorCycles", "Variklio ciklai (API)", True),
        WaterSensor(c, "runningTime", "Veikimo laikas (API)", True),
    ])
