"""Cloud-reported water leak and connectivity; no switching or valve control."""
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity

from .sensor import WaterEntity


class WaterBinary(WaterEntity, BinarySensorEntity):
    def __init__(self, coordinator, key, title, device_class):
        super().__init__(coordinator, key, title)
        self._attr_device_class = device_class

    @property
    def is_on(self):
        return self.coordinator.data.get(self.key)


async def async_setup_entry(hass, entry, async_add_entities):
    c = entry.runtime_data
    async_add_entities([
        WaterBinary(c, "leak", "Vandens nuotėkis", BinarySensorDeviceClass.MOISTURE),
        WaterBinary(c, "online", "Ryšys", BinarySensorDeviceClass.CONNECTIVITY),
    ])
