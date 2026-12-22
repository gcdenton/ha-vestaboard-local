"""The board: sends messages, keeps the rotation going, and owns the user-facing settings."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime, time as dtime, timedelta
import logging
import os
import random
import time

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_KEY, CONF_HOST
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceNotFound
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
import homeassistant.util.dt as dt_util

from .api import VestaboardError, async_post, async_read
from .const import (
    CLAUDE_REFILL,
    CLAUDE_THEMES,
    CONF_AI_TASK_ENTITY,
    CONF_BUILTIN_LIBRARY,
    CONF_LIBRARY_DIR,
    CONF_MIN_INTERVAL,
    CONF_MODEL,
    DEFAULT_LIBRARY_DIR,
    DEFAULT_MIN_INTERVAL,
    DEFAULT_SETTINGS,
    HISTORY_SIZE,
    PATTERNS,
    PATTERNS_NAME,
    STRATEGIES,
)
from .layout import BOARD_SIZES, compose_lines, grid_to_text, render_text
from .library import Library, parse_lines
from .patterns import make_pattern

_LOGGER = logging.getLogger(__name__)
BUNDLED_LIBRARY = os.path.join(os.path.dirname(__file__), "library")
ZONE_HOME = "zone.home"
AWAY_BLANK_DELAY = 300      # seconds nobody is home before blanking
GOOD_NIGHT_SECONDS = 600    # "Good night" stays up this long before the board goes blank

CLAUDE_PROMPT = """Write {count} original {what}
Loosely lean toward the theme "{theme}", but variety matters more.

They will be shown on a split-flap board, {cols} characters wide and {rows} rows tall,
so each one must be {limit} characters or fewer.
Use only letters, numbers, spaces and . , ' ! ? - : ; ( ) & / %
No emoji, no hashtags, no quotation marks around the line.
Don't attribute them to anyone, and don't reuse well-known quotes or jokes.

