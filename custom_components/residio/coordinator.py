"""Data coordinator for Residio."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ResidioApiError, ResidioClient
from .auth import ResidioAuthError, ResidioConnectionError
from .const import DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


class ResidioCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """mac -> `Reported` block of the device shadow."""

    def __init__(self, hass: HomeAssistant, client: ResidioClient, thermostats: list[dict[str, str]]) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=SCAN_INTERVAL)
        self.client = client
        self.thermostats = {t["mac"]: t for t in thermostats}

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        data: dict[str, dict[str, Any]] = {}
        try:
            for mac in self.thermostats:
                data[mac] = (await self.client.get_device(mac)).get("Reported") or {}
        except ResidioAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except (ResidioApiError, ResidioConnectionError) as err:
            raise UpdateFailed(str(err)) from err
        return data
