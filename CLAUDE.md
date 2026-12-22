# Vestaboard Local (Home Assistant custom integration)

Personal project for Graham and his brother; installed on their Home Assistant through HACS
as a custom repository. Not published to the HACS store; Issues are off on purpose.

## Layout
- `custom_components/vestaboard_local/` — the integration (domain `vestaboard_local`).
  - `layout.py`, `patterns.py`, `library.py`: pure Python, no HA imports (text layout, color
    patterns, quote library). Keep them that way so they're easy to test.
  - `api.py`: Local API client (`POST :7000/local-api/message`, header
    `X-Vestaboard-Local-Api-Key`; one-time `POST /local-api/enablement` trades the emailed
    token for the key).
  - `board.py`: the engine (sending, temporary messages, rotation scheduler, quiet hours,
    away mode via `zone.home`, Claude refill through `ai_task.generate_data`).
  - `render.py`: the board as an SVG picture (no Pillow), served by `image.py`.
  - Entities (`switch/number/select/time/sensor/button/text/image.py`) only edit `board.settings`
    / `board.categories` and restore them on restart.
  - `library/*.json`: bundled content, replaced on update. Users' own and Claude-written
    content goes to `/config/vestaboard/library` (option `library_dir`) and is never
    overwritten. Items de-duplicate across both.
- `blueprints/automation/vestaboard_local/`: now playing, welcome home, good morning, Claude note.
- `blueprints/script/vestaboard_local/post_message.yaml`: script for voice/Claude (MCP).
- Blueprint variables must not be named `context` (reserved by Home Assistant).
- `tests/`: pytest against real HA core with `pytest-homeassistant-custom-component`.

## Rules
- Run `python3 -m pytest -q` before every push; add a test for new behaviour.
- Bump `version` in `manifest.json`, then publish a GitHub release with tag `vX.Y.Z`
  (HACS offers updates from releases).
- Board is 6x22 (Flagship) or 3x15 (Note). Library items must fit (`layout.fits`).
- Never ask Claude for "real" quotes from people, films or comics: originals only.
- Keep service names stable; users' automations call them.
