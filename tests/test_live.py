"""Prueba REAL contra el broker de SenseFlow y el difusor de la cuenta.

No hace login: toma las credenciales MQTT y la lista de difusores de
senseflow_respuestas.json (generado por senseflow_test.py). Si no existe, se salta.
Solo toca la LUZ del difusor y la deja apagada al terminar.

Ejecutar:  .venv-ha/bin/pytest tests/test_live.py -v
"""

import asyncio
import json
from pathlib import Path
import socket
from unittest.mock import patch

import pytest
import pytest_socket
from pytest_homeassistant_custom_component import plugins as ha_plugins
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD, STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.senseflow.api import SenseFlowApi
from custom_components.senseflow.const import DOMAIN

RESPUESTAS = Path(__file__).parent.parent / "senseflow_respuestas.json"

pytestmark = pytest.mark.skipif(not RESPUESTAS.exists(), reason="falta senseflow_respuestas.json")


@pytest.fixture
def con_red(monkeypatch):
    """El entorno de pruebas de HA bloquea internet y el DNS; aquí los necesitamos."""
    pytest_socket._remove_restrictions()
    monkeypatch.setattr(socket, "getaddrinfo", ha_plugins._real_getaddrinfo)
    yield


async def _esperar(hass: HomeAssistant, condicion, segundos: float = 15) -> None:
    """Espera hasta que condicion() sea cierta (los mensajes MQTT tardan ~1 s)."""
    for _ in range(int(segundos * 10)):
        if condicion():
            return
        await asyncio.sleep(0.1)
        await hass.async_block_till_done()
    raise AssertionError("Se acabó el tiempo esperando al difusor")


async def test_difusor_real(hass: HomeAssistant, con_red) -> None:
    respuestas = json.loads(RESPUESTAS.read_text(encoding="utf-8"))
    mqtt_info = respuestas["POST /mqtt/userinfo"]["data"]
    lista = respuestas["POST /device/list"]["data"]

    async def post_falso(self, path, body=None):
        """Sustituye solo la petición HTTP: el resto de SenseFlowApi es el real."""
        return {
            "/user/login": {"access_token": "no-se-usa", "user_id": mqtt_info["user_id"]},
            "/mqtt/userinfo": mqtt_info,
            "/device/list": lista,
        }[path]

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=str(mqtt_info["user_id"]),
        data={CONF_EMAIL: "prueba@example.com", CONF_PASSWORD: "no-se-usa"},
    )
    entry.add_to_hass(hass)

    with patch.object(SenseFlowApi, "_post", post_falso):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED

    hub = entry.runtime_data
    sn = next(iter(hub.devices))
    registro = er.async_get(hass)

    def entidad(dominio: str, clave: str) -> str:
        entity_id = registro.async_get_entity_id(dominio, DOMAIN, f"{sn}_{clave}")
        assert entity_id, f"no existe la entidad {dominio} {clave}"
        return entity_id

    switch_id = entidad("switch", "power")
    light_id = entidad("light", "light")
    number_id = entidad("number", "intensity")
    for clave in ("pause", "runtime", "signal"):
        entidad("sensor", clave)

    # 1. Conecta y recibe el estado: las entidades dejan de estar "unavailable"
    await _esperar(hass, lambda: hass.states.get(switch_id).state in (STATE_ON, STATE_OFF))
    print("\nEstado recibido:", hub.states[sn])
    print("Info recibida:", hub.info[sn])
    print("Entidades:", switch_id, light_id, number_id)
    assert float(hass.states.get(number_id).state) == hub.states[sn]["level"]

    # 2. Encender la luz al ~30 % y comprobar que el difusor lo confirma
    await hass.services.async_call(
        "light", "turn_on", {"entity_id": light_id, "brightness_pct": 30}, blocking=True
    )
    await _esperar(hass, lambda: hass.states.get(light_id).state == STATE_ON)
    await _esperar(hass, lambda: hub.states[sn].get("brightness") == 30)
    print("Luz:", hass.states.get(light_id).state, hass.states.get(light_id).attributes)

    # 3. Apagarla
    await hass.services.async_call(
        "light", "turn_off", {"entity_id": light_id}, blocking=True
    )
    await _esperar(hass, lambda: hass.states.get(light_id).state == STATE_OFF)

    # 4. Descargar la integración: la conexión MQTT se cierra limpiamente
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
