# Vestaboard Local for Home Assistant

Run a Vestaboard from Home Assistant over its **Local API**, with no Vestaboard+ subscription:
a rotating library of quotes, generated color patterns, flap transitions, quiet hours, an away
mode, smart-home messages (now playing, welcome home, good morning) and, optionally, fresh
content written by Claude.

> Personal project, shared with family. It isn't supported and isn't listed in HACS.

## What you need

- Home Assistant 2025.8 or newer, with the Marketplace (formerly [HACS](https://hacs.xyz))
- A Vestaboard **Flagship** with Local API access. Request it from Vestaboard; they email you an
  **enablement token**. (Vestaboard doesn't document the Local API for the Note.)
- The board on a **fixed IP address**: set a DHCP reservation in your router.

## Install

1. **Marketplace (formerly HACS) → ⋮ (top right) → Custom repositories.** Add
   `https://github.com/gcdenton/ha-vestaboard-local` with type **Integration**.
   It isn't in the public listing, so this step is required.
2. Find **Vestaboard Local** in the Marketplace (it shows under **New**) → **Download**.
3. Restart Home Assistant (**Settings → System → ⏻ → Restart Home Assistant**).
4. **Settings → Devices & services → Add integration → Vestaboard Local.**
   - **IP address:** the board's fixed IP.
   - **Enablement token:** paste the code from Vestaboard's email. Home Assistant trades it for
     the permanent API key; the token only works once.
   - Already have the API key? Leave the token empty and paste the key instead.

The board starts rotating within a minute. Everything else is on the **Vestaboard** device page.

Updates appear in the Marketplace like any other integration.

## The device page

| Entity | What it does |
|---|---|
| Message | Type text here and it goes to the board (also from the phone app) |
| Message display time | How long a typed message stays up before the rotation resumes (0 = until the next rotation change) |
| Board | A picture of what the board shows right now, for dashboards |
| Add a quote / Quote category | Type `quote | author` to save a quote to your library, in the chosen category |
| Rotation | Turns the automatic rotation on or off |
| Minutes between messages | How often the rotation changes the board |
| Quiet hours start / end | No rotation in between. The board says "Good night", then goes blank. |
| Category: … | One switch per content category, plus *Abstract patterns* |
| Transition | Instant, Mix it up, Wave, Drift, Curtain, Rows, Diagonal, Random tiles |
| Transition step delay / columns per step | Animation speed |
| Pause when nobody's home | Uses `zone.home`. The first person back gets a new message. |
| Blank when nobody's home | Clears the board 5 minutes after everyone leaves |
| Good night message | Show "Good night" for 10 minutes before quiet hours blank the board |
| Weekly Claude refill | Sunday ~3 AM, Claude writes new shower thoughts, motivational and leadership lines |
| Next message / Clear / Ask Claude for new content | Buttons |
| Current message | What's on the board, with a text preview |

## Smart messages (blueprints)

Click to import, then create an automation (or script) from the blueprint and pick your devices:

- **Now playing** — song and artist while a speaker plays, back to the rotation when it stops:
  [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fgcdenton%2Fha-vestaboard-local%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fvestaboard_local%2Fnow_playing.yaml)
- **Welcome home** — greets people by name:
  [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fgcdenton%2Fha-vestaboard-local%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fvestaboard_local%2Fwelcome_home.yaml)
- **Good morning** — date and forecast, or a note written by Claude that can include today's
  calendar and your commute:
  [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fgcdenton%2Fha-vestaboard-local%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fvestaboard_local%2Fgood_morning.yaml)
- **Claude note** — now and then, Claude writes a short note about what's happening at home
  (weather, calendar, who's home, anything you pick):
  [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fgcdenton%2Fha-vestaboard-local%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fvestaboard_local%2Fclaude_note.yaml)
- **Post a message** (script) — lets voice assistants and Claude put messages on the board; see
  *Voice and Claude* below:
  [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fgcdenton%2Fha-vestaboard-local%2Fblob%2Fmain%2Fblueprints%2Fscript%2Fvestaboard_local%2Fpost_message.yaml)

They all skip quiet hours, and nobody-home times if *Pause when nobody's home* is on.

## Voice and Claude

1. Import the **Post a message** blueprint and create a script from it. Give the script a
   description, e.g. "Show a message on the Vestaboard in the dining room."
2. **Settings → Voice assistants → Expose**: expose that script. Exposing the Vestaboard device's
   switches and buttons too lets them change categories, rotation and so on.
3. If Claude is connected to Home Assistant (Model Context Protocol integration), it can now
   post messages: "Put 'Happy birthday, Mom!' on the board until noon."

Commute times for the morning note come from Home Assistant's **Waze Travel Time** (free) or
**Google Maps Travel Time** integrations; calendars from **Google Calendar**, **Remote
Calendar** (any iCal link) or **CalDAV**.

## Claude (optional)

1. Get an API key at [console.anthropic.com](https://console.anthropic.com) (billed separately
   from a Claude subscription; this uses pennies a month).
2. **Settings → Devices & services → Add integration → Anthropic.**
3. Make it the default AI Task (**Settings → System → General**), or pick it in
   **Vestaboard Local → Configure**.
4. Press **Ask Claude for new content** to try it, then turn on **Weekly Claude refill**.

Claude only writes original, unattributed lines. It's never asked for real quotes from people,
films or comics, because it can misremember them.

## Content

Built-in categories: Motivational, Leadership, Star Wars, Calvin and Hobbes, Shower thoughts,
Architecture & design, plus 12 generated pattern styles. Nothing repeats until a category runs out.

**Don't want a category?** Turn its switch off (or hide/disable the switch entity; that counts as
off too). It stays off through updates. Deleting the built-in files doesn't work: updates put them
back. To use only your own quotes, turn off **Use the built-in quote library** in
**Vestaboard Local → Configure**.

**Add quotes** from the device page: pick a **Quote category**, then type `quote | author` (the
author is optional) in **Add a quote**. Duplicates and lines too long for the board are rejected.
The action `vestaboard_local.add_to_library` does the same for many lines at once.

**Your own categories:** put a file like this in `/config/vestaboard/library/`, then restart.
A **Category: Family sayings** switch appears:

```json
{"category": "family_sayings", "name": "Family sayings",
 "items": [{"text": "We don't do boring.", "by": "Mom"}, {"text": "Snacks first."}]}
```

Everything you and Claude add lives in that folder and is never touched by updates.

## Actions

| Action | |
|---|---|
| `vestaboard_local.send_text` | Word-wrapped, centered text. `{red}`, `{blue}`… or `{63}` for color tiles. `duration` makes it temporary; `only_when_active` skips quiet hours/away. |
| `vestaboard_local.show_next` | Next rotation item (`force` replaces a temporary message) |
| `vestaboard_local.show_pattern` | A pattern, random or by `style` |
| `vestaboard_local.send_codes` | A raw 6×22 grid of character codes |
| `vestaboard_local.end_temporary` | Put the previous message back now (optional `match`) |
| `vestaboard_local.post_message` | Same as typing in the Message box (`minutes` optional) |
| `vestaboard_local.ai_message` | Claude writes a message from your `prompt`, checked to fit the board, and shows it |
| `vestaboard_local.generate_content` | Ask Claude for new library content |
| `vestaboard_local.add_to_library` / `reload_library` | Manage content |
| `vestaboard_local.set_transition`, `restore`, `clear` | |

Display actions also take `transition`, `step_interval_ms` and `step_size`.

## Dashboard card

```yaml
type: vertical-stack
cards:
  - type: picture-entity
    entity: image.vestaboard_board
    show_name: false
    show_state: false
  - type: entities
    title: Vestaboard
    entities:
      - text.vestaboard_message
      - number.vestaboard_message_display_time
      - select.vestaboard_quote_category
      - text.vestaboard_add_a_quote
      - switch.vestaboard_rotation
      - number.vestaboard_minutes_between_messages
      - time.vestaboard_quiet_hours_start
      - time.vestaboard_quiet_hours_end
      - select.vestaboard_transition
      - type: section
        label: Categories
      - switch.vestaboard_category_motivational
      - switch.vestaboard_category_leadership
      - switch.vestaboard_category_shower_thoughts
      - switch.vestaboard_category_star_wars
      - switch.vestaboard_category_calvin_and_hobbes
      - switch.vestaboard_category_architecture_design
      - switch.vestaboard_category_abstract_patterns
      - type: section
        label: Away & Claude
      - switch.vestaboard_pause_when_nobody_s_home
      - switch.vestaboard_blank_when_nobody_s_home
      - switch.vestaboard_weekly_claude_refill
      - button.vestaboard_next_message
      - button.vestaboard_ask_claude_for_new_content
```

## Upgrading from the YAML kit (v0.1)

If you ran the earlier copy-the-files version:

1. Copy your API key from `secrets.yaml` (`vestaboard_local_api_key`).
2. Move these out of `/config/packages/` (keep a backup elsewhere): `vestaboard.yaml`,
   `vestaboard_transitions.yaml`, `vestaboard_presence.yaml`, `vestaboard_context.yaml`,
   `vestaboard_claude.yaml`. The integration now does all of it.
3. Install from the Marketplace (above). It replaces `custom_components/vestaboard_local`.
4. Restart, then **Add integration → Vestaboard Local** with the IP and **API key**.
5. Set quiet hours, interval and transition on the device page; import the blueprints.
6. In `/config/vestaboard/library/`, keep the `generated_*.json` files (Claude's and your
   additions) and delete the other six (`star_wars.json`, `leadership.json`, …). They now ship
   with the integration, with a few fixes, and old copies would otherwise show up alongside.
7. Update your dashboard card (entity names changed; see above).

If the old `vestaboard_local:` YAML block is still present, it's imported once and a repair
reminds you to remove it.

## Development

```bash
pip install pytest-homeassistant-custom-component
python3 -m pytest -q
```

## Updating

When a new version is published, the Marketplace shows it within a few hours (or open
**Vestaboard Local** in the Marketplace and choose **⋮ → Update information**). Then
**Settings → Updates → Vestaboard Local → Install**, and restart Home Assistant.

Blueprints don't update by themselves: to get a newer version of one you already use, open
**Settings → Automations & scenes → Blueprints**, then **⋮ → Re-import blueprint**.
