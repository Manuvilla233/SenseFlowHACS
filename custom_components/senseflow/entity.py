"""Clase base con lo común a todas las entidades SenseFlow."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .hub import SenseFlowHub


class SenseFlowEntity(Entity):
    # El nombre de la entidad se añade al del difusor ("Difusor salón Luz")
    _attr_has_entity_name = True
    # El estado llega solo por MQTT: HA no tiene que preguntar cada X segundos
    _attr_should_poll = False

    def __init__(self, hub: SenseFlowHub, sn: str, clave: str) -> None:
        self._hub = hub
        self._sn = sn
        device = hub.devices[sn]
        self._attr_unique_id = f"{sn}_{clave}"
        # Todas las entidades del mismo sn se agrupan en un único dispositivo en HA
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, sn)},
            connections={(CONNECTION_NETWORK_MAC, device.mac)} if device.mac else set(),
            name=device.name,
            manufacturer="SenseFlow",
            model=device.model,
            sw_version=device.firmware,
            serial_number=sn,
            suggested_area=device.room,
        )

    @property
    def _state(self) -> dict[str, Any]:
        """Último estado del difusor (los campos de cmd 3 / cmd 4)."""
        return self._hub.states[self._sn]

    @property
    def available(self) -> bool:
        return self._hub.is_available(self._sn)

    async def async_added_to_hass(self) -> None:
        # Cada vez que el hub reciba algo, la entidad vuelve a publicar su estado.
        # async_on_remove se encarga de darse de baja al quitar la entidad.
        self.async_on_remove(self._hub.async_add_listener(self.async_write_ha_state))
