"""Constants for Vestaboard Local."""
from __future__ import annotations

DOMAIN = "vestaboard_local"
DEFAULT_PORT = 7000

CONF_MODEL = "model"
CONF_ENABLEMENT_TOKEN = "enablement_token"
CONF_LIBRARY_DIR = "library_dir"
CONF_MIN_INTERVAL = "min_seconds_between_writes"
CONF_AI_TASK_ENTITY = "ai_task_entity"
CONF_BUILTIN_LIBRARY = "use_builtin_library"

DEFAULT_LIBRARY_DIR = "vestaboard/library"
DEFAULT_MIN_INTERVAL = 10
HISTORY_SIZE = 300

PATTERNS = "patterns"
PATTERNS_NAME = "Abstract patterns"

# Local API animation strategies. App names: column = Wave, reverse-column = Drift,
# edges-to-center = Curtain. "none" = instant flip, "mix" = random strategy per message.
STRATEGIES = ["column", "reverse-column", "edges-to-center", "row", "diagonal", "random"]
TRANSITIONS = ["none", "mix", *STRATEGIES]

# Settings held by the board and edited through entities (restored across restarts).
DEFAULT_SETTINGS = {
    "rotation": True,
    "interval_minutes": 30,
    "quiet_start": "22:30:00",
    "quiet_end": "06:30:00",
    "pause_when_away": True,
    "blank_when_away": False,
    "good_night": True,
    "claude_refill": False,
    "transition": "none",
    "step_interval_ms": 0,
    "step_size": 1,
    "message_minutes": 60,
    "quote_category": None,
}

# What Claude writes on a refill (originals only, never "real" quotes).
CLAUDE_REFILL = [
    ("shower_thoughts", 15,
     '"shower thoughts": short, clever, observational one-liners that make you see an '
     "everyday thing differently. Wry, warm, never mean, never crude."),
    ("motivational", 8,
     "short motivational lines in the spirit of a good coach: concrete, punchy, not cheesy, "
     "not cliche."),
    ("leadership", 8,
     "short leadership observations a thoughtful founder of a small business would pin above "
     "a desk: about teams, clients, craft, decisions."),
]
CLAUDE_THEMES = ["home", "time", "work", "nature", "food", "technology", "travel", "childhood",
                 "music", "weather", "sleep", "buildings", "cities", "tools", "animals",
                 "mornings", "habits", "light", "maps", "numbers"]
