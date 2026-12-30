"""Luz del difusor, con brillo."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import ATTR_BRIGHTNESS, ColorMode, LightEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util.color import brightness_to_value, value_to_brightness

from . import SenseFlowConfigEntry
from .const import BRIGHTNESS_RANGE
from .entity import SenseFlowEntity
from .hub import SenseFlowHub


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SenseFlowConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    hub = entry.runtime_data
    async_add_entities(SenseFlowLight(hub, sn) for sn in hub.devices)


class SenseFlowLight(SenseFlowEntity, LightEntity):
    _attr_translation_key = "light"
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    def __init__(self, hub: SenseFlowHub, sn: str) -> None:
        super().__init__(hub, sn, "light")

    @property
    def is_on(self) -> bool | None:
        return self._state.get("lighton")

    @property
    def brightness(self) -> int | None:
        # HA usa brillo de 0 a 255 y el difusor de 1 a 100: hay que convertir
        valor = self._state.get("brightness")
        if valor is None:
            return None
        return value_to_brightness(BRIGHTNESS_RANGE, valor)

    async def async_turn_on(self, **kwargs: Any) -> None:
        cambios: dict[str, Any] = {"lighton": True}
        if ATTR_BRIGHTNESS in kwargs:
            # Probado: el difusor acepta varios campos en la misma orden
            cambios["brightness"] = max(
                1, round(brightness_to_value(BRIGHTNESS_RANGE, kwargs[ATTR_BRIGHTNESS]))
            )
        self._hub.async_set_state(self._sn, **cambios)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._hub.async_set_state(self._sn, lighton=False)
