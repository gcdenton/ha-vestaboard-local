"""Shared base for Vestaboard entities."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .board import Board
from .const import DOMAIN


class VestaboardEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, board: Board, key: str, name: str, icon: str | None = None) -> None:
        self.board = board
        self._attr_unique_id = f"{board.entry.entry_id}_{key}"
        self._attr_name = name
        if icon:
            self._attr_icon = icon
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, board.entry.entry_id)},
            name="Vestaboard",
            manufacturer="Vestaboard",
            model="Flagship" if board.cols == 22 else "Note",
            configuration_url=None,
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.board.add_listener(self.async_write_ha_state))
