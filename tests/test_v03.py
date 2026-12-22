"""0.3: message box, board picture, Claude messages, new blueprints."""
import os
import shutil

from homeassistant.core import HomeAssistant, SupportsResponse
from homeassistant.setup import async_setup_component

from custom_components.vestaboard_local.const import DOMAIN
from custom_components.vestaboard_local.layout import render_text
from custom_components.vestaboard_local.render import render_svg

from .test_integration import BASE, setup_board

REPO = os.path.dirname(os.path.dirname(__file__))


def test_render_svg():
    svg = render_svg(render_text("Hi & {red} <you>", None)).decode()
    assert svg.startswith("<svg") and "&amp;" in svg and "#d6382f" in svg
    assert ">H<" in svg and "<you>" not in svg


async def test_message_box_and_image(hass: HomeAssistant, aioclient_mock, hass_client):
    aioclient_mock.get(f"{BASE}/local-api/message", json={"message": [[1] + [0] * 21] + [[0] * 22] * 5})
    entry, board = await setup_board(hass, aioclient_mock)
    assert any(c[0] == "GET" for c in aioclient_mock.mock_calls)  # read the board at startup

    await hass.services.async_call("number", "set_value",
                                   {"entity_id": "number.vestaboard_message_display_time", "value": 15},
                                   blocking=True)
    await hass.services.async_call("text", "set_value",
                                   {"entity_id": "text.vestaboard_message", "value": "Dinner at 7!"},
                                   blocking=True)
    assert hass.states.get("text.vestaboard_message").state == "Dinner at 7!"
    cur = hass.states.get("sensor.vestaboard_current_message")
    assert cur.state == "Dinner at 7!" and cur.attributes["duration"] == 900

    await hass.services.async_call(DOMAIN, "post_message", {"message": "Hello", "minutes": 0}, blocking=True)
    assert board.temporary_active is False

    client = await hass_client()
    st = hass.states.get("image.vestaboard_board")
    resp = await client.get(st.attributes["entity_picture"])
    assert resp.status == 200 and resp.content_type == "image/svg+xml"
    body = await resp.text()
    assert ">H<" in body and ">E<" in body


async def test_ai_message_retries_when_too_long(hass: HomeAssistant, aioclient_mock):
    entry, board = await setup_board(hass, aioclient_mock)
    answers = ["word " * 60, "Snow day!\nCocoa time."]
    calls = []

    async def fake(call):
        calls.append(call.data["instructions"])
        return {"data": answers[len(calls) - 1]}

    hass.services.async_register("ai_task", "generate_data", fake, supports_response=SupportsResponse.ONLY)
    r = await hass.services.async_call(DOMAIN, "ai_message", {"prompt": "Say hi", "duration": 60},
                                       blocking=True, return_response=True)
    assert r["text"].startswith("Snow day") and len(calls) == 2 and "too long" in calls[1]
    assert hass.states.get("sensor.vestaboard_current_message").attributes["temporary"]
    # busy: a second note doesn't interrupt the first
    r = await hass.services.async_call(DOMAIN, "ai_message", {"prompt": "x", "skip_if_busy": True},
                                       blocking=True, return_response=True)
    assert "skipped" in r and len(calls) == 2


async def test_new_blueprints(hass: HomeAssistant, aioclient_mock, freezer):
    freezer.move_to("2026-12-22 07:29:00-08:00")
    for kind in ("automation", "script"):
        dst = hass.config.path("blueprints", kind, "vestaboard_local")
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(os.path.join(REPO, "blueprints", kind, "vestaboard_local"), dst)
    entry, board = await setup_board(hass, aioclient_mock)
    board._unsubs.pop(0)()
    prompts = []

    async def fake_ai(call):
        prompts.append(call.data["instructions"])
        return {"data": "Morning!\nStandup at 8:30."}

    async def fake_events(call):
        return {"calendar.family": {"events": [
            {"start": "2026-12-22T08:30:00-08:00", "end": "2026-12-22T09:00:00-08:00", "summary": "Standup"},
            {"start": "2026-12-22", "end": "2026-12-23", "summary": "Mom's birthday"}]}}

    async def fake_fc(call):
        return {"weather.home": {"forecast": [{"temperature": 38, "templow": 22, "condition": "snowy"}]}}

    hass.services.async_register("ai_task", "generate_data", fake_ai, supports_response=SupportsResponse.ONLY)
    hass.services.async_register("calendar", "get_events", fake_events, supports_response=SupportsResponse.ONLY)
    hass.services.async_register("weather", "get_forecasts", fake_fc, supports_response=SupportsResponse.ONLY)
    hass.states.async_set("weather.home", "snowy", {"temperature": 31})
    hass.states.async_set("calendar.family", "off")
    hass.states.async_set("sensor.commute", "23", {"friendly_name": "Commute to office", "unit_of_measurement": "min"})

    assert await async_setup_component(hass, "automation", {"automation": [
        {"alias": "gm", "use_blueprint": {"path": "vestaboard_local/good_morning.yaml", "input": {
            "at": "07:30:00", "weather": "weather.home", "use_claude": True,
            "calendars": ["calendar.family"], "travel_times": ["sensor.commute"]}}},
        {"alias": "note", "use_blueprint": {"path": "vestaboard_local/claude_note.yaml", "input": {
            "chance": 100, "weather": ["weather.home"], "things": ["sensor.commute"]}}},
    ]})
    assert await async_setup_component(hass, "script", {"script": {
        "post": {"use_blueprint": {"path": "vestaboard_local/post_message.yaml", "input": {}}}}})
    await hass.async_block_till_done()
    assert all(s.state == "on" for s in hass.states.async_all("automation"))

    await hass.services.async_call("automation", "trigger",
                                   {"entity_id": "automation.gm", "skip_condition": True},
                                   blocking=True)
    await hass.async_block_till_done()
    p = prompts[-1]
    assert "8:30 AM Standup" in p and "all day Mom's birthday" in p and "Commute to office 23 min" in p, p
    assert hass.states.get("sensor.vestaboard_current_message").attributes["temporary"]

    await board.restore()
    await hass.services.async_call("automation", "trigger",
                                   {"entity_id": "automation.note"}, blocking=True)
    await hass.async_block_till_done()
    assert "Commute to office: 23" in prompts[-1]

    await hass.services.async_call("script", "post", {"message": "Hi from Claude", "minutes": 5}, blocking=True)
    assert hass.states.get("sensor.vestaboard_current_message").state == "Hi from Claude"
