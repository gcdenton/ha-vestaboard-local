"""Image: a picture of what the board shows right now (for dashboards)."""
from __future__ import annotations

from homeassistant.components.image import ImageEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
import homeassistant.util.dt as dt_util

from .entity import VestaboardEntity
from .render import render_svg


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([BoardImage(entry.runtime_data)])


class BoardImage(VestaboardEntity, ImageEntity):
    _attr_content_type = "image/svg+xml"

    def __init__(self, board) -> None:
        ImageEntity.__init__(self, board.hass)
        VestaboardEntity.__init__(self, board, "board", "Board", "mdi:view-grid-outline")
        self._grid_ref = None
        self._attr_image_last_updated = dt_util.utcnow()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.board.add_listener(self._grid_changed))

    @callback
    def _grid_changed(self) -> None:
        if self.board.current_grid is not self._grid_ref:
            self._grid_ref = self.board.current_grid
            self._attr_image_last_updated = dt_util.utcnow()
            self.async_write_ha_state()

    async def async_image(self) -> bytes | None:
        grid = self.board.current_grid or [[0] * self.board.cols for _ in range(self.board.rows)]
        return render_svg(grid)
