"""Vestaboard Local: run a Vestaboard from Home Assistant over its Local API, with a rotating
content library, abstract patterns, transitions, quiet hours, away mode and Claude-written
content."""
from __future__ import annotations

import json
import logging

import voluptuous as vol

from homeassistant.config_entries import SOURCE_IMPORT, ConfigEntry
from homeassistant.const import CONF_API_KEY, CONF_HOST, Platform
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, issue_registry as ir
from homeassistant.helpers.typing import ConfigType

from .board import Board
from .const import DOMAIN, TRANSITIONS
from .library import parse_lines
from .patterns import STYLES

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR, Platform.SWITCH, Platform.NUMBER, Platform.SELECT,
             Platform.TIME, Platform.BUTTON, Platform.TEXT, Platform.IMAGE]

# Old YAML setups (`vestaboard_local:` in configuration.yaml / packages) are imported once.
CONFIG_SCHEMA = vol.Schema(
    {vol.Optional(DOMAIN): vol.Schema(
        {vol.Required(CONF_HOST): cv.string, vol.Required(CONF_API_KEY): cv.string},
        extra=vol.ALLOW_EXTRA)},
    extra=vol.ALLOW_EXTRA,
)


def _codes(value):
    if isinstance(value, str):
        value = json.loads(value)
    if isinstance(value, dict):
        value = value.get("characters") or value.get("message")
    return [[int(c) for c in row] for row in value]


DURATION = vol.All(vol.Coerce(int), vol.Range(min=5, max=86400))
ANIM_FIELDS = {
    vol.Optional("transition"): vol.Any(None, vol.In(TRANSITIONS)),
    vol.Optional("step_interval_ms"): vol.Any(None, vol.All(vol.Coerce(int), vol.Range(min=0, max=10000))),
    vol.Optional("step_size"): vol.Any(None, vol.All(vol.Coerce(int), vol.Range(min=1, max=22))),
}
ONLY_ACTIVE = {vol.Optional("only_when_active", default=False): cv.boolean}

SCHEMAS = {
    "send_text": vol.Schema({
        vol.Required("text"): cv.string,
        vol.Optional("by"): vol.Any(None, cv.string),
        vol.Optional("align", default="center"): vol.In(["center", "left"]),
        vol.Optional("valign", default="middle"): vol.In(["middle", "top"]),
        vol.Optional("duration"): vol.Any(None, DURATION),
        **ONLY_ACTIVE, **ANIM_FIELDS,
    }),
    "send_codes": vol.Schema({
        vol.Required("codes"): _codes,
        vol.Optional("duration"): vol.Any(None, DURATION),
        **ONLY_ACTIVE, **ANIM_FIELDS,
    }),
    "show_pattern": vol.Schema({
        vol.Optional("style"): vol.Any(None, vol.In(list(STYLES))),
        vol.Optional("duration"): vol.Any(None, DURATION),
        **ONLY_ACTIVE, **ANIM_FIELDS,
    }),
    "show_next": vol.Schema({
        vol.Optional("categories"): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional("force", default=False): cv.boolean,
        **ANIM_FIELDS,
    }),
    "set_transition": vol.Schema({
        vol.Required("transition"): vol.In(TRANSITIONS),
        vol.Optional("step_interval_ms"): vol.Any(None, vol.All(vol.Coerce(int), vol.Range(min=0, max=10000))),
        vol.Optional("step_size"): vol.Any(None, vol.All(vol.Coerce(int), vol.Range(min=1, max=22))),
    }),
    "add_to_library": vol.Schema({
        vol.Required("category"): vol.All(cv.string, vol.Match(r"^[a-z0-9_]+$")),
        vol.Required("items"): cv.string,
        vol.Optional("source", default="manual"): cv.string,
    }),
    "post_message": vol.Schema({
        vol.Required("message"): cv.string,
        vol.Optional("minutes"): vol.Any(None, vol.All(vol.Coerce(float), vol.Range(min=0, max=1440))),
    }),
    "ai_message": vol.Schema({
        vol.Required("prompt"): cv.string,
        vol.Optional("duration"): vol.Any(None, DURATION),
        vol.Optional("show", default=True): cv.boolean,
        vol.Optional("skip_if_busy", default=False): cv.boolean,
        **ONLY_ACTIVE, **ANIM_FIELDS,
    }),
    "generate_content": vol.Schema({
        vol.Optional("categories"): vol.All(cv.ensure_list, [cv.string]),
    }),
    "end_temporary": vol.Schema({vol.Optional("match"): vol.Any(None, cv.string)}),
    "reload_library": vol.Schema({}),
    "restore": vol.Schema({}),
    "clear": vol.Schema({}),
}


