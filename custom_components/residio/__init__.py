"""The Residio Thermostat integration."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ResidioApiError, ResidioClient
from .auth import ResidioAuthError, ResidioConnectionError
from .const import CONF_REFRESH_TOKEN, DOMAIN
from .coordinator import ResidioCoordinator

PLATFORMS = ["climate", "sensor"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    async def _save_token(token: str) -> None:  # Auth0 rotates refresh tokens
        hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_REFRESH_TOKEN: token})

    client = ResidioClient(async_get_clientsession(hass), entry.data[CONF_REFRESH_TOKEN], _save_token)
    try:
        thermostats = await client.get_thermostats()
    except ResidioAuthError as err:
        raise ConfigEntryAuthFailed(str(err)) from err
    except (ResidioApiError, ResidioConnectionError) as err:
        raise ConfigEntryNotReady(str(err)) from err

    coordinator = ResidioCoordinator(hass, client, thermostats)
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id)
    return ok
