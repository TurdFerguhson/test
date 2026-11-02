"""Thin client for the Resideo / Honeywell Home v2 cloud API."""
from __future__ import annotations

from typing import Any

from aiohttp import ClientSession

from homeassistant.helpers import config_entry_oauth2_flow

from .const import API_BASE


class ResidioApi:
    def __init__(
        self,
        session: config_entry_oauth2_flow.OAuth2Session,
        websession: ClientSession,
        api_key: str,
    ) -> None:
        self._session = session
        self._web = websession
        self._key = api_key

    async def _request(self, method: str, path: str, **kw: Any) -> Any:
        await self._session.async_ensure_token_valid()
        params = {"apikey": self._key, **kw.pop("params", {})}
        resp = await self._web.request(
            method,
            f"{API_BASE}{path}",
            params=params,
            headers={"Authorization": f"Bearer {self._session.token['access_token']}"},
            **kw,
        )
        resp.raise_for_status()
        if resp.content_type == "application/json":
            return await resp.json()
        return None

    async def get_locations(self) -> list[dict[str, Any]]:
        """Return locations, each with a `devices` list (full device state)."""
        return await self._request("GET", "/v2/locations")

    async def set_thermostat(self, device_id: str, location_id: str, body: dict[str, Any]) -> None:
        await self._request(
            "POST",
            f"/v2/devices/thermostats/{device_id}",
            params={"locationId": location_id},
            json=body,
        )
