"""The blueprints load, validate, and the now-playing one round-trips through the board."""
import os
import shutil

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.vestaboard_local.const import DOMAIN

from .test_integration import setup_board

REPO = os.path.dirname(os.path.dirname(__file__))


async def test_blueprints(hass: HomeAssistant, aioclient_mock, freezer):
    freezer.move_to("2026-12-16 12:00:00-08:00")
    dst = hass.config.path("blueprints", "automation", "vestaboard_local")
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(os.path.join(REPO, "blueprints", "automation", "vestaboard_local"), dst)
    entry, board = await setup_board(hass, aioclient_mock)
    board._unsubs.pop(0)()
    hass.states.async_set("media_player.dining_room", "idle")
    hass.states.async_set("person.graham", "not_home", {"friendly_name": "Graham"})
    hass.states.async_set("weather.home", "sunny", {"temperature": 41})
    assert await async_setup_component(hass, "automation", {"automation": [
        {"use_blueprint": {"path": "vestaboard_local/now_playing.yaml",
                           "input": {"player": "media_player.dining_room"}}},
        {"use_blueprint": {"path": "vestaboard_local/welcome_home.yaml",
                           "input": {"people": ["person.graham"]}}},
        {"use_blueprint": {"path": "vestaboard_local/good_morning.yaml",
                           "input": {"weather": "weather.home"}}},
    ]})
    await hass.async_block_till_done()
    states = hass.states.async_all("automation")
    assert len(states) == 3 and all(s.state == "on" for s in states), states

    hass.states.async_set("media_player.dining_room", "playing",
                          {"media_title": "Here Comes the Sun - Remastered 2009",
                           "media_artist": "The Beatles", "media_duration": 185})
    await hass.async_block_till_done()
    cur = hass.states.get("sensor.vestaboard_current_message")
    assert cur.attributes["temporary"] and cur.attributes["duration"] == 190
    assert "Remastered" not in cur.attributes["text"] and "Here Comes the Sun" in cur.attributes["text"]

    hass.states.async_set("person.graham", "home", {"friendly_name": "Graham"})
    await hass.async_block_till_done()
