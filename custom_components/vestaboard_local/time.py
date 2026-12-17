"""Time entities: quiet hours."""
from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .board import _parse_time
from .entity import VestaboardEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    board = entry.runtime_data
    async_add_entities([
        QuietTime(board, "quiet_start", "Quiet hours start", "mdi:weather-night"),
        QuietTime(board, "quiet_end", "Quiet hours end", "mdi:weather-sunset-up"),
    ])


class QuietTime(VestaboardEntity, TimeEntity, RestoreEntity):
    def __init__(self, board, key, name, icon) -> None:
        super().__init__(board, key, name, icon)
        self._key = key

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        try:
            if last and last.state not in ("unknown", "unavailable"):
                self.board.settings[self._key] = _parse_time(last.state).isoformat()
        except (TypeError, ValueError):
            pass

    @property
    def native_value(self) -> time:
        return _parse_time(self.board.settings[self._key])

    async def async_set_value(self, value: time) -> None:
        self.board.set_setting(self._key, value.isoformat())
