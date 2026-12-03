# Security policy

HoxPi talks to a heating system. Please report vulnerabilities **privately**:
repository **Security** tab → **Report a vulnerability** (GitHub private vulnerability reporting).
Do not open a public issue for security problems.

You will get an acknowledgement within a few days; fixes are coordinated with you before anything is disclosed.

Scope: everything in this repository (bridge, dashboard, MCP server, MQTT/exporter, ESP32 firmware, install scripts).
HoxPi is meant for a trusted home network; see *Security notes* in the README for the hardening options
(2FA on the dashboard, MCP `allowed_clients` / `write_clients` / `token`).

Outbound connections HoxPi makes on its own: the weekly update notice
(`tools/hoxpi_update_check.py`, HTTPS GET of `github.com/newstedaut/HoxPi/releases/latest/download/latest.json`,
max. 4 KB, nothing sent). Turn it off in the dashboard or with `"update_check": {"enabled": false}` in `hoxpi-features.json`.
Automatic updates (`tools/hoxpi_autoupdate.py`, if enabled): downloads a release package from GitHub and installs it only
if it matches a signature made with the project key, which is not stored on GitHub; see `docs/AUTOUPDATE.md`.
Only if you opted in: swarm knowledge (`tools/hoxpi_schwarm.py`, once a day, outbound `wss://` to public Nostr relays,
structure data only, display-only on the receiving side; see `docs/SCHWARM.md`).

---

Sicherheitslücken bitte **privat** melden: Reiter **Security** → **Report a vulnerability**, nicht als öffentliches Issue.
Ausgehende Verbindungen von sich aus: der wöchentliche Update-Hinweis (nur Versionsnummer abholen, nichts senden), abschaltbar; und nur nach Zustimmung das Schwarmwissen (docs/SCHWARM.md).