Output exactly one per line, with nothing else: no numbering, no intro."""


def _parse_time(value: str) -> dtime:
    parts = [int(p) for p in str(value).split(":")[:3]] + [0, 0]
    return dtime(parts[0], parts[1], parts[2])


class Board:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.host: str = entry.data[CONF_HOST]
        self.api_key: str = entry.data[CONF_API_KEY]
        self.rows, self.cols = BOARD_SIZES[entry.data.get(CONF_MODEL, "flagship")]
        opts = entry.options
        self.min_interval = float(opts.get(CONF_MIN_INTERVAL, DEFAULT_MIN_INTERVAL))
        self.ai_task_entity: str | None = opts.get(CONF_AI_TASK_ENTITY) or None
        lib_dir = hass.config.path(opts.get(CONF_LIBRARY_DIR, DEFAULT_LIBRARY_DIR))
        bundled = BUNDLED_LIBRARY if opts.get(CONF_BUILTIN_LIBRARY, True) else None
        self.library = Library(bundled, lib_dir,
                               os.path.join(os.path.dirname(lib_dir), "history.json"), HISTORY_SIZE)

        self.settings: dict = dict(DEFAULT_SETTINGS)
        self.categories: dict[str, bool] = {}     # filled by the category switches
        self.rng = random.Random()

        self._lock = asyncio.Lock()
        self._last_write = 0.0
        self._gen = 0
        self._cancel_restore: Callable | None = None
        self._cancel_away: Callable | None = None
        self._cancel_good_night: Callable | None = None
        self._unsubs: list[Callable] = []
        self._listeners: list[Callable[[], None]] = []
        self._was_quiet: bool | None = None
        self._last_refill_day: str | None = None

        self.persistent: tuple[list[list[int]], dict] | None = None
        self.temp_until: float | None = None
        self.last_sent: datetime | None = None
        self.current: dict = {}
        self.current_grid: list[list[int]] | None = None
        self.last_message: str = ""
        self.last_quote: str = ""
        self.last_error: str | None = None

    # ------------------------------------------------------------------ lifecycle
    async def async_load(self) -> None:
        await self.hass.async_add_executor_job(self.library.load)
        _LOGGER.info("Vestaboard library loaded: %s", self.library.counts())
        grid = await async_read(async_get_clientsession(self.hass), self.host, self.api_key)
        if grid and len(grid) == self.rows and all(len(r) == self.cols for r in grid):
            self.current_grid = grid  # so the board picture is right from the start

    def category_names(self) -> dict[str, str]:
        names = {c: self.library.names.get(c, c) for c in self.library.items}
        names[PATTERNS] = PATTERNS_NAME
        return names

    @callback
    def async_start(self) -> None:
        self._unsubs.append(async_track_time_interval(self.hass, self._async_tick, timedelta(minutes=1)))
        self._unsubs.append(async_track_state_change_event(self.hass, [ZONE_HOME], self._zone_changed))
        self.hass.async_create_task(self._async_tick())

    @callback
    def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        for name in ("_cancel_restore", "_cancel_away", "_cancel_good_night"):
            cancel = getattr(self, name)
            if cancel:
                cancel()
                setattr(self, name, None)

    # ------------------------------------------------------------------ entity plumbing
    @callback
    def add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb) if cb in self._listeners else None

    @callback
    def _notify(self) -> None:
        for cb in list(self._listeners):
            cb()

    @callback
    def set_setting(self, key: str, value) -> None:
        self.settings[key] = value
        self._notify()

    @callback
    def set_category(self, category: str, enabled: bool) -> None:
        self.categories[category] = enabled
        self._notify()

    def enabled_categories(self) -> list[str]:
        cats = list(self.library.items) + [PATTERNS]
        return [c for c in cats if self.categories.get(c, True)]

    # ------------------------------------------------------------------ state checks
    @property
    def temporary_active(self) -> bool:
        return self.temp_until is not None and time.monotonic() < self.temp_until

    def in_quiet_hours(self, now: dtime | None = None) -> bool:
        now = now or dt_util.now().time()
        start = _parse_time(self.settings["quiet_start"])
        end = _parse_time(self.settings["quiet_end"])
        if start == end:
            return False
        return start <= now < end if start < end else (now >= start or now < end)

    def people_home(self) -> int | None:
        state = self.hass.states.get(ZONE_HOME)
        try:
            return int(float(state.state)) if state else None
        except (TypeError, ValueError):
            return None

    def presence_ok(self) -> bool:
        if not self.settings["pause_when_away"]:
            return True
        home = self.people_home()
        return home is None or home > 0  # no zone data: don't block anything

    def should_be_active(self) -> bool:
        return not self.in_quiet_hours() and self.presence_ok()

    # ------------------------------------------------------------------ sending
    def _resolve_anim(self, data: dict | None = None) -> dict | None:
        data = data or {}

        def pick(key):
            return data[key] if data.get(key) is not None else self.settings.get(key)

        strategy = pick("transition")
        if strategy in (None, "none"):
            return None
        if strategy == "mix":
            strategy = self.rng.choice(STRATEGIES)
        anim = {"strategy": strategy}
        for key in ("step_interval_ms", "step_size"):
            if pick(key) is not None:
                anim[key] = int(pick(key))
        return anim

    async def _post(self, grid: list[list[int]], anim: dict | None) -> None:
        body = {"characters": grid, **anim} if anim else grid
        session = async_get_clientsession(self.hass)
        async with self._lock:
            wait = self.min_interval - (time.monotonic() - self._last_write)
            if wait > 0:
                await asyncio.sleep(wait)
            try:
                await async_post(session, self.host, self.api_key, body)
            except VestaboardError as err:
                self.last_error = str(err)
                self._notify()
                raise HomeAssistantError(str(err)) from err
            self._last_write = time.monotonic()
            self.last_error = None

    def _record(self, meta: dict, grid: list[list[int]], anim: dict | None, duration: int | None) -> None:
        self.last_sent = dt_util.utcnow()
        self.current_grid = grid
        self.current = {
            **meta,
            "temporary": bool(duration),
            "duration": duration,
            "transition": anim["strategy"] if anim else "none",
            "sent_at": dt_util.now().isoformat(),
            "preview": grid_to_text(grid),
        }
        self._notify()

    async def show(self, grid: list[list[int]], meta: dict, duration: int | None = None,
                   anim_data: dict | None = None) -> None:
        if len(grid) != self.rows or any(len(r) != self.cols for r in grid):
            raise HomeAssistantError(f"Grid must be {self.rows}x{self.cols}")
        anim = self._resolve_anim(anim_data)
        self._gen += 1
        gen = self._gen
        if self._cancel_restore:
            self._cancel_restore()
            self._cancel_restore = None
        await self._post(grid, anim)
        if duration:
            self.temp_until = time.monotonic() + duration

            async def _restore(_now) -> None:
                self._cancel_restore = None
                if gen == self._gen:
                    await self._safe(self.restore())

            self._cancel_restore = async_call_later(self.hass, duration, _restore)
        else:
            self.temp_until = None
            self.persistent = (grid, meta)
        self._record(meta, grid, anim, duration)

    async def restore(self) -> None:
        """Put the last non-temporary message back."""
        self.temp_until = None
        if self.persistent:
            await self.show(*self.persistent)
        else:
            self._notify()

    async def end_temporary(self, match: str | None = None) -> bool:
        if not self.temporary_active:
            return False
        if match and match.upper() not in str(self.current.get("text", "")).upper():
            return False
        await self.restore()
        return True

    async def send_text(self, text: str, by: str | None = None, align: str = "center",
                        valign: str = "middle", duration: int | None = None,
                        anim_data: dict | None = None) -> None:
        grid = render_text(text, by, self.rows, self.cols, align, valign)
        await self.show(grid, {"text": text, "by": by, "category": "custom"}, duration, anim_data)

    async def clear(self) -> None:
        await self.show([[0] * self.cols for _ in range(self.rows)], {"text": "", "category": "blank"})

    async def show_pattern(self, style: str | None = None, duration: int | None = None,
                           anim_data: dict | None = None) -> str:
        style, grid = make_pattern(self.rows, self.cols, style, self.rng)
        await self.show(grid, {"pattern": style, "category": PATTERNS}, duration, anim_data)
        return style

    async def show_next(self, categories: list[str] | None = None, force: bool = False,
                        anim_data: dict | None = None) -> dict:
        if self.temporary_active and not force:
            return {"skipped": "a temporary message is showing"}
        cats = categories or self.enabled_categories()
        usable = [c for c in cats if c == PATTERNS or self.library.items.get(c)]
        if not usable:
            return {"skipped": "no categories enabled"}
        cat = self.rng.choice(usable)
        if cat == PATTERNS:
            style = await self.show_pattern(anim_data=anim_data)
            return {"category": PATTERNS, "pattern": style}
        item = self.library.pick([cat], self.rng)
        grid = render_text(item.text, item.by, self.rows, self.cols)
        await self.show(grid, {"text": item.text, "by": item.by, "category": item.category,
                               "item_id": item.id}, None, anim_data)
        await self.hass.async_add_executor_job(self.library.save_history)
        return {"category": item.category, "text": item.text, "by": item.by}

    async def post_message(self, text: str, minutes: float | None = None) -> None:
        """The message box: show text now; temporary for `minutes` (0 = until the rotation moves on)."""
        self.last_message = text
        minutes = self.settings["message_minutes"] if minutes is None else minutes
        duration = int(float(minutes) * 60) or None
        await self.send_text(text, duration=duration)

    async def add_quote(self, line: str, category: str | None = None) -> dict:
        """The Add a quote box: 'text | author' into the chosen category (your own folder)."""
        category = category or self.settings.get("quote_category") or next(iter(self.library.items), "my_quotes")
        entries = parse_lines(line)
        if not entries:
            raise HomeAssistantError("Type a quote first (optionally: quote | author).")
        result = await self.hass.async_add_executor_job(
            self.library.add, category, entries, "added", self.rows, self.cols)
        if not result["added"]:
            reason = result["rejected"][0]["reason"] if result["rejected"] else "not added"
            raise HomeAssistantError(f"Quote not added: {reason}.")
        self.last_quote = entries[0][0]
        self._notify()
        return result

    async def async_ai_message(self, prompt: str, duration: int | None = None,
                               anim_data: dict | None = None, show: bool = True) -> str:
        """Ask Claude (the AI Task) for a message that fits the board, then show it."""
        rules = (
            f"\n\nIt will be shown on a split-flap board: at most {self.rows} lines, each at most "
            f"{self.cols} characters, including spaces. Use only letters, numbers, spaces and "
            ". , ' ! ? - : ; ( ) & / % and the degree sign. No emoji, no quotation marks around "
            "it, no line numbers. Never invent facts that weren't given to you. Output only the message."
        )
        text = ""
        for attempt in range(2):
            data = {"task_name": "vestaboard message", "instructions": prompt + rules}
            if attempt:
                data["instructions"] += (f"\n\nYour previous answer was too long for the board:\n{text}\n"
                                         "Write a shorter one.")
            if self.ai_task_entity:
                data["entity_id"] = self.ai_task_entity
            try:
                resp = await self.hass.services.async_call(
                    "ai_task", "generate_data", data, blocking=True, return_response=True)
            except ServiceNotFound as err:
                raise HomeAssistantError(
                    "No AI Task is set up. Add the Anthropic integration and choose it in "
                    "Vestaboard Local's options (or make it the default AI Task).") from err
            text = str((resp or {}).get("data") or "").strip().strip("`").strip('"').strip()
            if text and compose_lines(text, None, self.rows, self.cols) is not None:
                break
        if not text:
            raise HomeAssistantError("Claude returned an empty message")
        if show:
            await self.send_text(text, duration=duration, anim_data=anim_data)
        return text

    async def _safe(self, coro) -> None:
        """Run a board action from a timer: log failures instead of raising."""
        try:
            await coro
        except HomeAssistantError as err:
            _LOGGER.warning("Vestaboard: %s", err)

    # ------------------------------------------------------------------ the scheduler
    async def _async_tick(self, _now: datetime | None = None) -> None:
        now = dt_util.now()
        quiet = self.in_quiet_hours(now.time())
        if self._was_quiet is None:
            self._was_quiet = quiet
        elif quiet != self._was_quiet:
            self._was_quiet = quiet
            await (self._enter_quiet() if quiet else self._leave_quiet())

        if (self.settings["claude_refill"] and now.weekday() == 6 and now.hour == 3
                and self._last_refill_day != now.date().isoformat()):
            self._last_refill_day = now.date().isoformat()
            self.hass.async_create_task(self.async_generate_content(scheduled=True))

        if not self.settings["rotation"] or quiet or not self.presence_ok() or self.temporary_active:
            return
        interval = timedelta(minutes=float(self.settings["interval_minutes"]))
        if self.last_sent is None or dt_util.utcnow() - self.last_sent >= interval - timedelta(seconds=30):
            await self._safe(self.show_next())

    async def _enter_quiet(self) -> None:
        if not self.settings["rotation"] or not self.presence_ok():
            return
        if self.settings["good_night"]:
            await self._safe(self.send_text("Good night"))

            async def _blank(_now) -> None:
                self._cancel_good_night = None
                if self.in_quiet_hours():
                    await self._safe(self.clear())

            self._cancel_good_night = async_call_later(self.hass, GOOD_NIGHT_SECONDS, _blank)
        else:
            await self._safe(self.clear())

    async def _leave_quiet(self) -> None:
        if self._cancel_good_night:
            self._cancel_good_night()
            self._cancel_good_night = None
        if self.settings["rotation"] and self.presence_ok():
            await self._safe(self.show_next(force=True))

    @callback
    def _zone_changed(self, event: Event) -> None:
        def count(state):
            try:
                return int(float(state.state)) if state else None
            except (TypeError, ValueError):
                return None

        old, new = count(event.data.get("old_state")), count(event.data.get("new_state"))
        if new == 0 and old != 0:
            if self.settings["blank_when_away"]:
                async def _blank(_now) -> None:
                    self._cancel_away = None
                    if self.people_home() == 0 and self.settings["blank_when_away"]:
                        await self._safe(self.clear())

                if self._cancel_away:
                    self._cancel_away()
                self._cancel_away = async_call_later(self.hass, AWAY_BLANK_DELAY, _blank)
        elif new and new > 0 and old == 0:
            if self._cancel_away:
                self._cancel_away()
                self._cancel_away = None
            if self.settings["rotation"] and not self.in_quiet_hours():
                self.hass.async_create_task(self._safe(self.show_next(force=True)))

    # ------------------------------------------------------------------ Claude
    async def async_generate_content(self, categories: list[str] | None = None,
                                     scheduled: bool = False) -> dict:
        results: dict[str, dict] = {}
        try:
            for cat, count, what in CLAUDE_REFILL:
                if categories and cat not in categories:
                    continue
                data = {
                    "task_name": f"vestaboard {cat}",
                    "instructions": CLAUDE_PROMPT.format(
                        count=count, what=what, theme=self.rng.choice(CLAUDE_THEMES),
                        cols=self.cols, rows=self.rows, limit=int(self.rows * self.cols * 0.7)),
                }
                if self.ai_task_entity:
                    data["entity_id"] = self.ai_task_entity
                resp = await self.hass.services.async_call(
                    "ai_task", "generate_data", data, blocking=True, return_response=True)
                text = (resp or {}).get("data") or ""
                results[cat] = await self.hass.async_add_executor_job(
                    self.library.add, cat, parse_lines(str(text)), "claude", self.rows, self.cols)
        except ServiceNotFound as err:
            msg = ("No AI Task is set up. Add the Anthropic integration, then choose its AI Task "
                   "entity in Vestaboard's options (or make it the default AI Task).")
            persistent_notification.async_create(self.hass, msg, "Vestaboard: Claude refill failed",
                                                 "vestaboard_local_claude")
            if scheduled:
                return results
            raise HomeAssistantError(msg) from err
        except HomeAssistantError as err:
            persistent_notification.async_create(self.hass, str(err), "Vestaboard: Claude refill failed",
                                                 "vestaboard_local_claude")
            if scheduled:
                return results
            raise
        lines = [f"- {cat.replace('_', ' ')}: added {r['added']}, rejected {len(r['rejected'])}"
                 for cat, r in results.items()]
        persistent_notification.async_create(
            self.hass, "\n".join(lines) + "\n\n(Rejected = duplicates or too long for the board.)",
            "Vestaboard: Claude wrote new content", "vestaboard_local_claude")
        self._notify()
        return results
