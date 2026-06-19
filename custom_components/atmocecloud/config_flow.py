"""Config flow for Atmoce Cloud."""
from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import AtmoceCloudApiError, AtmoceCloudClient
from .const import (
    CONF_APP_KEY,
    CONF_APP_SECRET,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_APP_KEY): str,
        vol.Required(CONF_APP_SECRET): str,
    }
)


class AtmoceCloudConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Atmoce Cloud."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> Any:
        errors: dict[str, str] = {}

        if user_input is not None:
            app_key = user_input[CONF_APP_KEY]
            app_secret = user_input[CONF_APP_SECRET]

            await self.async_set_unique_id(app_key)
            self._abort_if_unique_id_configured()

            session = async_get_clientsession(self.hass)
            client = AtmoceCloudClient(session, app_key, app_secret)
            try:
                await client.async_login()
            except AtmoceCloudApiError:
                errors["base"] = "invalid_auth"
            else:
                return self.async_create_entry(
                    title="Atmoce Cloud",
                    data={
                        CONF_APP_KEY: app_key,
                        CONF_APP_SECRET: app_secret,
                    },
                )

        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_DATA_SCHEMA, errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> AtmoceCloudOptionsFlow:
        return AtmoceCloudOptionsFlow(config_entry)


class AtmoceCloudOptionsFlow(OptionsFlow):
    """Handle options for Atmoce Cloud (poll rate)."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> Any:
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        current_scan_interval = self.config_entry.options.get(
            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
        )

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SCAN_INTERVAL, default=current_scan_interval
                    ): vol.All(vol.Coerce(int), vol.Range(min=30)),
                }
            ),
        )
