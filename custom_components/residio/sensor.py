"""Humidity / outdoor sensors for Residio."""
from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ResidioCoordinator

# key, name, device class, unit. Outdoor temp unit follows the account's locale and isn't
# reported reliably, so only humidity is exposed for outdoor; add temperature once verified.
SENSORS = [
    ("DisplayedOutdoorHumidity", "Outdoor humidity", SensorDeviceClass.HUMIDITY, PERCENTAGE),
]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    coord: ResidioCoordinator = hass.data[DOMAIN][entry.entry_id]
    add(ResidioSensor(coord, mac, *s) for mac in coord.thermostats for s in SENSORS)


class ResidioSensor(CoordinatorEntity[ResidioCoordinator], SensorEntity):
    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, mac, key, name, dclass, unit) -> None:
        super().__init__(coordinator)
        self._mac, self._key = mac, key
        self._attr_name = name
        self._attr_device_class = dclass
        self._attr_native_unit_of_measurement = unit
        self._attr_unique_id = f"{mac}_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, mac)})

    @property
    def native_value(self):
        return self.coordinator.data.get(self._mac, {}).get(self._key)
