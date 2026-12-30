"""Sensores: pausa entre pulverizaciones, contador de uso y señal wifi."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType

from . import SenseFlowConfigEntry
from .entity import SenseFlowEntity
from .hub import SenseFlowHub


@dataclass(frozen=True, kw_only=True)
class SenseFlowSensorDescription(SensorEntityDescription):
    """Descripción de un sensor + función que calcula su valor.

    value_fn recibe (estado, info) del difusor y devuelve el valor del sensor.
    """

    value_fn: Callable[[dict[str, Any], dict[str, Any]], StateType]


def _pausa(estado: dict[str, Any], info: dict[str, Any]) -> StateType:
    # Solo tiene sentido con el difusor encendido (apagado siempre marca 90 s)
    if not estado.get("poweron") or estado.get("A_left_runtime") is None:
        return None
    return estado["A_left_runtime"] / 1000  # viene en milisegundos


SENSORES: tuple[SenseFlowSensorDescription, ...] = (
    SenseFlowSensorDescription(
        key="pause",
        translation_key="pause",
        icon="mdi:timer-sand",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=_pausa,
    ),
    SenseFlowSensorDescription(
        key="runtime",
        translation_key="runtime",
        icon="mdi:counter",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda estado, info: estado.get("A_runtime"),
    ),
    SenseFlowSensorDescription(
        key="signal",
        translation_key="signal",
        icon="mdi:wifi",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda estado, info: info.get("rssi"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SenseFlowConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    hub = entry.runtime_data
    async_add_entities(
        SenseFlowSensor(hub, sn, descripcion)
        for sn in hub.devices
        for descripcion in SENSORES
    )


class SenseFlowSensor(SenseFlowEntity, SensorEntity):
    entity_description: SenseFlowSensorDescription

    def __init__(
        self, hub: SenseFlowHub, sn: str, descripcion: SenseFlowSensorDescription
    ) -> None:
        super().__init__(hub, sn, descripcion.key)
        self.entity_description = descripcion

    @property
    def native_value(self) -> StateType:
        return self.entity_description.value_fn(self._state, self._hub.info[self._sn])
