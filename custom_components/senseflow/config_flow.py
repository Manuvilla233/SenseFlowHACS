"""Formulario para añadir la integración desde Ajustes → Integraciones."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import SenseFlowApi, SenseFlowAuthError, SenseFlowError
from .const import DOMAIN

PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_EMAIL): TextSelector(
            TextSelectorConfig(type=TextSelectorType.EMAIL, autocomplete="username")
        ),
        vol.Required(CONF_PASSWORD): PASSWORD_SELECTOR,
    }
)
REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_PASSWORD): PASSWORD_SELECTOR})


class SenseFlowConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _probar_login(self, datos: Mapping[str, Any]) -> tuple[int | None, dict[str, str]]:
        """Intenta el login. Devuelve (user_id, errores para el formulario)."""
        api = SenseFlowApi(
            async_get_clientsession(self.hass), datos[CONF_EMAIL], datos[CONF_PASSWORD]
        )
        try:
            await api.login()
        except SenseFlowAuthError:
            return None, {"base": "invalid_auth"}
        except SenseFlowError:
            return None, {"base": "cannot_connect"}
        return api.user_id, {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Primer paso: pedir email y contraseña."""
        errors: dict[str, str] = {}
        if user_input is not None:
            user_id, errors = await self._probar_login(user_input)
            if not errors:
                # El id de usuario identifica la cuenta: así no se añade dos veces
                await self.async_set_unique_id(str(user_id))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=user_input[CONF_EMAIL], data=user_input
                )
        return self.async_show_form(
            step_id="user",
            # Si hubo error, rellenamos de nuevo el email para no tener que reescribirlo
            data_schema=self.add_suggested_values_to_schema(
                USER_SCHEMA, {CONF_EMAIL: (user_input or {}).get(CONF_EMAIL)}
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """HA llama a esto si la contraseña guardada deja de funcionar."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            datos = {**entry.data, CONF_PASSWORD: user_input[CONF_PASSWORD]}
            user_id, errors = await self._probar_login(datos)
            if not errors:
                await self.async_set_unique_id(str(user_id))
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(entry, data=datos)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=REAUTH_SCHEMA,
            description_placeholders={"email": entry.data[CONF_EMAIL]},
            errors=errors,
        )
