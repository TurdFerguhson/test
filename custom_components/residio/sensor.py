"""Outdoor temperature / humidity sensors for Residio."""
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

# (key, name, device_class, unit or None for thermostat units)
SENSORS = [
    ("outdoorTemperature", "Outdoor temperature", SensorDeviceClass.TEMPERATURE, None),
    ("outdoorHumidity", "Outdoor humidity", SensorDeviceClass.HUMIDITY, PERCENTAGE),
]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coord: ResidioCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        ResidioSensor(coord, did, *s) for did, dev in coord.data.items() for s in SENSORS if s[0] in dev
    )


class ResidioSensor(CoordinatorEntity[ResidioCoordinator], SensorEntity):
    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, device_id, key, name, dclass, unit) -> None:
        super().__init__(coordinator)
        self._id, self._key = device_id, key
        self._attr_name = name
        self._attr_device_class = dclass
        self._unit = unit
        self._attr_unique_id = f"{device_id}_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, device_id)})

    @property
    def native_unit_of_measurement(self) -> str | None:
        if self._unit:
            return self._unit
        c = self.coordinator.data[self._id].get("units") == "Celsius"
        return UnitOfTemperature.CELSIUS if c else UnitOfTemperature.FAHRENHEIT

    @property
    def native_value(self):
        return self.coordinator.data[self._id].get(self._key)
