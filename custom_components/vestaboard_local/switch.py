"""Switches: rotation, away mode, good night, Claude refill, and one per content category."""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_OFF, STATE_ON, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN
from .entity import VestaboardEntity

SETTING_SWITCHES = [
    # key, name, icon, config category?
    ("rotation", "Rotation", "mdi:rotate-right", False),
    ("pause_when_away", "Pause when nobody's home", "mdi:home-export-outline", True),
    ("blank_when_away", "Blank when nobody's home", "mdi:television-off", True),
    ("good_night", "Good night message", "mdi:weather-night", True),
    ("claude_refill", "Weekly Claude refill", "mdi:robot-happy", True),
]
CATEGORY_ICONS = {
    "motivational": "mdi:arm-flex", "leadership": "mdi:account-tie",
    "shower_thoughts": "mdi:shower-head", "star_wars": "mdi:star-four-points",
    "calvin_and_hobbes": "mdi:sled", "design": "mdi:floor-plan", "patterns": "mdi:palette",
}


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    board = entry.runtime_data
    entities: list[SwitchEntity] = [SettingSwitch(board, *s) for s in SETTING_SWITCHES]
    registry = er.async_get(hass)
    for cat, name in board.category_names().items():
        sw = CategorySwitch(board, cat, name)
        entity_id = registry.async_get_entity_id("switch", DOMAIN, sw.unique_id)
        entry_ = registry.async_get(entity_id) if entity_id else None
        if entry_ and entry_.disabled:
            board.categories[cat] = False  # a hidden/disabled category switch means "off"
        entities.append(sw)
    async_add_entities(entities)


class SettingSwitch(VestaboardEntity, SwitchEntity, RestoreEntity):
    def __init__(self, board, key, name, icon, config) -> None:
        super().__init__(board, key, name, icon)
        self._key = key
        if config:
            self._attr_entity_category = EntityCategory.CONFIG

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last and last.state in (STATE_ON, STATE_OFF):
            self.board.settings[self._key] = last.state == STATE_ON

    @property
    def is_on(self) -> bool:
        return bool(self.board.settings[self._key])

    async def async_turn_on(self, **kwargs) -> None:
        self.board.set_setting(self._key, True)
        if self._key == "rotation" and self.board.should_be_active():
            await self.board._safe(self.board.show_next(force=True))

    async def async_turn_off(self, **kwargs) -> None:
        self.board.set_setting(self._key, False)


class CategorySwitch(VestaboardEntity, SwitchEntity, RestoreEntity):
    def __init__(self, board, category: str, name: str) -> None:
        super().__init__(board, f"category_{category}", f"Category: {name}",
                         CATEGORY_ICONS.get(category, "mdi:format-quote-close"))
        self._cat = category

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        self.board.categories[self._cat] = not (last and last.state == STATE_OFF)

    @property
    def is_on(self) -> bool:
        return self.board.categories.get(self._cat, True)

    @property
    def extra_state_attributes(self) -> dict:
        return {"items": len(self.board.library.items.get(self._cat, []))}

    async def async_turn_on(self, **kwargs) -> None:
        self.board.set_category(self._cat, True)

    async def async_turn_off(self, **kwargs) -> None:
        self.board.set_category(self._cat, False)
