"""Integración de los difusores SenseFlow para Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONF_EMAIL,
    CONF_PASSWORD,
    EVENT_HOMEASSISTANT_STOP,
    Platform,
)
from homeassistant.core import Event, HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SenseFlowApi, SenseFlowAuthError, SenseFlowError
from .const import DOMAIN
from .hub import SenseFlowHub

PLATFORMS = [Platform.LIGHT, Platform.NUMBER, Platform.SENSOR, Platform.SWITCH]

# Un ConfigEntry cuyo "runtime_data" es nuestro hub (así las plataformas lo encuentran)
type SenseFlowConfigEntry = ConfigEntry[SenseFlowHub]


async def async_setup_entry(hass: HomeAssistant, entry: SenseFlowConfigEntry) -> bool:
    """Se ejecuta al añadir la integración y cada vez que arranca HA."""
    api = SenseFlowApi(
        async_get_clientsession(hass), entry.data[CONF_EMAIL], entry.data[CONF_PASSWORD]
    )
    try:
        await api.login()
        credentials = await api.get_mqtt_credentials()
        devices = await api.get_devices()
    except SenseFlowAuthError as err:
        # HA mostrará un aviso para volver a introducir la contraseña
        raise ConfigEntryAuthFailed(
            translation_domain=DOMAIN,
            translation_key="invalid_auth",
        ) from err
    except SenseFlowError as err:
        # HA lo reintentará más tarde por su cuenta
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="cannot_connect",
            translation_placeholders={"error": str(err)},
        ) from err

    hub = SenseFlowHub(hass, entry, api, devices, credentials)
    await hub.async_start()
    entry.runtime_data = hub
    # Al descargar la integración (o al apagar HA) cerramos la conexión MQTT
    entry.async_on_unload(hub.async_stop)

    async def _al_parar_ha(event: Event) -> None:
        await hub.async_stop()

    entry.async_on_unload(
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, _al_parar_ha)
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SenseFlowConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
