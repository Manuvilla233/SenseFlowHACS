"""Intensidad del difusor (1 a 9)."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import SenseFlowConfigEntry
from .const import LEVEL_MAX, LEVEL_MIN
from .entity import SenseFlowEntity
from .hub import SenseFlowHub


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SenseFlowConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    hub = entry.runtime_data
    async_add_entities(SenseFlowIntensity(hub, sn) for sn in hub.devices)


class SenseFlowIntensity(SenseFlowEntity, NumberEntity):
    _attr_translation_key = "intensity"
    _attr_icon = "mdi:spray"
    _attr_native_min_value = LEVEL_MIN
    _attr_native_max_value = LEVEL_MAX
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER

    def __init__(self, hub: SenseFlowHub, sn: str) -> None:
        super().__init__(hub, sn, "intensity")

    @property
    def native_value(self) -> float | None:
        return self._state.get("level")

    async def async_set_native_value(self, value: float) -> None:
        self._hub.async_set_state(self._sn, level=int(value))
