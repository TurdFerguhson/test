"""Data coordinator for Residio."""
from __future__ import annotations

import logging
from typing import Any

from aiohttp import ClientResponseError

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ResidioApi
from .const import DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


class ResidioCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Maps deviceID -> device dict (with injected `locationID`)."""

    def __init__(self, hass: HomeAssistant, api: ResidioApi) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=SCAN_INTERVAL)
        self.api = api

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        try:
            locations = await self.api.get_locations()
        except ClientResponseError as err:
            if err.status in (401, 403):
                raise ConfigEntryAuthFailed from err
            raise UpdateFailed(f"API error: {err}") from err
        except Exception as err:  # noqa: BLE001
            raise UpdateFailed(f"Error talking to Residio: {err}") from err
        devices: dict[str, dict[str, Any]] = {}
        for loc in locations:
            for dev in loc.get("devices", []):
                if dev.get("deviceType") == "Thermostat" or "changeableValues" in dev:
                    dev["locationID"] = loc["locationID"]
                    devices[dev["deviceID"]] = dev
        return devices
