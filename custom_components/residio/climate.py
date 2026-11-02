"""Climate platform for Residio."""
from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ResidioCoordinator

MODE_TO_HA = {"Heat": HVACMode.HEAT, "Cool": HVACMode.COOL, "Off": HVACMode.OFF, "Auto": HVACMode.HEAT_COOL}
HA_TO_MODE = {v: k for k, v in MODE_TO_HA.items()}
ACTION = {"Heat": HVACAction.HEATING, "Cool": HVACAction.COOLING, "EquipmentOff": HVACAction.IDLE}


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coord: ResidioCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(ResidioClimate(coord, did) for did in coord.data)


class ResidioClimate(CoordinatorEntity[ResidioCoordinator], ClimateEntity):
    _attr_has_entity_name = True
    _attr_name = None

    def __init__(self, coordinator: ResidioCoordinator, device_id: str) -> None:
        super().__init__(coordinator)
        self._id = device_id
        self._attr_unique_id = device_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            name=self._dev.get("userDefinedDeviceName") or self._dev.get("name"),
            manufacturer="Resideo",
            model=self._dev.get("deviceModel"),
        )

    @property
    def _dev(self) -> dict[str, Any]:
        return self.coordinator.data[self._id]

    @property
    def _cv(self) -> dict[str, Any]:
        return self._dev.get("changeableValues", {})

    @property
    def available(self) -> bool:
        return super().available and self._id in self.coordinator.data and self._dev.get("isAlive", True)

    @property
    def temperature_unit(self) -> str:
        return UnitOfTemperature.CELSIUS if self._dev.get("units") == "Celsius" else UnitOfTemperature.FAHRENHEIT

    @property
    def hvac_modes(self) -> list[HVACMode]:
        return [MODE_TO_HA[m] for m in self._dev.get("allowedModes", ["Off"]) if m in MODE_TO_HA]

    @property
    def hvac_mode(self) -> HVACMode:
        return MODE_TO_HA.get(self._cv.get("mode"), HVACMode.OFF)

    @property
    def hvac_action(self) -> HVACAction | None:
        return ACTION.get(self._dev.get("operationStatus", {}).get("mode"))

    @property
    def supported_features(self) -> ClimateEntityFeature:
        f = ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF
        if self.hvac_mode == HVACMode.HEAT_COOL:
            return f | ClimateEntityFeature.TARGET_TEMPERATURE_RANGE
        return f | ClimateEntityFeature.TARGET_TEMPERATURE

    @property
    def current_temperature(self) -> float | None:
        return self._dev.get("indoorTemperature")

    @property
    def current_humidity(self) -> float | None:
        return self._dev.get("indoorHumidity")

    @property
    def target_temperature(self) -> float | None:
        if self.hvac_mode == HVACMode.COOL:
            return self._cv.get("coolSetpoint")
        return self._cv.get("heatSetpoint")

    @property
    def target_temperature_low(self) -> float | None:
        return self._cv.get("heatSetpoint")

    @property
    def target_temperature_high(self) -> float | None:
        return self._cv.get("coolSetpoint")

    @property
    def min_temp(self) -> float:
        key = "minCoolSetpoint" if self.hvac_mode == HVACMode.COOL else "minHeatSetpoint"
        return self._dev.get(key, 7)

    @property
    def max_temp(self) -> float:
        key = "maxHeatSetpoint" if self.hvac_mode == HVACMode.HEAT else "maxCoolSetpoint"
        return self._dev.get(key, 35)

    async def _post(self, **changes: Any) -> None:
        cv = self._cv
        body = {
            "mode": cv.get("mode", "Off"),
            "heatSetpoint": cv.get("heatSetpoint"),
            "coolSetpoint": cv.get("coolSetpoint"),
            "autoChangeoverActive": cv.get("autoChangeoverActive", False),
            **changes,
        }
        body = {k: v for k, v in body.items() if v is not None}
        await self.coordinator.api.set_thermostat(self._id, self._dev["locationID"], body)
        await self.coordinator.async_request_refresh()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        await self._post(mode=HA_TO_MODE[hvac_mode])

    async def async_set_temperature(self, **kwargs: Any) -> None:
        changes: dict[str, Any] = {}
        if (t := kwargs.get(ATTR_TEMPERATURE)) is not None:
            changes["coolSetpoint" if self.hvac_mode == HVACMode.COOL else "heatSetpoint"] = t
        if (lo := kwargs.get("target_temp_low")) is not None:
            changes["heatSetpoint"] = lo
        if (hi := kwargs.get("target_temp_high")) is not None:
            changes["coolSetpoint"] = hi
        if changes:
            await self._post(**changes)
