"""Sensor: what's on the board right now."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import VestaboardEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([CurrentMessageSensor(entry.runtime_data)])


class CurrentMessageSensor(VestaboardEntity, SensorEntity):
    def __init__(self, board) -> None:
        super().__init__(board, "current_message", "Current message", "mdi:view-grid")

    @property
    def native_value(self) -> str | None:
        cur = self.board.current
        if not cur:
            return None
        label = cur.get("text") or cur.get("pattern") or cur.get("category") or ""
        return (str(label).replace("\n", " ")[:250]) or "(blank)"

    @property
    def extra_state_attributes(self) -> dict:
        return {
            **{k: v for k, v in self.board.current.items() if v is not None},
            "last_error": self.board.last_error,
            "library": self.board.library.counts(),
        }
