"""Config flow: Resideo email/password, with browser sign-in fallback (CAPTCHA) and reauth."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .auth import (
    AuthorizeRequest, ResidioAuth, ResidioAuthError, ResidioConnectionError,
    build_authorize_request, jwt_claims, parse_redirect,
)
from .const import CONF_REFRESH_TOKEN, DOMAIN


class ResidioConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._authorize: AuthorizeRequest | None = None
        self._reauth = False

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                tok = await ResidioAuth(async_get_clientsession(self.hass)).login(
                    user_input["email"], user_input["password"]
                )
                return await self._finish(tok)
            except ResidioAuthError as err:
                if err.code == "invalid_credentials":
                    errors["base"] = "invalid_auth"
                else:  # captcha / bot detection / unexpected: let the user sign in via browser
                    return await self.async_step_browser()
            except ResidioConnectionError:
                errors["base"] = "cannot_connect"
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required("email"): str, vol.Required("password"): str}),
            errors=errors,
        )

    async def async_step_browser(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if self._authorize is None:
            self._authorize = build_authorize_request()
        if user_input is not None:
            try:
                code = parse_redirect(user_input["redirect"], self._authorize.state)
                tok = await ResidioAuth(async_get_clientsession(self.hass)).exchange_code(
                    code, self._authorize.verifier
                )
                return await self._finish(tok)
            except ResidioAuthError:
                errors["base"] = "invalid_code"
            except ResidioConnectionError:
                errors["base"] = "cannot_connect"
        return self.async_show_form(
            step_id="browser",
            data_schema=vol.Schema({vol.Required("redirect"): str}),
            description_placeholders={"url": self._authorize.url},
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        self._reauth = True
        return await self.async_step_user()

    async def _finish(self, tok: dict[str, Any]) -> ConfigFlowResult:
        refresh = tok.get("refresh_token")
        if not refresh:
            raise ResidioAuthError("no refresh token", "unexpected")
        claims = jwt_claims(tok.get("id_token")) or jwt_claims(tok.get("access_token"))
        await self.async_set_unique_id(str(claims.get("sub") or claims.get("email") or "residio"))
        data = {CONF_REFRESH_TOKEN: refresh}
        if self._reauth:
            self._abort_if_unique_id_mismatch()
            return self.async_update_reload_and_abort(self._get_reauth_entry(), data=data)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=claims.get("email") or "Residio", data=data)
