"""Numbers: rotation interval and transition speed."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .entity import VestaboardEntity

NUMBERS = [
    # key, name, icon, min, max, step, unit, config category?
    ("interval_minutes", "Minutes between messages", "mdi:timer-outline", 5, 180, 5, UnitOfTime.MINUTES, False),
    ("message_minutes", "Message display time", "mdi:message-badge", 0, 1440, 5, UnitOfTime.MINUTES, False),
    ("step_interval_ms", "Transition step delay", "mdi:timer-sand", 0, 1000, 50, UnitOfTime.MILLISECONDS, True),
    ("step_size", "Transition columns per step", "mdi:view-column", 1, 6, 1, None, True),
]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([SettingNumber(entry.runtime_data, *n) for n in NUMBERS])


class SettingNumber(VestaboardEntity, NumberEntity, RestoreEntity):
    _attr_mode = NumberMode.SLIDER

    def __init__(self, board, key, name, icon, vmin, vmax, step, unit, config) -> None:
        super().__init__(board, key, name, icon)
        self._key = key
        self._attr_native_min_value = vmin
        self._attr_native_max_value = vmax
        self._attr_native_step = step
        self._attr_native_unit_of_measurement = unit
        if config:
            self._attr_entity_category = EntityCategory.CONFIG

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        try:
            if last:
                self.board.settings[self._key] = int(float(last.state))
        except (TypeError, ValueError):
            pass

    @property
    def native_value(self) -> float:
        return self.board.settings[self._key]

    async def async_set_native_value(self, value: float) -> None:
        self.board.set_setting(self._key, int(value))
