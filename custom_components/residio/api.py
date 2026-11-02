"""Authenticated client for api.ha.resideo.com (private Resideo consumer API)."""
from __future__ import annotations

import asyncio
import base64
import json
import time
from collections.abc import Awaitable, Callable
from typing import Any

import aiohttp

from .auth import ResidioAuth, ResidioAuthError, ResidioConnectionError
from .const import (
    ACCOUNTS_PATH, API_BASE, APIM_KEY, APP_UA, CHANNEL_ID, THERMOSTAT_V1, THERMOSTAT_V2, TOKEN_MARGIN,
)


def _is_thermostat(global_id: str | None, device_type: str) -> bool:
    """Global id decodes to e.g. 'LyricThermostatDevice:<MAC>' (same test as sfcodes/ha-resideo)."""
    kind = ""
    if global_id:
        try:
            kind = base64.b64decode(global_id + "=" * (-len(global_id) % 4)).decode("utf-8", "ignore").split(":", 1)[0]
        except Exception:  # noqa: BLE001
            pass
    low = device_type.lower()
    return "thermostat" in kind.lower() or "thermostat" in low or "lyric" in low


class ResidioApiError(Exception):
    def __init__(self, msg: str, status: int | None = None) -> None:
        super().__init__(msg)
        self.status = status


class ResidioClient:
    def __init__(
        self,
        session: aiohttp.ClientSession,
        refresh_token: str,
        token_updated: Callable[[str], Awaitable[None]] | None = None,
    ) -> None:
        self._s = session
        self._auth = ResidioAuth(session)
        self._refresh = refresh_token
        self._access: str | None = None
        self._exp = 0.0
        self._cb = token_updated
        self._lock = asyncio.Lock()  # Auth0 rotates refresh tokens; never refresh concurrently

    async def _token(self) -> str:
        if self._access and self._exp - time.time() > TOKEN_MARGIN:
            return self._access
        async with self._lock:
            if self._access and self._exp - time.time() > TOKEN_MARGIN:
                return self._access
            tok = await self._auth.refresh(self._refresh)
            self._access = tok["access_token"]
            self._exp = time.time() + int(tok.get("expires_in", 3600))
            if (new := tok.get("refresh_token")) and new != self._refresh:
                self._refresh = new
                if self._cb:
                    await self._cb(new)
            return self._access

    async def _request(self, method: str, path: str, retry: bool = True, **kw: Any) -> Any:
        headers = {
            "Authorization": f"Bearer {await self._token()}",
            "Accept": "application/json",
            "Ocp-Apim-Subscription-Key": APIM_KEY,
            "User-Agent": APP_UA,
        }
        try:
            async with self._s.request(
                method, API_BASE + path, headers=headers, timeout=aiohttp.ClientTimeout(total=30), **kw
            ) as r:
                if r.status == 401:
                    if retry:
                        self._exp = 0.0
                        return await self._request(method, path, retry=False, **kw)
                    raise ResidioAuthError("Unauthorized", "unauthorized")
                text = await r.text()
                if not 200 <= r.status < 300:
                    raise ResidioApiError(f"{method} {path} -> {r.status}", r.status)
                try:
                    return json.loads(text) if text else None
                except ValueError:
                    return text
        except (aiohttp.ClientError, TimeoutError) as err:
            raise ResidioConnectionError(str(err)) from err

    async def get_thermostats(self) -> list[dict[str, str]]:
        """[{mac, name, model}] for every thermostat in the account."""
        acc = await self._request("GET", ACCOUNTS_PATH)
        out = []
        for cu in (acc.get("data") or {}).get("consumerUsers") or []:
            for loc in ((cu.get("consumerAccount") or {}).get("locations")) or []:
                for cd in loc.get("consumerDevices") or []:
                    dev = cd.get("device") or {}
                    gdt = str(dev.get("globalDeviceType") or "")
                    if dev.get("deviceId") and _is_thermostat(dev.get("id"), gdt):
                        out.append({"mac": dev["deviceId"], "name": cd.get("name") or dev["deviceId"], "model": gdt})
        return out

    async def get_device(self, mac: str) -> dict[str, Any]:
        """Device shadow: {DeviceId, Reported{...}, Desired{...}}. Temperatures are °F."""
        return await self._request("GET", THERMOSTAT_V2.format(mac=mac))

    async def _command(self, mac: str, name: str, body: dict[str, Any]) -> None:
        # NEVER send a bare {"ChannelId"} body: the cloud applies a default (e.g. mode Off).
        await self._request(
            "PUT", f"{THERMOSTAT_V1.format(mac=mac)}/{name}",
            json={**body, "ChannelId": CHANNEL_ID},
        )

    async def set_setpoint(self, mac: str, kind: str, value: float, status: str = "PermanentHold") -> None:
        await self._command(mac, f"{kind}Setpoint", {"SetpointStatus": status, "SetpointValue": float(value)})

    async def set_mode(self, mac: str, mode: str) -> None:
        await self._command(mac, "systemSwitch", {"SystemSwitchValue": mode})

    async def set_fan(self, mac: str, position: str) -> None:
        await self._command(mac, "fanSwitch", {"FanSwitch": {"Position": position, "Speed": 1}})
