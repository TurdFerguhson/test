"""Climate platform for Residio. Device temperatures are always °F; HA converts for display."""
from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ClimateEntity, ClimateEntityFeature, HVACAction, HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ResidioCoordinator

MODE_TO_HA = {
    "Heat": HVACMode.HEAT, "Cool": HVACMode.COOL, "Off": HVACMode.OFF,
    "Auto": HVACMode.HEAT_COOL, "EmergencyHeat": HVACMode.HEAT,
}
HA_TO_MODE = {HVACMode.HEAT: "Heat", HVACMode.COOL: "Cool", HVACMode.OFF: "Off", HVACMode.HEAT_COOL: "Auto"}
ACTION = {"Heat": HVACAction.HEATING, "Cool": HVACAction.COOLING, "EquipmentOff": HVACAction.IDLE}
FAN_TO_HA = {"Auto": "auto", "On": "on", "Circulate": "diffuse"}
HA_TO_FAN = {v: k for k, v in FAN_TO_HA.items()}


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    coord: ResidioCoordinator = hass.data[DOMAIN][entry.entry_id]
    add(ResidioClimate(coord, mac) for mac in coord.thermostats)


class ResidioClimate(CoordinatorEntity[ResidioCoordinator], ClimateEntity):
    _attr_has_entity_name = True
    _attr_name = None
    _attr_temperature_unit = UnitOfTemperature.FAHRENHEIT
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT, HVACMode.COOL, HVACMode.HEAT_COOL]
    _attr_fan_modes = list(HA_TO_FAN)
    _attr_min_temp = 40
    _attr_max_temp = 99
    _attr_target_temperature_step = 1
    _enable_turn_on_off_backwards_compat = False

    def __init__(self, coordinator: ResidioCoordinator, mac: str) -> None:
        super().__init__(coordinator)
        self._mac = mac
        self._attr_unique_id = mac
        info = coordinator.thermostats[mac]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)}, name=info["name"], manufacturer="Resideo", model=info.get("model")
        )

    @property
    def _r(self) -> dict[str, Any]:
        return self.coordinator.data.get(self._mac, {})

    @property
    def available(self) -> bool:
        return super().available and bool(self._r.get("Online", True))

    @property
    def supported_features(self) -> ClimateEntityFeature:
        f = ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF | ClimateEntityFeature.FAN_MODE
        if self.hvac_mode == HVACMode.HEAT_COOL:
            return f | ClimateEntityFeature.TARGET_TEMPERATURE_RANGE
        return f | ClimateEntityFeature.TARGET_TEMPERATURE

    @property
    def hvac_mode(self) -> HVACMode:
        return MODE_TO_HA.get(self._r.get("SystemSwitch"), HVACMode.OFF)

    @property
    def hvac_action(self) -> HVACAction | None:
        if self.hvac_mode == HVACMode.OFF:
            return HVACAction.OFF
        return ACTION.get((self._r.get("OperationStatus") or {}).get("Mode"))

    @property
    def current_temperature(self) -> float | None:
        return self._r.get("DisplayedIndoorTemperature")

    @property
    def current_humidity(self) -> float | None:
        return self._r.get("DisplayedIndoorHumidity")

    @property
    def _sp(self) -> dict[str, Any]:
        return self._r.get("Setpoint") or {}

    @property
    def target_temperature(self) -> float | None:
        return self._sp.get("CoolSetpoint" if self.hvac_mode == HVACMode.COOL else "HeatSetpoint")

    @property
    def target_temperature_low(self) -> float | None:
        return self._sp.get("HeatSetpoint")

    @property
    def target_temperature_high(self) -> float | None:
        return self._sp.get("CoolSetpoint")

    @property
    def fan_mode(self) -> str | None:
        fan = self._r.get("FanSwitch") or self._sp.get("FanSwitch") or {}
        return FAN_TO_HA.get(fan.get("Position"))

    async def _after(self) -> None:
        # Commands return 202; the device applies them within a few seconds.
        await self.coordinator.async_request_refresh()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        await self.coordinator.client.set_mode(self._mac, HA_TO_MODE[hvac_mode])
        await self._after()

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        await self.coordinator.client.set_fan(self._mac, HA_TO_FAN[fan_mode])
        await self._after()

    async def async_set_temperature(self, **kwargs: Any) -> None:
        c = self.coordinator.client
        if (t := kwargs.get(ATTR_TEMPERATURE)) is not None:
            await c.set_setpoint(self._mac, "cool" if self.hvac_mode == HVACMode.COOL else "heat", t)
        if (lo := kwargs.get("target_temp_low")) is not None:
            await c.set_setpoint(self._mac, "heat", lo)
        if (hi := kwargs.get("target_temp_high")) is not None:
            await c.set_setpoint(self._mac, "cool", hi)
        await self._after()
