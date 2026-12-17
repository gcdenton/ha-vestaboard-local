"""End-to-end tests against a real Home Assistant core (no real board: HTTP is mocked)."""
import json
import os

from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_API_KEY, CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component
import homeassistant.util.dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.vestaboard_local.const import DOMAIN

HOST = "192.168.1.110"
BASE = f"http://{HOST}:7000"


def write_library(hass, items=None):
    import shutil
    d = hass.config.path("vestaboard", "library")
    shutil.rmtree(hass.config.path("vestaboard"), ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "test.json"), "w") as f:
        json.dump({"category": "test_quotes", "name": "Test quotes",
                   "items": items or [{"text": "Test quote that ships nowhere else.", "by": "Tester"}]}, f)


async def setup_board(hass, aioclient_mock, **settings):
    write_library(hass)
    aioclient_mock.post(f"{BASE}/local-api/message", json={"ok": True})
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_HOST: HOST, CONF_API_KEY: "KEY", "model": "flagship"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    board = hass.data[DOMAIN]
    board.min_interval = 0
    board.settings.update(settings)
    return entry, board


async def test_flow_exchanges_enablement_token(hass: HomeAssistant, aioclient_mock):
    aioclient_mock.post(f"{BASE}/local-api/message", json={})
    aioclient_mock.post(f"{BASE}/local-api/enablement", json={"message": "Local API enabled", "apiKey": "NEWKEY"})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: HOST, "enablement_token": "TOKEN", "model": "flagship"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_API_KEY] == "NEWKEY"
    assert aioclient_mock.mock_calls[0][3]["X-Vestaboard-Local-Api-Enablement-Token"] == "TOKEN"


async def test_flow_bad_key_and_missing_creds(hass: HomeAssistant, aioclient_mock):
    aioclient_mock.get(f"{BASE}/local-api/message", status=401)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    r = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST, "model": "flagship"})
    assert r["errors"] == {"base": "need_credentials"}
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {CONF_HOST: HOST, CONF_API_KEY: "bad", "model": "flagship"})
    assert r["errors"] == {"base": "invalid_auth"}


async def test_yaml_import(hass: HomeAssistant, aioclient_mock):
    write_library(hass)
    aioclient_mock.post(f"{BASE}/local-api/message", json={})
    assert await async_setup_component(hass, DOMAIN, {DOMAIN: {CONF_HOST: HOST, CONF_API_KEY: "K", "model": "flagship",
                                                               "transition": "mix"}})
    await hass.async_block_till_done()
    entries = hass.config_entries.async_entries(DOMAIN)
    assert len(entries) == 1 and entries[0].data[CONF_API_KEY] == "K"


async def test_entities_and_actions(hass: HomeAssistant, aioclient_mock):
    entry, board = await setup_board(hass, aioclient_mock)
    for eid in ["switch.vestaboard_rotation", "switch.vestaboard_category_test_quotes",
                "switch.vestaboard_category_abstract_patterns", "number.vestaboard_minutes_between_messages",
                "select.vestaboard_transition", "time.vestaboard_quiet_hours_start",
                "sensor.vestaboard_current_message", "button.vestaboard_next_message",
                "button.vestaboard_ask_claude_for_new_content", "switch.vestaboard_blank_when_nobody_s_home"]:
        assert hass.states.get(eid) is not None, eid

    aioclient_mock.mock_calls.clear()
    await hass.services.async_call(DOMAIN, "send_text", {"text": "Hi", "transition": "edges-to-center"}, blocking=True)
    body = aioclient_mock.mock_calls[-1][2]
    assert body["strategy"] == "edges-to-center" and body["characters"][2][10] == 8  # H
    st = hass.states.get("sensor.vestaboard_current_message")
    assert st.state == "Hi"

    # select drives the default transition
    await hass.services.async_call("select", "select_option",
                                   {"entity_id": "select.vestaboard_transition", "option": "Wave"}, blocking=True)
    await hass.services.async_call(DOMAIN, "send_text", {"text": "Yo"}, blocking=True)
    assert aioclient_mock.mock_calls[-1][2]["strategy"] == "column"

    # temporary message + end_temporary(match)
    await hass.services.async_call(DOMAIN, "send_text", {"text": "NOW PLAYING x", "duration": 300}, blocking=True)
    assert hass.states.get("sensor.vestaboard_current_message").attributes["temporary"] is True
    r = await hass.services.async_call(DOMAIN, "end_temporary", {"match": "now playing"}, blocking=True, return_response=True)
    assert r == {"restored": True}
    assert hass.states.get("sensor.vestaboard_current_message").state == "Yo"

    # show_next with only patterns off -> quote
    await hass.services.async_call("switch", "turn_off",
                                   {"entity_id": "switch.vestaboard_category_abstract_patterns"}, blocking=True)
    r = await hass.services.async_call(DOMAIN, "show_next", {"force": True, "categories": ["test_quotes"]}, blocking=True, return_response=True)
    assert r["category"] == "test_quotes"

    # add_to_library dedupes and writes to the user folder
    r = await hass.services.async_call(DOMAIN, "add_to_library",
                                       {"category": "test_quotes", "items": "New line here | Me\nTest quote that ships nowhere else."},
                                       blocking=True, return_response=True)
    assert r["added"] == 1 and r["rejected"][0]["reason"] == "duplicate"
    assert os.path.exists(hass.config.path("vestaboard", "library", "generated_test_quotes.json"))

    # only_when_active during quiet hours
    board.settings.update(quiet_start="00:00:00", quiet_end="23:59:59")
    r = await hass.services.async_call(DOMAIN, "send_text", {"text": "skip me", "only_when_active": True},
                                       blocking=True, return_response=True)
    assert "skipped" in r