def _board(hass: HomeAssistant) -> Board:
    board = hass.data.get(DOMAIN)
    if board is None:
        raise HomeAssistantError("Vestaboard isn't set up (Settings > Devices & services).")
    return board


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    if DOMAIN in config:
        ir.async_create_issue(
            hass, DOMAIN, "yaml_deprecated", is_fixable=False, issue_domain=DOMAIN,
            severity=ir.IssueSeverity.WARNING, translation_key="yaml_deprecated")
        if not hass.config_entries.async_entries(DOMAIN):
            hass.async_create_task(hass.config_entries.flow.async_init(
                DOMAIN, context={"source": SOURCE_IMPORT}, data=dict(config[DOMAIN])))

    async def handle(call: ServiceCall):
        board = _board(hass)
        d = dict(call.data)
        name = call.service
        if d.get("only_when_active") and not board.should_be_active():
            return {"skipped": "quiet hours or nobody home"} if call.return_response else None
        if d.get("skip_if_busy") and board.temporary_active:
            return {"skipped": "another temporary message is showing"} if call.return_response else None
        result = None
        if name == "send_text":
            await board.send_text(d["text"], d.get("by"), d["align"], d["valign"], d.get("duration"), d)
        elif name == "send_codes":
            await board.show(d["codes"], {"category": "codes"}, d.get("duration"), d)
        elif name == "show_pattern":
            result = {"pattern": await board.show_pattern(d.get("style"), d.get("duration"), d)}
        elif name == "show_next":
            result = await board.show_next(d.get("categories"), d["force"], d)
        elif name == "set_transition":
            board.settings["transition"] = d["transition"]
            for key in ("step_interval_ms", "step_size"):
                if d.get(key) is not None:
                    board.settings[key] = d[key]
            board._notify()
        elif name == "add_to_library":
            result = await hass.async_add_executor_job(
                board.library.add, d["category"], parse_lines(d["items"]), d["source"],
                board.rows, board.cols)
        elif name == "post_message":
            await board.post_message(d["message"], d.get("minutes"))
        elif name == "ai_message":
            result = {"text": await board.async_ai_message(d["prompt"], d.get("duration"), d, d["show"])}
        elif name == "generate_content":
            result = await board.async_generate_content(d.get("categories"))
        elif name == "end_temporary":
            result = {"restored": await board.end_temporary(d.get("match"))}
        elif name == "reload_library":
            await hass.async_add_executor_job(board.library.load)
            board._notify()
            result = {"counts": board.library.counts()}
        elif name == "restore":
            await board.restore()
        elif name == "clear":
            await board.clear()
        return result if call.return_response else None

    for name, schema in SCHEMAS.items():
        hass.services.async_register(DOMAIN, name, handle, schema,
                                     supports_response=SupportsResponse.OPTIONAL)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    board = Board(hass, entry)
    await board.async_load()
    hass.data[DOMAIN] = board
    entry.runtime_data = board
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    board.async_start()  # after the entities have restored their settings
    entry.async_on_unload(board.async_stop)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        hass.data.pop(DOMAIN, None)
    return ok
