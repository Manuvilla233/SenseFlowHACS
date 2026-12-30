"""Cliente de la API REST de SenseFlow.

Todas las peticiones son POST con cuerpo JSON y devuelven
{"code": 0, "msg": "ok", "data": ...}. Un "code" distinto de 0 es un error.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import aiohttp

from .const import API_BASE, API_CODE_BAD_CREDENTIALS, API_CODE_OK


class SenseFlowError(Exception):
    """Error de conexión o respuesta inesperada del servidor."""


class SenseFlowAuthError(SenseFlowError):
    """Email o contraseña incorrectos."""


@dataclass
class SenseFlowDevice:
    """Un difusor, tal y como lo describe /device/list."""

    sn: str  # número de serie: identifica al difusor en los topics MQTT
    vendor: str
    model: str
    name: str
    firmware: str
    mac: str
    room: str | None


@dataclass
class MqttCredentials:
    """Usuario y contraseña para el broker MQTT (no son los de la cuenta)."""

    username: str
    password: str


class SenseFlowApi:
    """Login y consultas a la API REST."""

    def __init__(self, session: aiohttp.ClientSession, email: str, password: str) -> None:
        self._session = session
        self._email = email
        self._password = password
        self._token: str | None = None
        self.user_id: int | None = None

    async def _post(self, path: str, body: dict[str, Any] | None = None) -> Any:
        """Hace un POST y devuelve el campo "data" de la respuesta."""
        headers = {}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        try:
            async with self._session.post(
                API_BASE + path,
                json=body or {},
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                resp.raise_for_status()
                respuesta = await resp.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise SenseFlowError(f"Error al llamar a {path}: {err}") from err

        code = respuesta.get("code")
        if code == API_CODE_BAD_CREDENTIALS:
            raise SenseFlowAuthError(respuesta.get("msg"))
        if code != API_CODE_OK:
            raise SenseFlowError(f"{path} devolvió code={code}: {respuesta.get('msg')}")
        return respuesta.get("data")

    async def login(self) -> None:
        """Inicia sesión y guarda el token para las siguientes peticiones."""
        self._token = None
        data = await self._post(
            "/user/login", {"email": self._email, "password": self._password}
        )
        self._token = data["access_token"]
        self.user_id = data["user_id"]

    async def get_mqtt_credentials(self) -> MqttCredentials:
        data = await self._post("/mqtt/userinfo")
        return MqttCredentials(username=data["username"], password=data["password"])

    async def get_devices(self) -> list[SenseFlowDevice]:
        """Lista de difusores. El servidor los agrupa por habitación."""
        data = await self._post("/device/list")
        return [
            SenseFlowDevice(
                sn=dev["sn"],
                vendor=dev["vendor"],
                model=dev.get("model") or "",
                name=dev.get("name") or dev["sn"],
                firmware=dev.get("version") or "",
                mac=dev.get("mac") or "",
                room=dev.get("room") or habitacion.get("room"),
            )
            for habitacion in data or []
            for dev in habitacion.get("devices") or []
        ]
