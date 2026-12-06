# FUND lox-Releases 06.12.2026 20:54 (4 neu, davon 4 skill-relevant)
Quelle: https://github.com/discostu105/lox/releases (nur gelesen). Skill-relevant = Stichwort aus config diff, config push, config pull, decompile, loxl, lox logic, simulator, mcp, loxone-config, adopt, drift, types.

## discostu105/lox v0.89.0 (2026-12-06T11:55) [SKILL-RELEVANT]
## ✨ New

- **`lox mcp serve --profile <name>`** removes tools and controls from the MCP server, for assistants that must never open a door. Denied controls disappear from every listing and every tool refuses them, `send_command` and scenes included.
  - The built-in `no-access-control` removes door locks, gates, the alarm, intercoms, NFC Code Touches, door openers wired as push-buttons, and the user and access tools
  - Define your own under `mcp_profiles:` in the config: deny tool categories or tools, and controls by type, room or name. Pick one with `--profile`, `LOX_MCP_PROFILE` or `mcp_profile:`
  - `lox mcp tools --profile <name>` lists what a client will see


## What's Changed
* lox mcp serve --profile: remove tools and controls from the MCP server by @discostu105 in https://github.com/discostu105/lox/pull/420


**Full Changelog**: https://github.com/discostu105/lox/compare/v0.88.0...v0.89.0

## discostu105/lox v0.90.0 (2026-12-06T13:13) [SKILL-RELEVANT]
## ✨ New

- **`lox logic compile`** takes `Circuit<n>: "lumitech"` on a light controller, Loxone Config's *Lumitech DMX* kind. Its moods take `temp(…)` and `rgb(…)`, and its output carries that value for logic, such as a program block that drives Hue lamps. A Lumitech circuit may drive a logic block or nothing.
  - `lox logic diff` shows a circuit whose kind changed.

## 🐛 Bug Fixes

- **`lox config push`** keeps the push settings of registered phones under firmware 17.3 too. 17.3 writes them in a newer format, and the push refused instead of carrying them into the upload
- **`lox logic compile`** removes a ref's wire into an actor when the source drops the write that fed the ref or replaces it with a value. Before, the actor kept that wire next to the value, and the wire won. A value on a port that Loxone Config wired is refused.
- **`lox logic compile`** refuses a value on a physical output (`I: on` on a relay), since the Miniserver ignores it and the relay stays off. Feed the output from a block, such as a `Not` without an input.


## What's Changed
* Bump the cargo-compatible group across 1 directory with 10 updates by @dependabot[bot] in https://github.com/discostu105/lox/pull/421
* config push: keep phone push settings written by firmware 17.3 by @discostu105 in https://github.com/discostu105/lox/pull/422
* feat(logic): Lumitech circuits on a light controller by @discostu105 in https://github.com/discostu105/lox/pull/424
* fix(compile): withdraw a ref's wire into an actor with the write that fed it by @discostu105 in https://github.com/discostu105/lox/pull/423


**Full Changelog**: https://github.com/discostu105/lox/compare/v0.89.0...v0.90.0

## discostu105/lox v0.91.0 (2026-12-06T13:54) [SKILL-RELEVANT]
## ✨ New

- **`lox logic compile`** renames a page from source: `page "EG Büro" (was: "EG Küche")`. Blocks stay on the page, and new ones go on it under the new title. Several renames happen at once, so a page can take the title another gives up. Drop `was:` once the Miniserver has the new title.

## 🐛 Bug Fixes

- **`lox logic rename`** works in a module whose templates are called from another file than their own. It stopped with "is not a template instance" on every setting of an instance's block (`licht.lc.Desc = …`)


## What's Changed
* logic rename: classify template calls across files like the compile by @discostu105 in https://github.com/discostu105/lox/pull/425
* feat(logic): rename a page from source with `page "New" (was: "Old")` by @discostu105 in https://github.com/discostu105/lox/pull/426


**Full Changelog**: https://github.com/discostu105/lox/compare/v0.90.0...v0.91.0

## discostu105/lox v0.91.1 (2026-12-06T14:16) [SKILL-RELEVANT]
## 🐛 Bug Fixes

- **`lox blind up/down`** and the MCP `blind` tool check that the blind moves. A blind moving the other way is stopped first (Loxone took `FullUp` during a `FullDown` as a stop), one already moving that way is left alone, and a command the blind ignored is sent once more; if it still does not move, the result says so (`ok: false`, exit code 1)
- **`lox get`, MCP `get_control` and `blind`** report a blind's state in plain terms: `position_percent` (0 = up, 100 = down), `moving` (`up`, `down` or `null`) and `shade_position_percent`, next to the raw states
- **`lox blind stop`** and the MCP `blind` tool (stop) send `stop`, the documented Jalousie command. The `off` sent before was answered with 200 but left the blind moving


## What's Changed
* fix(blind): reliable up/down with verification, stop via stop, plain-language state by @discostu105 in https://github.com/discostu105/lox/pull/427


**Full Changelog**: https://github.com/discostu105/lox/compare/v0.91.0...v0.91.1
