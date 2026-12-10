# FUND lox-Releases 09.12.2026 07:55 (5 neu, davon 5 skill-relevant)
Quelle: https://github.com/discostu105/lox/releases (nur gelesen). Skill-relevant = Stichwort aus config diff, config push, config pull, decompile, loxl, lox logic, simulator, mcp, loxone-config, adopt, drift, types.

## discostu105/lox v0.92.0 (2026-12-07T23:02) [SKILL-RELEVANT]
`lox web serve` shows rooms, live values and why something switched, on the phone too. Change the moods of your lights there.

## ✨ New

- **`lox web serve`**: a web UI for phone and desktop. See rooms and live values, what switched and why, your devices, and the Lox Logic source behind every control. Change the moods of lights, what wall switches do, the sun automatic of blinds, and automations, or edit the source. Review the changes, save them to the Miniserver and undo them. An assistant turns wishes such as "make the kitchen light warmer" into changes to review, with a language model of your choice. Changes from git and Loxone Config show up there, to take over or overwrite. See the [guide](https://github.com/discostu105/lox/blob/main/docs/guides/web.md)
- **`lox logic lsp`**: completes keywords, rooms, categories and the parameters of templates
- **`lox config push`** keeps users made or changed in the Loxone app, and their groups. Before, it refused to push

## 🚀 Improvements

- **Lox Logic `moods`**: `"New" was "Old": …` renames a mood. It keeps its number, so switches still find it
- **`lox config push`**: looks for changes made in the app once more right before the upload, and refuses if there are new ones

## 🐛 Bug Fixes

- **`lox config push`**: waits longer for a restarted Miniserver to tell when its rules changed. Before, the next push could refuse for no reason
- **`lox config push`**: goes ahead after a mere restart of the Miniserver. Before, it took the restart for a rule change made in the app
- **`lox tui`**, **`lox stream`** and other live connections give the Miniserver time to check the stored token. Before, they hung up after 5 seconds and asked for another token each time. With thousands of them, the check takes longer
- **`lox mcp serve`** and other long-running commands keep their token when the config directory is read-only
- Logins over the WebSocket use a JSON Web Token and are encrypted
- **`lox mcp serve`** reads live values over one connection. Before, each read logged in again, and many at once could restart the Miniserver


## What's Changed
* CI: dev-profile tests with nextest, rust-cache, macOS/Windows on main only by @discostu105 in https://github.com/discostu105/lox/pull/428
* Fewer, faster logins for live connections by @discostu105 in https://github.com/discostu105/lox/pull/431
* test(blind): cover the lox blind CLI path against a mock Miniserver by @discostu105 in https://github.com/discostu105/lox/pull/429
* lox web serve: a view-only web UI by @discostu105 in https://github.com/discostu105/lox/pull/430
* Fix main's CI and update dependencies by @discostu105 in https://github.com/discostu105/lox/pull/436
* Bump rand from 0.8.8 to 0.10.3 by @dependabot[bot] in https://github.com/discostu105/lox/pull/417
* Bump actions/setup-node from 6 to 7 in the actions group by @dependabot[bot] in https://github.com/discostu105/lox/pull/432
* Bump rustls from 0.23.47 to 0.23.48 in the cargo-compatible group by @dependabot[bot] in https://github.com/discostu105/lox/pull/433
* Bump aes from 0.8.4 to 0.9.2 by @dependabot[bot] in https://github.com/discostu105/lox/pull/434
* Bump zip from 2.6.1 to 9.7.3 by @dependabot[bot] in https://github.com/discostu105/lox/pull/435


**Full Changelog**: https://github.com/discostu105/lox/compare/v0.91.1...v0.92.0

## discostu105/lox v0.93.0 (2026-12-08T10:02) [SKILL-RELEVANT]
## ✨ New

- **`lox config merge --accept-version`** takes over a config saved by a new Loxone Config release

## 🐛 Bug Fixes

- **`lox web`** goes on after somebody saves the program with a new version of Loxone Config. It shows the new version and asks whether to accept it. Before, no change could be saved anymore
- **`lox config push`** and **`lox web`** draw a wire to an actuator through its reference on the page when that has no wires yet. Before, the next save in Loxone Config could disconnect the actuator


## What's Changed
* lox web: accept a new Loxone Config version; wire through idle refs by @discostu105 in https://github.com/discostu105/lox/pull/437


**Full Changelog**: https://github.com/discostu105/lox/compare/v0.92.0...v0.93.0

## discostu105/lox v0.94.0 (2026-12-08T10:46) [SKILL-RELEVANT]
## ✨ New

- **`lox web`** takes over moods and automatic rules changed in the Loxone app. Before, saving was blocked until you saved the program in Loxone Config. `lox config merge` and `lox config push` read these changes, too


## What's Changed
* Take over moods and automatic rules changed in the app by @discostu105 in https://github.com/discostu105/lox/pull/438


**Full Changelog**: https://github.com/discostu105/lox/compare/v0.93.0...v0.94.0

## discostu105/lox v0.95.0 (2026-12-08T16:01) [SKILL-RELEVANT]
`loxli web` draws every page of your program, with wires that run around the blocks. It shows live values and your
unsaved changes.

The project has a new name that you can search for. Your settings and projects keep working.

## ✨ New

- **`loxli web`** shows the pages of Loxone Config: zoom and move with your fingers, tap a block to see its wires, settings and source. Values are live, and your unsaved changes are marked
- **`loxli web`** shows every control and room in three views: *Control*, *Logic* and *Source*. A tap at the top switches between them and stays with the same thing
- **`loxli web`** search also finds blocks, pages of Loxone Config and lines of source. The assistant knows which block you look at. Unsaved changes have a dot, and *Changes* links to their block and source
- **`loxli web`** understands speech: tap the microphone to speak to the assistant. `--ai-speech-model` names the model
- **`loxli web`** sends traces of the assistant and of saves to Arize Phoenix, or another OTLP service, when `OTEL_EXPORTER_OTLP_ENDPOINT` is set. `--trace-content` adds the conversations

## 🚀 Improvements

- **lox is now loxli.** The command, the release files, the Homebrew formula and the repository have the new name
  - Homebrew also installs `lox` as a link, and releases still include the `lox-…` files
  - `~/.lox`, `lox.toml`, the `LOX_*` variables and Lox Logic keep their names
  - The Docker image is now `ghcr.io/discostu105/loxli`, with the binary at `/loxli`. `ghcr.io/discostu105/lox` gets no more updates

## 🐛 Bug Fixes

- **`loxli web`** keeps its bars in place when you switch between pages. A page you come back to shows at once


## What's Changed
* Show the pages of Loxone Config in lox web by @discostu105 in https://github.com/discostu105/loxli/pull/439
* lox web: one thing, three views by @discostu105 in https://github.com/discostu105/loxli/pull/440
* lox web: one search, and changes that lead to their place by @discostu105 in https://github.com/discostu105/loxli/pull/441
* lox web: speak to the assistant by @discostu105 in https://github.com/discostu105/loxli/pull/442
* lox web: traces of the assistant and of saves by @discostu105 in https://github.com/discostu105/loxli/pull/443
* Rename lox to loxli by @discostu105 in https://github.com/discostu105/loxli/pull/444


**Full Changelog**: https://github.com/discostu105/loxli/compare/v0.94.0...v0.95.0

## discostu105/lox v0.97.0 (2026-12-08T16:53) [SKILL-RELEVANT]
## ✨ New

- **`loxli web`**: apply the assistant's changes right in the chat, or let it apply them: ask for it, or turn on **Apply at once**. Changes about doors, alarms, users or heating always wait for your OK.


## What's Changed
* loxli web: apply the assistant's changes in the chat by @discostu105 in https://github.com/discostu105/loxli/pull/448


**Full Changelog**: https://github.com/discostu105/loxli/compare/v0.96.0...v0.97.0
