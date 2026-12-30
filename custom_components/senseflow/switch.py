"""Interruptor para encender y apagar el difusor."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import SenseFlowConfigEntry
from .entity import SenseFlowEntity
from .hub import SenseFlowHub


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SenseFlowConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    hub = entry.runtime_data
    async_add_entities(SenseFlowPowerSwitch(hub, sn) for sn in hub.devices)


class SenseFlowPowerSwitch(SenseFlowEntity, SwitchEntity):
    # Sin nombre propio: es la entidad principal y se llama como el difusor
    _attr_name = None
    _attr_icon = "mdi:scent"

    def __init__(self, hub: SenseFlowHub, sn: str) -> None:
        super().__init__(hub, sn, "power")

    @property
    def is_on(self) -> bool | None:
        return self._state.get("poweron")

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._hub.async_set_state(self._sn, poweron=True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._hub.async_set_state(self._sn, poweron=False)
