"""Config flow for Residio (OAuth2 + consumer key)."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlowResult
from homeassistant.helpers import config_entry_oauth2_flow

from .const import CONF_API_KEY, DOMAIN


class OAuth2FlowHandler(
    config_entry_oauth2_flow.AbstractOAuth2FlowHandler, domain=DOMAIN
):
    """Handle the OAuth2 config flow."""

    DOMAIN = DOMAIN
    VERSION = 1

    @property
    def logger(self) -> logging.Logger:
        return logging.getLogger(__name__)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the consumer key (sent as ?apikey= on every request)."""
        if user_input is not None:
            self._api_key = user_input[CONF_API_KEY]
            return await super().async_step_user()
        return self.async_show_form(
            step_id="user", data_schema=vol.Schema({vol.Required(CONF_API_KEY): str})
        )

    async def async_oauth_create_entry(self, data: dict[str, Any]) -> ConfigFlowResult:
        data[CONF_API_KEY] = self._api_key
        await self.async_set_unique_id(self._api_key)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title="Residio", data=data)