async def test_rotation_tick_quiet_and_away(hass: HomeAssistant, aioclient_mock, freezer):
    freezer.move_to("2026-12-16 12:00:00-08:00")
    entry, board = await setup_board(hass, aioclient_mock, quiet_start="22:00:00", quiet_end="06:00:00",
                                     interval_minutes=10)
    board._unsubs.pop(0)()  # drive the scheduler by hand in this test
    hass.states.async_set("zone.home", "1")
    await hass.async_block_till_done()          # startup tick shows the first message
    n = len(aioclient_mock.mock_calls)
    assert n == 1
    await board._async_tick()
    assert len(aioclient_mock.mock_calls) == n  # not due yet

    freezer.tick(11 * 60)
    await board._async_tick()
    assert len(aioclient_mock.mock_calls) == n + 1

    # nobody home -> paused
    hass.states.async_set("zone.home", "0")
    await hass.async_block_till_done()
    freezer.tick(11 * 60)
    await board._async_tick()
    assert len(aioclient_mock.mock_calls) == n + 1
    # back home -> immediate message
    hass.states.async_set("zone.home", "2")
    await hass.async_block_till_done()
    assert len(aioclient_mock.mock_calls) == n + 2

    # entering quiet hours -> Good night
    freezer.move_to("2026-12-16 22:00:30-08:00")
    await board._async_tick()
    assert hass.states.get("sensor.vestaboard_current_message").state.upper() == "GOOD NIGHT"


async def test_claude_refill(hass: HomeAssistant, aioclient_mock):
    from homeassistant.core import SupportsResponse
    entry, board = await setup_board(hass, aioclient_mock)
    before = len(board.library.items["shower_thoughts"])
    seen = {}

    async def fake_generate(call):
        seen.setdefault("calls", []).append(call.data)
        return {"data": "1. A brand new shower thought\n2. Another fresh one"}

    hass.services.async_register("ai_task", "generate_data", fake_generate,
                                 supports_response=SupportsResponse.ONLY)
    await hass.services.async_call("button", "press",
                                   {"entity_id": "button.vestaboard_ask_claude_for_new_content"}, blocking=True)
    assert len(seen["calls"]) == 3
    assert len(board.library.items["shower_thoughts"]) == before + 2
    assert "22 characters wide" in seen["calls"][0]["instructions"]


async def test_options_and_reconfigure(hass: HomeAssistant, aioclient_mock):
    entry, board = await setup_board(hass, aioclient_mock)
    r = await hass.config_entries.options.async_init(entry.entry_id)
    assert r["type"] is FlowResultType.FORM
    r = await hass.config_entries.options.async_configure(
        r["flow_id"], {"library_dir": "vestaboard/library", "min_seconds_between_writes": 12})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.data[DOMAIN].min_interval == 12

    aioclient_mock.get(f"http://192.168.20.21:7000/local-api/message", json={})
    aioclient_mock.post(f"http://192.168.20.21:7000/local-api/message", json={})
    r = await entry.start_reconfigure_flow(hass)
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {CONF_HOST: "192.168.20.21", "model": "flagship"})
    assert r["type"] is FlowResultType.ABORT and r["reason"] == "reconfigure_successful"
    assert entry.data[CONF_HOST] == "192.168.20.21" and entry.data[CONF_API_KEY] == "KEY"
