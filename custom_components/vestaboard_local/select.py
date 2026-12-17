"""Select: flap transition."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .entity import VestaboardEntity

LABELS = {
    "none": "Instant", "mix": "Mix it up", "column": "Wave", "reverse-column": "Drift",
    "edges-to-center": "Curtain", "row": "Rows", "diagonal": "Diagonal", "random": "Random tiles",
}
BY_LABEL = {v: k for k, v in LABELS.items()}


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([TransitionSelect(entry.runtime_data)])


class TransitionSelect(VestaboardEntity, SelectEntity, RestoreEntity):
    _attr_options = list(LABELS.values())

    def __init__(self, board) -> None:
        super().__init__(board, "transition", "Transition", "mdi:animation-play")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last and last.state in BY_LABEL:
            self.board.settings["transition"] = BY_LABEL[last.state]

    @property
    def current_option(self) -> str:
        return LABELS.get(self.board.settings["transition"], "Instant")

    async def async_select_option(self, option: str) -> None:
        self.board.set_setting("transition", BY_LABEL[option])
