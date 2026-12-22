"""0.3.1: hidden category switch = off, built-in library option, Add a quote box."""
import json
import os

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from custom_components.vestaboard_local.const import DOMAIN

from .test_integration import setup_board


async def test_disabled_category_switch_means_off(hass: HomeAssistant, aioclient_mock):
    entry, board = await setup_board(hass, aioclient_mock)
    reg = er.async_get(hass)
    reg.async_update_entity("switch.vestaboard_category_star_wars",
                            disabled_by=er.RegistryEntryDisabler.USER)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    board = hass.data[DOMAIN]
    assert "star_wars" not in board.enabled_categories()
    assert "leadership" in board.enabled_categories()


async def test_builtin_library_off(hass: HomeAssistant, aioclient_mock):
    entry, board = await setup_board(hass, aioclient_mock)
    hass.config_entries.async_update_entry(entry, options={**entry.options, "use_builtin_library": False})
    await hass.async_block_till_done()
    board = hass.data[DOMAIN]
    assert list(board.library.items) == ["test_quotes"]
    assert hass.states.get("switch.vestaboard_category_test_quotes") is not None


async def test_add_a_quote(hass: HomeAssistant, aioclient_mock):
    entry, board = await setup_board(hass, aioclient_mock)
    await hass.services.async_call("select", "select_option",
                                   {"entity_id": "select.vestaboard_quote_category", "option": "Star Wars"},
                                   blocking=True)
    await hass.services.async_call("text", "set_value",
                                   {"entity_id": "text.vestaboard_add_a_quote",
                                    "value": "Never underestimate a droid. | General Grievous"}, blocking=True)
    assert hass.states.get("text.vestaboard_add_a_quote").state == "Never underestimate a droid."
    path = hass.config.path("vestaboard", "library", "generated_star_wars.json")
    item = json.load(open(path))["items"][-1]
    assert item["by"] == "General Grievous" and item["source"] == "added"
    with pytest.raises(HomeAssistantError, match="duplicate"):
        await hass.services.async_call("text", "set_value",
                                       {"entity_id": "text.vestaboard_add_a_quote",
                                        "value": "Never underestimate a droid."}, blocking=True)
