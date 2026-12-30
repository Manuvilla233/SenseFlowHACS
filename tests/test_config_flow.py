"""Pruebas del formulario de configuración (sin red: el login es simulado)."""

from unittest.mock import patch

from homeassistant import config_entries
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.senseflow.api import SenseFlowAuthError, SenseFlowError
from custom_components.senseflow.const import DOMAIN

DATOS = {CONF_EMAIL: "yo@example.com", CONF_PASSWORD: "secreta"}
LOGIN = "custom_components.senseflow.config_flow.SenseFlowApi.login"


async def _login_ok(self):
    self.user_id = 1234


async def test_login_correcto(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM

    with (
        patch(LOGIN, _login_ok),
        # Evitamos que intente arrancar la integración de verdad
        patch("custom_components.senseflow.async_setup_entry", return_value=True),
    ):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], DATOS)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "yo@example.com"
    assert result["data"] == DATOS
    assert result["result"].unique_id == "1234"


async def test_errores_y_reintento(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    with patch(LOGIN, side_effect=SenseFlowAuthError("mal")):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], DATOS)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}

    with patch(LOGIN, side_effect=SenseFlowError("caído")):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], DATOS)
    assert result["errors"] == {"base": "cannot_connect"}

    # Tras corregir, se puede terminar en el mismo formulario
    with (
        patch(LOGIN, _login_ok),
        patch("custom_components.senseflow.async_setup_entry", return_value=True),
    ):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], DATOS)
    assert result["type"] is FlowResultType.CREATE_ENTRY
