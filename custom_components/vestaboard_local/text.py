"""Text: the message box. Type something and it goes to the board."""
from __future__ import annotations

from homeassistant.components.text import TextEntity, TextMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import VestaboardEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([MessageText(entry.runtime_data), QuoteText(entry.runtime_data)])


class MessageText(VestaboardEntity, TextEntity):
    _attr_mode = TextMode.TEXT
    _attr_native_max = 255

    def __init__(self, board) -> None:
        super().__init__(board, "message", "Message", "mdi:message-text")

    @property
    def native_value(self) -> str:
        return self.board.last_message

    async def async_set_value(self, value: str) -> None:
        await self.board.post_message(value)


class QuoteText(VestaboardEntity, TextEntity):
    """Type 'quote | author' to save it to your own library, in the Quote category chosen."""

    _attr_mode = TextMode.TEXT
    _attr_native_max = 255

    def __init__(self, board) -> None:
        super().__init__(board, "add_quote", "Add a quote", "mdi:format-quote-open")

    @property
    def native_value(self) -> str:
        return self.board.last_quote

    async def async_set_value(self, value: str) -> None:
        await self.board.add_quote(value)
