"""Config flow: set up the board from the UI (Settings > Devices & services > Add integration)."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_API_KEY, CONF_HOST
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import VestaboardAuthError, VestaboardError, async_check, async_enable
from .const import (
    CONF_AI_TASK_ENTITY,
    CONF_BUILTIN_LIBRARY,
    CONF_ENABLEMENT_TOKEN,
    CONF_LIBRARY_DIR,
    CONF_MIN_INTERVAL,
    CONF_MODEL,
    DEFAULT_LIBRARY_DIR,
    DEFAULT_MIN_INTERVAL,
    DOMAIN,
)

MODEL_SELECTOR = selector.SelectSelector(
    selector.SelectSelectorConfig(options=["flagship", "note"], translation_key="model")
)


def _connection_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema({
        vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "")): str,
        vol.Optional(CONF_ENABLEMENT_TOKEN,
                     description={"suggested_value": defaults.get(CONF_ENABLEMENT_TOKEN)}): str,
        vol.Optional(CONF_API_KEY,
                     description={"suggested_value": defaults.get(CONF_API_KEY)}): str,
        vol.Required(CONF_MODEL, default=defaults.get(CONF_MODEL, "flagship")): MODEL_SELECTOR,
    })


class VestaboardConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _async_resolve_key(self, user_input: dict[str, Any], errors: dict[str, str]) -> str | None:
        """Return a working API key, exchanging the enablement token if that's what we got."""
        host = user_input[CONF_HOST]
        key = (user_input.get(CONF_API_KEY) or "").strip()
        token = (user_input.get(CONF_ENABLEMENT_TOKEN) or "").strip()
        session = async_get_clientsession(self.hass)
        try:
            if key:
                await async_check(session, host, key)
                return key
            if token:
                # One-time exchange; success also proves the host is right.
                return await async_enable(session, host, token)
            errors["base"] = "need_credentials"
        except VestaboardAuthError:
            errors["base"] = "invalid_auth"
        except VestaboardError:
            errors["base"] = "cannot_connect"
        return None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            key = await self._async_resolve_key(user_input, errors)
            if key:
                return self.async_create_entry(
                    title="Vestaboard",
                    data={CONF_HOST: user_input[CONF_HOST].strip(), CONF_API_KEY: key,
                          CONF_MODEL: user_input[CONF_MODEL]},
                )
        return self.async_show_form(
            step_id="user", data_schema=_connection_schema(user_input or {}), errors=errors)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change IP address or key later (Settings > Devices & services > Vestaboard > Reconfigure)."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            if not (user_input.get(CONF_API_KEY) or user_input.get(CONF_ENABLEMENT_TOKEN)):
                user_input[CONF_API_KEY] = entry.data[CONF_API_KEY]  # keep the existing key
            key = await self._async_resolve_key(user_input, errors)
            if key:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={CONF_HOST: user_input[CONF_HOST].strip(), CONF_API_KEY: key,
                                  CONF_MODEL: user_input[CONF_MODEL]},
                )
        defaults = {CONF_HOST: entry.data[CONF_HOST], CONF_MODEL: entry.data.get(CONF_MODEL, "flagship")}
        return self.async_show_form(
            step_id="reconfigure", data_schema=_connection_schema(user_input or defaults), errors=errors)

    async def async_step_import(self, import_data: dict[str, Any]) -> ConfigFlowResult:
        """Move an old `vestaboard_local:` YAML setup into a config entry (one time)."""
        return self.async_create_entry(
            title="Vestaboard",
            data={CONF_HOST: import_data[CONF_HOST], CONF_API_KEY: import_data[CONF_API_KEY],
                  CONF_MODEL: import_data.get(CONF_MODEL, "flagship")},
            options={
                CONF_LIBRARY_DIR: import_data.get(CONF_LIBRARY_DIR, DEFAULT_LIBRARY_DIR),
                CONF_MIN_INTERVAL: import_data.get(CONF_MIN_INTERVAL, DEFAULT_MIN_INTERVAL),
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:
        return VestaboardOptionsFlow()


class VestaboardOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        opts = self.config_entry.options
        schema = vol.Schema({
            vol.Optional(CONF_AI_TASK_ENTITY,
                         description={"suggested_value": opts.get(CONF_AI_TASK_ENTITY)}):
                selector.EntitySelector(selector.EntitySelectorConfig(domain="ai_task")),
            vol.Required(CONF_BUILTIN_LIBRARY, default=opts.get(CONF_BUILTIN_LIBRARY, True)):
                selector.BooleanSelector(),
            vol.Required(CONF_LIBRARY_DIR, default=opts.get(CONF_LIBRARY_DIR, DEFAULT_LIBRARY_DIR)):
                selector.TextSelector(),
            vol.Required(CONF_MIN_INTERVAL, default=opts.get(CONF_MIN_INTERVAL, DEFAULT_MIN_INTERVAL)):
                selector.NumberSelector(selector.NumberSelectorConfig(
                    min=3, max=120, step=1, unit_of_measurement="s",
                    mode=selector.NumberSelectorMode.BOX)),
        })
        return self.async_show_form(step_id="init", data_schema=schema)
