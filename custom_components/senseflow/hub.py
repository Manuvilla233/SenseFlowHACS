"""Conexión MQTT con SenseFlow y estado de los difusores.

paho-mqtt trabaja en su propio hilo (thread). Home Assistant, en cambio, lo
hace todo en un único bucle de eventos (event loop) que no se puede tocar desde
otro hilo. Por eso los callbacks de paho (_on_connect, _on_message...) no
cambian nada directamente: pasan el trabajo al bucle de HA con
hass.loop.call_soon_threadsafe(...).
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import json
import logging
import time
from typing import Any

import paho.mqtt.client as mqtt

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util.ssl import client_context

from .api import (
    MqttCredentials,
    SenseFlowApi,
    SenseFlowAuthError,
    SenseFlowDevice,
    SenseFlowError,
)
from .const import (
    CMD_GET_INFO,
    CMD_GET_STATE,
    CMD_SET_STATE,
    CMD_STATE_CHANGED,
    DOMAIN,
    MQTT_HOST,
    MQTT_PORT,
    MQTT_WS_PATH,
)

_LOGGER = logging.getLogger(__name__)

# Cada cuánto volvemos a pedir el estado completo, por si se perdió algún aviso
RESYNC_INTERVAL = timedelta(minutes=5)
# Si un difusor no contesta en este tiempo, lo damos por desconectado
DEVICE_TIMEOUT = 2 * RESYNC_INTERVAL + timedelta(minutes=1)
# Tiempo mínimo entre dos renovaciones de credenciales (para no abusar del login)
CREDENTIALS_REFRESH_COOLDOWN = timedelta(minutes=10)
# Códigos de "usuario o contraseña incorrectos" / "no autorizado" al conectar
# (4 y 5 en MQTT 3.1.1; 134 y 135 es como los traduce paho 2)
MQTT_AUTH_FAILURES = {4, 5, 134, 135}
# Código MQTT 5 cuando otra sesión (p. ej. la app oficial) conecta con el mismo client_id
MQTT_SESSION_TAKEN_OVER = 142
# Espera antes de reconectar si la app oficial nos ha desplazado, para no pelearnos con ella
SESSION_TAKEOVER_DELAY = 60
RECONNECT_MIN_DELAY = 1
RECONNECT_MAX_DELAY = 120


class SenseFlowHub:
    """Mantiene la conexión MQTT y el último estado conocido de cada difusor."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        api: SenseFlowApi,
        devices: list[SenseFlowDevice],
        credentials: MqttCredentials,
    ) -> None:
        self.hass = hass
        self._entry = entry
        self._api = api
        self._credentials = credentials
        self.devices = {device.sn: device for device in devices}
        # Estado (cmd 3/4) e información (cmd 5) de cada difusor, por número de serie
        self.states: dict[str, dict[str, Any]] = {sn: {} for sn in self.devices}
        self.info: dict[str, dict[str, Any]] = {sn: {} for sn in self.devices}
        self.connected = False
        self._last_seen: dict[str, float] = {}
        self._listeners: list[Callable[[], None]] = []
        self._client: mqtt.Client | None = None
        self._unsub_resync: Callable[[], None] | None = None
        # Acabamos de pedir las credenciales al arrancar
        self._last_credentials_refresh = time.monotonic()

    # --- Arranque y parada --------------------------------------------------

    async def async_start(self) -> None:
        # Crear el cliente y arrancar su hilo se hace fuera del bucle de HA
        # (en un "executor") para no bloquearlo ni un instante.
        self._client = await self.hass.async_add_executor_job(self._start_client)
        self._unsub_resync = async_track_time_interval(
            self.hass, self._resync, RESYNC_INTERVAL
        )

    def _start_client(self) -> mqtt.Client:
        client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            # El broker de SenseFlow exige exactamente app_<user_id> como client_id
            # (cualquier otro identificador es rechazado con "Not authorized").
            client_id=f"app_{self._api.user_id}",
            transport="websockets",
            # MQTT 5 permite distinguir "Session taken over" (142) cuando la app
            # oficial se conecta con la misma cuenta y evitar reconectar al segundo.
            protocol=mqtt.MQTTv5,
        )
        client.ws_set_options(path=MQTT_WS_PATH)
        client.tls_set_context(client_context())
        client.username_pw_set(self._credentials.username, self._credentials.password)
        client.reconnect_delay_set(
            min_delay=RECONNECT_MIN_DELAY, max_delay=RECONNECT_MAX_DELAY
        )
        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        # connect_async no conecta todavía: lo hace el hilo de loop_start(), que
        # además reconecta solo si se cae la conexión.
        client.connect_async(MQTT_HOST, MQTT_PORT, keepalive=60, clean_start=True)
        client.loop_start()
        return client

    async def async_stop(self) -> None:
        if self._unsub_resync:
            self._unsub_resync()
            self._unsub_resync = None
        if self._client:
            await self.hass.async_add_executor_job(self._stop_client, self._client)
            self._client = None

    @staticmethod
    def _stop_client(client: mqtt.Client) -> None:
        client.disconnect()
        client.loop_stop()  # espera a que termine el hilo

    # --- Callbacks de paho (se ejecutan en el hilo de paho) -----------------

    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        if reason_code.is_failure:
            _LOGGER.warning("El broker de SenseFlow rechazó la conexión: %s", reason_code)
            if reason_code.value in MQTT_AUTH_FAILURES:
                self.hass.loop.call_soon_threadsafe(self._schedule_credentials_refresh)
            return
        # Restauramos la reconexión rápida por si veníamos de una pausa por Session taken over
        client.reconnect_delay_set(
            min_delay=RECONNECT_MIN_DELAY, max_delay=RECONNECT_MAX_DELAY
        )
        # Solo nos suscribimos a NUESTROS difusores
        for device in self.devices.values():
            client.subscribe(self._topic(device, "reply"))
        self.hass.loop.call_soon_threadsafe(self._handle_connected)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties) -> None:
        if reason_code.value == MQTT_SESSION_TAKEN_OVER:
            _LOGGER.info(
                "Otra sesión de SenseFlow (p. ej. la app oficial) ha tomado la conexión; "
                "reintentando en %d s",
                SESSION_TAKEOVER_DELAY,
            )
            client.reconnect_delay_set(
                min_delay=SESSION_TAKEOVER_DELAY, max_delay=RECONNECT_MAX_DELAY
            )
        elif reason_code.is_failure:
            _LOGGER.warning("Desconectado de SenseFlow (%s), reintentando", reason_code)
        self.hass.loop.call_soon_threadsafe(self._handle_disconnected)

    def _on_message(self, client, userdata, msg: mqtt.MQTTMessage) -> None:
        self.hass.loop.call_soon_threadsafe(self._handle_message, msg.payload)

    # --- Lo mismo, ya dentro del bucle de HA --------------------------------

    @callback
    def _handle_connected(self) -> None:
        _LOGGER.debug("Conectado al broker de SenseFlow")
        self.connected = True
        self._request_all()
        self._notify()

    @callback
    def _handle_disconnected(self) -> None:
        self.connected = False
        self._notify()

    @callback
    def _handle_message(self, payload: bytes) -> None:
        try:
            mensaje = json.loads(payload)
        except ValueError:
            _LOGGER.debug("Mensaje de SenseFlow que no es JSON: %r", payload)
            return
        sn = mensaje.get("sn")
        result = mensaje.get("result")
        if sn not in self.devices or not isinstance(result, dict):
            return

        self._last_seen[sn] = time.monotonic()
        cmd = mensaje.get("cmd")
        if cmd in (CMD_GET_STATE, CMD_STATE_CHANGED):
            # cmd 3 trae el estado entero y cmd 4 solo lo que cambia: en los
            # dos casos basta con mezclarlo con lo que ya teníamos.
            self.states[sn].update(result)
        elif cmd == CMD_GET_INFO:
            self.info[sn].update(result)
        self._notify()

    @callback
    def _resync(self, now: datetime | None = None) -> None:
        """Se ejecuta cada RESYNC_INTERVAL."""
        # Avisamos a las entidades aunque no haya datos nuevos, para que se
        # marquen como no disponibles si el difusor lleva tiempo sin contestar.
        self._notify()
        if self.connected:
            self._request_all()

    # --- Renovar credenciales MQTT si el broker las rechaza ----------------

    @callback
    def _schedule_credentials_refresh(self) -> None:
        if (
            time.monotonic() - self._last_credentials_refresh
            < CREDENTIALS_REFRESH_COOLDOWN.total_seconds()
        ):
            return
        self._last_credentials_refresh = time.monotonic()
        self._entry.async_create_background_task(
            self.hass,
            self._async_refresh_credentials(),
            "senseflow_refresh_mqtt_credentials",
        )

    async def _async_refresh_credentials(self) -> None:
        try:
            await self._api.login()
            credentials = await self._api.get_mqtt_credentials()
        except SenseFlowAuthError:
            # La contraseña de la cuenta ya no vale: HA se la pedirá al usuario
            self._entry.async_start_reauth(self.hass)
            return
        except SenseFlowError as err:
            _LOGGER.warning("No se han podido renovar las credenciales MQTT: %s", err)
            return
        if self._client:
            # paho las usará en su siguiente intento de reconexión
            self._client.username_pw_set(credentials.username, credentials.password)

    # --- Lo que usan las entidades ------------------------------------------

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Registra una función a la que llamar cuando cambie algo.

        Devuelve otra función que, al llamarla, deshace el registro.
        """
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    def is_available(self, sn: str) -> bool:
        last_seen = self._last_seen.get(sn)
        return (
            self.connected
            and last_seen is not None
            and time.monotonic() - last_seen < DEVICE_TIMEOUT.total_seconds()
        )

    @callback
    def async_set_state(self, sn: str, **state: Any) -> None:
        """Cambia algo del difusor, p. ej. async_set_state(sn, poweron=True).

        No tocamos self.states aquí: el difusor confirmará el cambio con un
        cmd 4 en menos de un segundo, y entonces se actualizan las entidades.
        """
        if not self.connected:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="not_connected",
            )
        self._publish(self.devices[sn], CMD_SET_STATE, {"state": state})

    # --- Utilidades ---------------------------------------------------------

    @staticmethod
    def _topic(device: SenseFlowDevice, sufijo: str) -> str:
        return f"dev/{device.vendor}/{device.sn}/command/{sufijo}"

    def _publish(
        self, device: SenseFlowDevice, cmd: int, data: dict[str, Any] | None = None
    ) -> None:
        mensaje: dict[str, Any] = {"cmd": cmd, "user": f"app_{self._api.user_id}"}
        if data is not None:
            mensaje["data"] = data
        assert self._client is not None
        self._client.publish(self._topic(device, "request"), json.dumps(mensaje))

    def _request_all(self) -> None:
        for device in self.devices.values():
            self._publish(device, CMD_GET_INFO)
            self._publish(device, CMD_GET_STATE)

    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()
