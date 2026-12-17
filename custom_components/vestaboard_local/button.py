"""Buttons: next message, clear, ask Claude."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import VestaboardEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    board = entry.runtime_data
    async_add_entities([
        BoardButton(board, "next", "Next message", "mdi:skip-next",
                    lambda: board.show_next(force=True)),
        BoardButton(board, "clear", "Clear", "mdi:eraser", board.clear),
        BoardButton(board, "ask_claude", "Ask Claude for new content", "mdi:creation",
                    board.async_generate_content),
    ])


class BoardButton(VestaboardEntity, ButtonEntity):
    def __init__(self, board, key, name, icon, action) -> None:
        super().__init__(board, key, name, icon)
        self._action = action

    async def async_press(self) -> None:
        await self._action()
