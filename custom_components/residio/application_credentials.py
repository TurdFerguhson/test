"""Application credentials platform for Residio."""
from __future__ import annotations

from typing import Any

from homeassistant.components.application_credentials import (
    AuthorizationServer,
    ClientCredential,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_entry_oauth2_flow
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import OAUTH2_AUTHORIZE, OAUTH2_TOKEN


class ResidioOAuth2Implementation(config_entry_oauth2_flow.LocalOAuth2Implementation):
    """Honeywell's token endpoint requires HTTP Basic client authentication."""

    async def _token_request(self, data: dict) -> dict:
        import aiohttp

        session = async_get_clientsession(self.hass)
        payload = {k: v for k, v in data.items() if k not in ("client_id", "client_secret")}
        resp = await session.post(
            self.token_url,
            data=payload,
            auth=aiohttp.BasicAuth(self.client_id, self.client_secret),
        )
        resp.raise_for_status()
        return {**(await resp.json())}


async def async_get_auth_implementation(
    hass: HomeAssistant, auth_domain: str, credential: ClientCredential
) -> config_entry_oauth2_flow.AbstractOAuth2Implementation:
    return ResidioOAuth2Implementation(
        hass,
        auth_domain,
        credential.client_id,
        credential.client_secret,
        OAUTH2_AUTHORIZE,
        OAUTH2_TOKEN,
    )


async def async_get_authorization_server(hass: HomeAssistant) -> AuthorizationServer:
    return AuthorizationServer(OAUTH2_AUTHORIZE, OAUTH2_TOKEN)
