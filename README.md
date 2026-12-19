<img src="HoxPi.png" alt="HoxPi" width="300">

# HoxPi — open gateway for Hoval® TopTronic® E

[![HoxPi installations](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fnewstedaut%2FHoxPi%2Fnutzung%2Fbadge.json)](https://github.com/newstedaut/HoxPi/issues/3) [![Buy Me a Coffee](https://img.shields.io/badge/☕-Buy%20me%20a%20coffee-ffdd00)](https://buymeacoffee.com/quantumglitch) [![PayPal](https://img.shields.io/badge/PayPal-Donate-00457C?logo=paypal&logoColor=white)](https://www.paypal.com/donate/?hosted_button_id=HWBBHDSVD3MCC)

> **1.4 moves HoxPi to the standard Linux directories** (`/opt/hoxpi`, `/etc/hoxpi`, `/var/lib/hoxpi`, `/var/log/hoxpi`) and needs one update by hand — the self-update cannot move an installation:
> `cd hoxpi && git pull && sudo bash install.sh` · your settings are kept and moved. After that, signed releases install themselves again if you switched that on.
> Deutsch: **1.4 zieht HoxPi auf die Linux-Standardverzeichnisse um** und braucht einmal ein Update von Hand (derselbe Befehl) — Einstellungen bleiben erhalten und ziehen mit. Danach spielen sich unterschriebene Versionen wieder von selbst ein, wenn du das eingeschaltet hast.

**Raspberry Pi + USB-CAN adapter = a drop-in replacement for the Hoval Modbus gateway.**
HoxPi passively reads the CAN bus of a Hoval® TopTronic® E system (heat pump, ventilation, buffer module) and exposes every datapoint as **Modbus-TCP (port 502)** — exactly like the original HovalConnect Modbus gateway. The official **Loxone Hoval templates work 1:1**, Home Assistant gets a ready-made config, and an optional **Grafana stack** provides long-term charts. Entirely local, no cloud.

> **Disclaimer:** Independent open-source project, **not affiliated with Hoval AG**. Hoval® and TopTronic® are trademarks of Hoval AG. Use at your own risk — you are interfacing with your own heating system.

> **Note on the refrigeration controller:** some code comments and register descriptions use the
> notation `pCO xxxx` for refrigerant-circuit values. That is only the name of the **address space**
> (four-digit page/offset notation) — it is **not** a statement about the hardware. The refrigeration
> controller of the UltraSource B is a **HAICO 31.4-S (NXP LPC1788)**, not a CAREL pCO; only the
> electronic-expansion-valve module is a CAREL (EVD mini). HoxPi never writes to that controller.

## Features

- **Modbus-TCP gateway emulation** — register numbers match the official Hoval datapoint list, so the official Loxone Library templates (Heating & Cooling, Ventilation, Energy Management) work without modification
- **Safe writing**: default read-only; writes require an explicit per-register whitelist **plus** value-range check, rate limit and cold-cache protection
- **Web dashboard** (port 80, DE/EN): live values in plain language, all registers with descriptions (hover tooltips), sortable/searchable register table with **write-permission checkboxes**, integration guide, network/IP configuration
- **Home Assistant**: auto-generated Modbus package (`hoxpi.yaml` download) + optional MQTT with auto-discovery; includes a **stale-data alarm** (`binary_sensor.hoxpi_daten_veraltet`, device_class *problem*): turns ON when the bridge has not answered or `can0` has received nothing for `stale_min` minutes (default 10, configurable in `hoxpi-features.json` → `mqtt_ha.stale_min`), attributes show age and reason; plus `binary_sensor.hoxpi_kuehl_wartet` ("cooling requested, refrigeration controller waiting for circuit temperature": HC1 = 22 ∧ UKA valve open ∧ WEZ off, attributes phase 0–3 / heat-pump flow / return / start rule) — the exporter mirrors it as `hoval_kuehl_phase` (0 none, 1 waiting, 2 condition met, 3 active). The start rule follows the refrigeration controller's own cooling logic: it releases the compressor once the **return ≥ 19.0 °C and the flow ≥ 18.0 °C have held for 15 min without interruption** (cooling setpoint clamped to 18.0 °C + 1 K band; the dashboard shows the elapsed timer from Prometheus)
- **Grafana statistics** (optional, can be toggled on/off in the dashboard): Prometheus exporter → Prometheus (400 days retention) → provisioned Grafana dashboard (27 panels: temperatures, power, COP, Smart Grid, daily energy/heat per mode, compressor modulation vs. output setpoint, heat-pump flow/return/volume flow, refrigerant circuit (air inlet, suction gas, hot gas, superheat, low pressure), WEZ status timeline, cooling phase timeline (requested / waiting for circuit temperature / start mark reached / active), active fault as plain text W/B/E:nn plus fault minutes per code, running hours and compressor starts per day, ventilation, bridge health: warm-cache stale/loaded words, CAN registers seen, bridge uptime) — the exporter (`:9101/metrics`) also exposes the compressor-level data (fg=60) that is missing from Hoval's official Modbus list: lifetime energy counters (heating/cooling/DHW), running hours per mode, heat-pump flow/return, circulation pump speed, volume flow, WEZ status, error code and the per-mode output setpoints
- **Data freshness per register**: a separate fast lane polls the live values (modulation, power, flow/return, DHW, status, outdoor temperature, fault code, volume flow) every 5 s (`--fast-interval`, 0 = off); the bridge stamps every CAN confirmation and reports registers that were never answered (`never`) or went silent (`frozen`, age > 4x the measured poll sweep) in `bridge_state.json`. The exporter exposes `hoxpi_reg_age_seconds{reg}`, `hoxpi_reg_never`, `hoxpi_reg_frozen`, `hoxpi_bridge_sweep_seconds{lane}`; the MCP `get_status` adds a `datenfrische` block and warns instead of handing a frozen value to the AI as a measurement
- **Cooling with the official template**: the base setting Hoval's service normally makes, the 07-044 clamp and the strategy-3/4 trap are documented in [docs/COOLING.md](docs/COOLING.md)
- **SG-Ready / PV surplus**: full support for Hoval's Smart Grid offset registers (Use Case 8 of the Hoval Modbus guideline)
- **Fault watcher & short-cycle alarm** (fault codes decoded to plain text `W/B/E:nn` = warning/blocking/lock-out from register 1534) with **in-dashboard configuration** (Security page: thresholds for starts/h, DHW drop, webhook URL, MQTT) - no file editing needed
- **Self-healing after power cuts**: a setpoint-state guard (`watch/hoval_sollzustand.py`, cron */5) restores the basic operating mode by itself when the controller comes back in a different state (e.g. after a power failure or a service visit) — **off by default**, acts only on the registers/values you enter in `/etc/hoxpi/sollzustand.json`, writes only through the bridge whitelist, pause with `sudo touch /etc/hoxpi/WARTUNG`; status on the Security page
- **History charts** (`/verlauf`, 24h/7d/30d) and a **newly discovered datapoints** card (catalogue cross-check) on the dashboard
- **Analysis** (`/auswertung`): what house and heat pump really do, from your own readings — house line (W/K, heating limit, load at −10/−15 °C), the **measured map of the heat pump** (COP and heat output per outdoor/flow temperature) and heating vs. hot water per month. The map can be downloaded as a heat-pump profile for [Akkudoktor-EOS](https://github.com/Akkudoktor-EOS/EOS)
- **Remote console** (`/display`): wall-panel style view (outdoor/room/flow/DHW temperatures, ventilation, HC1 status) and a searchable parameter catalogue, every value with its age; works read-only from the bridge cache. Optional panel daemon (`panel/hoxpi_panel.py`) lets the Pi join the CAN bus as an extra operating panel — it starts **dry** (sends nothing); live mode, writing (only the HC1 room setpoints 03-051/03-053/03-054, code + 2FA, read-back, night lock) and `0x44` subscriptions are each off until you switch them on in its `config.json`. See [docs/DISPLAY.md](docs/DISPLAY.md)
- **AI interface (MCP)**: built-in [Model Context Protocol](https://modelcontextprotocol.io) server (`http://<pi-ip>:8808/mcp`) — AI assistants like Claude can inspect the system live, explain values, analyse Prometheus history and diagnose faults in plain language. Add it to **Claude Desktop** via `mcp-remote` in `claude_desktop_config.json` (needs Node.js; exact snippet on the dashboard's *Integration* page — Claude's hosted "custom connectors" require a public https URL, so the local bridge is the way to go on a home network). Writing via MCP is **off by default** (`config.json: enable_write`) and always requires explicit confirmation plus all bridge safeguards; if the bridge refuses a write, `write_register` now says so with the bridge's reason instead of only reporting "value did not stick"
- **Behind a reverse proxy**: `HOXPI_HTTP_BIND` / `HOXPI_HTTP_PORT` (environment of `hoval-status.service`, default all interfaces / port 80) move the dashboard e.g. to `127.0.0.1:8080`; `/api/auth/check` answers 204 when logged in (or login disabled), otherwise redirects to the login page — usable as `forward_auth` target (e.g. Caddy) to put other local services behind the HoxPi login
- **MCP access guard**: in `/etc/hoxpi/mcp.json` `allowed_clients` limits who may connect at all, `write_clients` who may call `write_register` / `set_whitelist` (**default: only 127.0.0.1**), optional `token` makes `Authorization: Bearer <token>` mandatory; requests with a foreign `Host` or `Origin` header (DNS rebinding from a browser) are rejected. Example: `{"enable_write": true, "allowed_clients": ["192.0.2.0/24", "127.0.0.1"], "write_clients": ["192.0.2.50"]}`
- **MCP behind a reverse proxy or tunnel**: every request then arrives from 127.0.0.1, which is a write client by default. Remove 127.0.0.1 from `write_clients` and set a `token`. Changing the write whitelist is no longer offered over MCP (dashboard only, behind 2FA); `allow_whitelist_via_mcp: true` brings it back if you really want that.
- **Several heat generators on one bus**: answers are assigned by the sender node in the CAN ID (unit ID & 0x1F), so a second heat pump (WEZ 2..16) no longer overwrites the registers of WEZ 1; generate `registers.json` with e.g. `tools/gen_registers.py <list.xlsx> 1,2,520,143` and the bridge polls the extra units **read-only** (writes only to WEZ 1 and the HomeVent unit). `--no-sender-filter` restores the old behaviour. Not yet field-tested with two units
- **CAN stall watchdog** (optional, `tools/can0_watchdog.py` + `systemd/can0-watchdog.service`): detects a silent USB-CAN adapter (no RX for 60 s / no TX for 120 s), rebuilds the link (can0 restart, then gs_usb re-bind), restarts the bridge and publishes `hoxpi/can0_watchdog/letzte_heilung` via MQTT; at most 6 actions per 24 h; never writes to the heat pump
- **Robust bridge**: if the CAN adapter drops out (link down, USB re-bind), the bridge reopens the bus by itself instead of silently serving old values (`bus_reopens` in `bridge_state.json`); datapoints that never answer on your system are only asked every 10th sweep (`--dead-skip`, 0 = always), which shortens the full sweep; 32-bit registers are never written. Further modules can be polled read-only with `--poll-units 143` (PS module, GET ID as the system itself uses), and `--wez-system-id` asks a second heat generator with the system's own ID (`0x1FE00802`) — both IDs were verified by a user on a two-heat-pump system, neither option is on by default
- **Library versions**: the bridge runs with pymodbus 3.6 to 3.12 (Debian 13 ships 3.8.6; pymodbus 3.13+ replaced the datastore and is refused with a clear message), the MCP server needs the `mcp` 1.x series (`install.sh` pins `mcp<2`). A test suite (`tests/`, `pytest`) covers frame decoding, the sender filter, every write safeguard, the MCP access guard and an end-to-end run with a virtual CAN bus and a real Modbus server; it runs on every push

## Screenshots

Live dashboard on the Pi (port 80) — no cloud, German/English:

| Start | Live values |
|---|---|
| ![Start](docs/screenshots/start.jpg) | ![Live values](docs/screenshots/live-werte.jpg) |

| All decoded datapoints | Registers & write permissions |
|---|---|
| ![All values](docs/screenshots/alle-werte.jpg) | ![Registers](docs/screenshots/register.jpg) |

| Loxone / Home Assistant integration | Feature toggles & 2FA |
|---|---|
| ![Integration](docs/screenshots/integration.jpg) | ![Features](docs/screenshots/funktionen.jpg) |

| Commissioning wizard (live on the Pi) | |
|---|---|
| ![Wizard](docs/screenshots/assistent.jpg) | |

## Hardware

| Part | Note |
|---|---|
| Raspberry Pi 4 | 2 GB RAM is plenty |
| USB-CAN adapter | tested: DSD-TECH SH-C30G |
| microSD ≥ 16 GB, PSU 5 V/3 A | PoE splitter works too |

CAN wiring: tap the bus **in parallel** at the Hoval **WEZ module**, terminal "+ ⏚ H L" (H/L/GND). The existing bus keeps running — HoxPi listens passively and polls politely. **Do not** use terminal X4 (that is the RS-485 link indoor ↔ outdoor unit, not CAN).

> **ESP32 instead of a Pi?** [`esp32-gateway/`](esp32-gateway/README.md) holds an ESP-IDF port of the bridge core (CAN ↔ Modbus-TCP :502, same register map, same write safeguards) for PoE boards like Olimex ESP32-EVB or Waveshare ESP32-S3-POE-ETH. Protocol core is verified against this bridge on the host (`test/`); not yet run on hardware.

## Install

**Quick install** (Raspberry Pi OS / Debian, flash with the Raspberry Pi Imager and enable SSH there, then):

```bash
git clone https://github.com/newstedaut/HoxPi.git hoxpi && cd hoxpi
bash install.sh --dry-run    # preflight only (Python, CAN adapter, files) - shows what would happen, changes nothing
sudo bash install.sh --yes   # fully automatic incl. Grafana; omit --yes for interactive
```

Afterwards open `http://<pi-ip>/` — done. Recommended first step: set up 2FA on the *Security* page.

**Update an existing installation:** `cd hoxpi && git pull && sudo bash install.sh` — your settings (everything in `/etc/hoxpi`) are kept. From 1.3 on, answer *yes* to the automatic-update question and you will not need this again.

The installer asks to download the **official Hoval datapoint list** (xlsx) from hoval.com — it is **not** included in this repository for copyright reasons. Two small generators (`tools/gen_registers.py`, `tools/gen_reg_texts.py`) build `registers.json` (register map) and `reg_texts.json` (names + descriptions DE/EN) from it locally.

> **Note on datapoint-list versions & controller firmware:** Hoval extends the datapoint list over time (tested up to **V2-11-12 / rev. ≥2.38**, which added e.g. *room setpoint cooling* and refrigerant-circuit diagnostics). HoxPi accepts any list version — datapoints your controller firmware does not know simply never answer on the CAN bus and stay empty. That is expected, not an error. Rule of thumb: the newer your TopTronic E controller firmware, the more of the new datapoints will respond.
>
> **Auto-update:** `tools/update_datapoints.py --check|--apply [--restart]` downloads the current list, regenerates both JSON files when it changed (with backups and a sanity check) and can restart the bridge. Optional monthly timer: `systemd/hoval-datapoints-update.{service,timer}` — so the register map keeps itself up to date, e.g. after a Hoval service visit updated the controller firmware.
>
> **Sharing new datapoints:** the discovery scanner logs every CAN datapoint that answers a GET. `tools/discovery_export.py --stats` shows which of them are *not* in Hoval's list; with a curated `tools/discovery_names.json` (template: `discovery_names.example.json`, only entries with `"verified": true`) it writes a ready-to-commit CSV for [hoval_datapoints](https://github.com/newstedaut/hoval_datapoints)`/community_additions`. `--all-new` also lists unnamed finds, marked UNVERIFIED.
>
> **Error structure capture (dp 29042-29046):** Hoval's "active error 1-5" datapoints answer with a 16-byte record, but the Modbus list maps all 9 fields to the same raw value. `tools/fehler_catcher.py` (admin cron, read-only, no sudo) watches 1534/1540/1565... every minute and, on any change, records 45 s of `candump`, reassembles the multi-frame answers and writes them next to the Modbus values (`~/fehler_catch/`). `--test` forces a baseline capture. Field offsets will be derived from the first real event.

## Security notes

- **Two-factor authentication (TOTP)**: on the dashboard's *Security* page you can protect all write actions (register permissions, network/IP config, statistics toggle) with any authenticator app (Google/Microsoft Authenticator, Aegis, 1Password …) — scan the QR code, done. Sign-in lasts 30 days per browser; reading stays open. Strongly recommended before exposing the dashboard to a shared network
- Run in a **trusted home network**; no cloud, no telemetry — your system's data never leaves your network
- **Update notice** (installer asks, default *yes*, switchable in the dashboard under *Security → Functions*): once a week the Pi downloads `latest.json` (version number + link) from the GitHub release. Nothing about your system is sent, no ID. GitHub counts these downloads, which gives the installation badge above (roughly: active installations per week)
- **Automatic updates** (installer asks): installs new versions only if signed with the project key and a few days old, replaces only existing program files, checks the services afterwards and rolls back on failure. Details: [docs/AUTOUPDATE.md](docs/AUTOUPDATE.md)
- **Swarm knowledge** (off until you agree, installer asks without a default): HoxPi installations anonymously exchange which datapoints answer and which fault numbers occurred, over public Nostr relays (outbound only, no server, no open port). You get hints from systems of the same build; nothing on your system is ever changed. Details: [docs/SCHWARM.md](docs/SCHWARM.md)
- Writing starts disabled except for a small, curated whitelist; every write is additionally validated (range, rate limit, cold-cache)
- The MCP server has no login of its own: if you enable `enable_write`, also set `write_clients` (and ideally `token`) — see *MCP access guard* above
- **Modbus-TCP has no login of its own**: limit port 502 to your Loxone Miniserver / HA host with `--allow-ip 127.0.0.1,192.0.2.20` or a file `modbus_allow_ip` next to `hoval_bridge.py` (one address or network per line). Rejected or disabled writes no longer change the value other clients read
- **Dashboard**: POSTs from a foreign page (`Origin`) and requests with a foreign `Host` header (DNS rebinding) are rejected; behind a reverse proxy with its own hostname add it to `HOXPI_ALLOWED_HOSTS` (comma separated). Every browser gets its own 2FA setup secret; TOTP codes cannot be reused and failed attempts are limited per client. The keepalive only ever writes 30-046 / 30-057 / 30-066 (0-31) and 03-032 (0-4)
- Found a vulnerability? Please report it privately via the repository's **Security** tab → *Report a vulnerability*, not in a public issue

## Credits & thanks

Protocol knowledge builds on the great reverse-engineering work of
[hpoeckl/hoval-exporter](https://github.com/hpoeckl/hoval-exporter) (MIT),
[zittix/Hoval-GW](https://github.com/zittix/Hoval-GW),
[chrishrb/hoval-gateway](https://github.com/chrishrb/hoval-gateway) (Apache-2.0) and
[parren/hoval-ultrasource-agent](https://github.com/parren/hoval-ultrasource-agent) (MIT).
No code was copied from these projects; HoxPi is an independent implementation.

Special thanks to:

- **Dr. Waag / MyHome-Control** — [myhome-control.de](https://www.myhome-control.de) — for generously sharing deep TopTronic-E parameter know-how. Well worth a look for Loxone-friendly hardware (CAN gateways, WLED controllers).
- **[nliaudat/esp_canbus](https://github.com/nliaudat/esp_canbus)** and everyone contributing to the shared, community-maintained [Hoval datapoint catalogue](https://github.com/newstedaut/hoval_datapoints).
- **[ivantichy/loxone-mcp-proxy](https://github.com/ivantichy/loxone-mcp-proxy)** for the Loxone MCP groundwork.
- **Dr. Andreas Schmitz (Akkudoktor)** and the [Akkudoktor-EOS](https://github.com/Akkudoktor-EOS/EOS) project (Apache-2.0) — the analysis page follows his idea of deriving a heat pump's map from measurements and handing it to a predictive planner, and exports it in the EOS profile format. No code was copied. Thank you!
- The whole **Hoval / Loxone / Home Assistant** community — and everyone who tests, reports and improves HoxPi. 🙏

## Development

How HoxPi is built (components, data flow, write safeguards, where to change what): [ARCHITECTURE.md](ARCHITECTURE.md). How to contribute and which checks CI runs: [CONTRIBUTING.md](CONTRIBUTING.md).

## Support

HoxPi is free and develops in my spare time. If it saves you the commercial gateway, consider [buying me a coffee ☕](https://buymeacoffee.com/quantumglitch) or [donating via PayPal](https://www.paypal.com/donate/?hosted_button_id=HWBBHDSVD3MCC) — it funds test hardware and keeps the project going.

## License

[MIT](LICENSE)

---

# HoxPi — offenes Gateway für Hoval® TopTronic® E (Deutsch)

**Raspberry Pi + USB-CAN-Adapter = Ersatz für den Hoval-Modbus-Gateway.**
HoxPi liest den CAN-Bus einer Hoval® TopTronic® E-Anlage (Wärmepumpe, Wohnraumlüftung, Puffermodul) passiv mit und stellt alle Datenpunkte als **Modbus-TCP (Port 502)** bereit — exakt wie der originale HovalConnect-Modbus-Gateway. Die offiziellen **Loxone-Hoval-Templates laufen 1:1**, Home Assistant bekommt eine fertige Konfiguration, optional gibt es einen **Grafana-Stack** für Langzeit-Diagramme. Komplett lokal, keine Cloud.

> **Hinweis:** Unabhängiges Open-Source-Projekt, **nicht mit der Hoval AG verbunden**. Hoval® und TopTronic® sind Marken der Hoval AG. Nutzung auf eigene Gefahr — es geht um deine Heizung.

## Funktionen

- **Modbus-TCP-Gateway-Emulation** — Registernummern exakt nach offizieller Hoval-Datenpunktliste, offizielle Loxone-Templates (Heating & Cooling, Ventilation, Energy Management) passen ohne Anpassung
- **Sicheres Schreiben**: standardmäßig read-only; Schreiben nur per Register-Whitelist **plus** Wertebereichsprüfung, Rate-Limit und Kalt-Cache-Schutz
- **Warm-Cache** (Neustart-Schutz): die Bridge sichert alle je vom CAN gelesenen Registerwerte minütlich und beim Stoppen nach `cache_last.json` und lädt sie beim Start als Vorbelegung (max. 48 h alt). Loxone/HA sehen nach einem Neustart der Bridge — auch bei stromloser Wärmepumpe — die letzten echten Werte statt 0 (ohne Warm-Cache lieferte z. B. 1477 Außentemperatur stundenlang 0,0 °C und löste in Loxone den Frostschutz aus). Geladene Werte gelten intern weiter als „kalt“: Schreiben ist erst erlaubt, wenn das Register vom CAN bestätigt wurde; der Fehlercode 1534 wird bewusst nicht gecacht (0 = „kein Wert“ bleibt sichtbar). Sichtbar gemacht: die Bridge schreibt alle 15 s `bridge_state.json` (geladene/noch unbestätigte Wörter), das Dashboard zeigt auf Start- und Live-Seite ein Banner, solange Werte noch aus dem Cache stammen, und der Exporter liefert `hoxpi_cache_stale`, `hoxpi_cache_loaded`, `hoxpi_can_registers_seen`, `hoxpi_bridge_uptime_seconds` (im Test 05.09.2026: 500 Wörter geladen, nach 45 s alle vom CAN bestätigt)
- **Web-Dashboard** (Port 80, DE/EN): Live-Werte in Klartext, alle Register mit Beschreibung (Maus-Tooltip), sortier- und durchsuchbare Registertabelle mit **Schreibfreigabe-Checkboxen**, Integrations-Anleitung, Netzwerk-/IP-Konfiguration
- **Home Assistant**: automatisch erzeugtes Modbus-Package (`hoxpi.yaml`-Download) + optional MQTT mit Auto-Discovery; inklusive **Stale-Alarm** (`binary_sensor.hoxpi_daten_veraltet`, device_class *problem*): geht auf EIN, wenn die Bridge seit `stale_min` Minuten nicht antwortet oder `can0` nichts mehr empfängt (Standard 10, einstellbar in `hoxpi-features.json` → `mqtt_ha.stale_min`); Attribute zeigen Alter und Grund; dazu `binary_sensor.hoxpi_kuehl_wartet` („Kühlen angefordert, Kältekreisregler wartet auf Kreis-Temperatur“: HK1 = 22 ∧ UKA-Ventil offen ∧ WEZ aus, Attribute Phase 0–3 / WP-Vorlauf / Rücklauf / Startregel) — der Exporter spiegelt das als `hoval_kuehl_phase` (0 keine, 1 wartet, 2 Bedingung erfüllt, 3 aktiv). Die Startregel folgt der Kühllogik des Kältekreisreglers: Freigabe, sobald **Rücklauf ≥ 19,0 °C und Vorlauf ≥ 18,0 °C 15 min ununterbrochen** gelten (Kühl-Sollwert auf 18,0 °C geklemmt + 1 K Band; das Dashboard zeigt den laufenden Timer aus Prometheus)
- **Grafana-Statistik** (optional, im Dashboard ein-/ausschaltbar): Exporter → Prometheus (400 Tage) → fertiges Grafana-Dashboard (27 Panels: Temperaturen, Leistung, COP, Smart Grid, Tagesenergie/-wärme je Betriebsart, Verdichter-Modulation vs. Leistungs-Sollwert, WP-Vorlauf/Rücklauf/Volumenstrom, Kältekreis (Lufteintritt, Sauggas, Heißgas, Überhitzung, Nieder- und Hochdruck, Verdichter-Istdrehzahl), WEZ-Status-Zeitleiste, Kühl-Phasen-Zeitleiste (angefordert / wartet auf Kreis-Temperatur / Startmarke erreicht / aktiv), aktiver Fehler im Klartext W/B/E:nn plus Störminuten je Code, Betriebsstunden und Verdichterstarts pro Tag, Lüftung, Bridge-Gesundheit: Warm-Cache stale/geladen, gesehene CAN-Register, Bridge-Laufzeit) — der Exporter (`:9101/metrics`) liefert zusätzlich die Verdichter-Ebene (fg=60), die in Hovals offizieller Modbus-Liste fehlt: Lebensdauer-Energiezähler (Heizen/Kühlen/WW), Betriebsstunden je Betriebsart, WP-Vorlauf/-Rücklauf, Pumpendrehzahl, Volumenstrom, WEZ-Status, Fehlercode und die Leistungs-Sollwerte je Betriebsart
- **Datenfrische je Register**: eine eigene Fast-Lane fragt die Live-Werte (Modulation, Leistung, Vor-/Rücklauf, Warmwasser, Status, Außentemperatur, Fehlercode, Volumenstrom) alle 5 s ab (`--fast-interval`, 0 = aus); die Bridge stempelt jede CAN-Bestätigung und meldet in `bridge_state.json` Register, die nie geantwortet haben (`never`) oder verstummt sind (`frozen`, Alter > 4x gemessener Poll-Durchlauf). Der Exporter liefert `hoxpi_reg_age_seconds{reg}`, `hoxpi_reg_never`, `hoxpi_reg_frozen`, `hoxpi_bridge_sweep_seconds{lane}`; das MCP-`get_status` hat einen Block `datenfrische` und warnt, statt einen eingefrorenen Wert als Messwert an die KI zu geben
- **Kühlen mit dem Original-Template**: die Grundeinstellung, die sonst der Hoval-Service macht, die 07-044-Begrenzung und die Falle Regelstrategie 3/4 stehen in [docs/COOLING.md](docs/COOLING.md)
- **SG-Ready / PV-Überschuss**: volle Unterstützung der Hoval-Smart-Grid-Offset-Register (Use Case 8 der Hoval-Modbus-Guideline)
- **KI-Schnittstelle (MCP)**: eingebauter [Model-Context-Protocol](https://modelcontextprotocol.io)-Server (`http://<pi-ip>:8808/mcp`) — KI-Assistenten wie Claude können die Anlage live inspizieren, Werte erklären, die Historie auswerten und Fehler eingrenzen. Einbindung in **Claude Desktop** per `mcp-remote` in der `claude_desktop_config.json` (braucht Node.js; der fertige Block steht auf der Dashboard-Seite *Integration* — Claudes gehostete „Custom Connectors" verlangen eine öffentliche https-Adresse, im Heimnetz ist die lokale Brücke der richtige Weg). Schreiben via MCP ist **standardmäßig aus** (`config.json: enable_write`) und verlangt immer eine explizite Bestätigung plus alle Bridge-Sicherungen; lehnt die Bridge ein Schreiben ab, meldet `write_register` das jetzt mit dem Grund aus dem Bridge-Protokoll statt nur „Wert hält nicht“
- **Hinter einem Reverse-Proxy**: `HOXPI_HTTP_BIND` / `HOXPI_HTTP_PORT` (Umgebung von `hoval-status.service`, Standard alle Schnittstellen / Port 80) verlegen das Dashboard z. B. auf `127.0.0.1:8080`; `/api/auth/check` antwortet 204, wenn angemeldet (oder Login aus), sonst Umleitung zur Anmeldung — nutzbar als `forward_auth`-Ziel (z. B. Caddy), um weitere lokale Dienste hinter den HoxPi-Login zu stellen
- **MCP-Zugangsschutz**: in `/etc/hoxpi/mcp.json` legt `allowed_clients` fest, wer überhaupt verbinden darf, `write_clients`, wer `write_register` / `set_whitelist` aufrufen darf (**Standard: nur 127.0.0.1**); ein optionales `token` macht `Authorization: Bearer <token>` zur Pflicht; Anfragen mit fremdem `Host`- oder `Origin`-Header (DNS-Rebinding über den Browser) werden abgewiesen. Beispiel: `{"enable_write": true, "allowed_clients": ["192.0.2.0/24", "127.0.0.1"], "write_clients": ["192.0.2.50"]}`
- **MCP hinter Reverse-Proxy oder Tunnel**: dann kommt jede Anfrage von 127.0.0.1, und das ist standardmaessig ein Schreib-Client. 127.0.0.1 aus `write_clients` nehmen und ein `token` setzen. Die Schreib-Whitelist laesst sich ueber MCP nicht mehr aendern (nur im Dashboard hinter der 2FA); `allow_whitelist_via_mcp: true` schaltet das bei Bedarf wieder ein.
- **Mehrere Wärmeerzeuger an einem Bus**: Antworten werden über den Absender-Knoten in der CAN-ID zugeordnet (UnitId & 0x1F), eine zweite Wärmepumpe (WEZ 2..16) überschreibt also nicht mehr die Register von WEZ 1; `registers.json` z. B. mit `tools/gen_registers.py <liste.xlsx> 1,2,520,143` erzeugen, die Bridge fragt die weiteren Geräte dann **nur lesend** ab (geschrieben wird nur auf WEZ 1 und die HomeVent). `--no-sender-filter` stellt das alte Verhalten her. Mit zwei Geräten noch nicht im Feld getestet
- **CAN-Stall-Wächter** (optional, `tools/can0_watchdog.py` + `systemd/can0-watchdog.service`): erkennt einen stummen USB-CAN-Adapter (60 s kein RX / 120 s kein TX), baut den Link neu auf (can0 neu, danach gs_usb neu binden), startet die Bridge neu und meldet `hoxpi/can0_watchdog/letzte_heilung` per MQTT; höchstens 6 Aktionen je 24 h; schreibt nie an die Wärmepumpe
- **Robuste Bridge**: fällt der CAN-Adapter weg (Link down, USB neu gebunden), öffnet die Bridge den Bus selbst wieder, statt still alte Werte zu liefern (`bus_reopens` in `bridge_state.json`); Datenpunkte, die an der eigenen Anlage nie antworten, werden nur jeden 10. Durchlauf gefragt (`--dead-skip`, 0 = immer), das verkürzt den vollen Durchlauf; 32-Bit-Register werden nie geschrieben. Weitere Module lassen sich mit `--poll-units 143` nur lesend abfragen (PS-Modul, GET-ID wie die Anlage selbst), `--wez-system-id` fragt einen zweiten Wärmeerzeuger mit der ID der Anlage (`0x1FE00802`) — beide IDs hat ein Nutzer an einer Anlage mit zwei Wärmepumpen verifiziert, beide Optionen sind standardmäßig aus
- **Bibliotheksversionen**: die Bridge läuft mit pymodbus 3.6 bis 3.12 (Debian 13 liefert 3.8.6; ab 3.13 ist der Datenspeicher umgebaut, die Bridge meldet das klar und startet nicht), der MCP-Server braucht die `mcp`-1.x-Reihe (`install.sh` legt `mcp<2` fest). Eine Testsammlung (`tests/`, `pytest`) deckt Frame-Dekodierung, Absenderfilter, alle Schreibsicherungen, den MCP-Zugangsschutz und einen Durchlauf mit virtuellem CAN-Bus und echtem Modbus-Server ab; sie läuft bei jedem Push

- **Relais-freier Original-Template-Betrieb**: Kanal-Exklusion (nur ein Sollwert-Register je Heizkreis) + Keepalive (Vorgabe AUS, im Dashboard einschalten) hält die Eingänge 30-046/057/066 = AUS → das **unveränderte** Hoval-Template steuert Heizen/Kühlen **kontaktlos**, ganz ohne Drahtbrücke oder Relais
- **Störungs-Wächter & Verdichter-Kurzzyklus-Alarm**: meldet Fehlercodes im Klartext (`W/B/E:nn` = Warnung/Blockierung/Verriegelung, dekodiert aus Register 1534), Hoch-/Niederdruck, Warmwasser-Ausfall und Kurztakten sofort an Home Assistant, Logdatei und optional Webhook; Schwellen und Webhook direkt im Dashboard einstellbar (Sicherheit → Störungs-Wächter → „Schwellen & Webhook“)
- **Selbstheilung nach Stromausfall**: ein Sollzustands-Wächter (`watch/hoval_sollzustand.py`, Cron */5) stellt die Grund-Betriebsart selbst wieder her, wenn der Regler in einem anderen Zustand zurückkommt (z. B. nach Stromausfall oder Servicebesuch) — **Vorgabe AUS**, wirkt nur auf die Register/Werte, die du selbst in `/etc/hoxpi/sollzustand.json` einträgst, Schreiben nur über die Bridge-Whitelist, Pause mit `sudo touch /etc/hoxpi/WARTUNG`; Status auf der Seite Sicherheit
- **Verlaufs-Graphen** (`/verlauf`, 24h/7d/30d) und Karte „Neu entdeckte Datenpunkte“ (Katalogabgleich) im Dashboard
- **Auswertung** (`/auswertung`): was Haus und Wärmepumpe wirklich tun, gerechnet aus den eigenen Messwerten — Haus-Kennlinie (W/K, Heizgrenze, Heizlast bei −10/−15 °C), das **gemessene Kennfeld der Wärmepumpe** (Arbeitszahl und Wärmeleistung je Außen-/Vorlauftemperatur) und Heizen/Warmwasser je Monat. Das Kennfeld lässt sich als Wärmepumpenprofil für [Akkudoktor-EOS](https://github.com/Akkudoktor-EOS/EOS) herunterladen
- **Remote-Konsole** (`/display`): Ansicht im Stil eines Wandbedienteils (Außen-/Raum-/Vorlauf-/Warmwassertemperatur, Lüftung, Status HK1) und ein durchsuchbarer Parameterkatalog, jeder Wert mit Alter; läuft nur lesend aus dem Bridge-Cache. Optionaler Panel-Dienst (`panel/hoxpi_panel.py`) meldet den Pi als zusätzliches Bedienteil am CAN-Bus an — er startet **trocken** (sendet nichts); Live-Betrieb, Schreiben (nur Raum-Sollwerte HK1 03-051/03-053/03-054, Code + 2FA, Rücklesen, Nachtsperre) und `0x44`-Abos sind einzeln aus, bis du sie in seiner `config.json` einschaltest. Siehe [docs/DISPLAY.md](docs/DISPLAY.md)
- **Automatisches Backup**: nächtliche, versionierte Sicherung aller Skripte & Configs
- **Funktions-Schalter** (Dashboard → *Sicherheit*): jede Zusatzfunktion einzeln ein-/ausschaltbar (inkl. jedem Keepalive-Eingang), hinter 2FA
- **Inbetriebnahme-Assistent** (`assistant/hoxpi_assistent.html`): geführtes, browserbasiertes Setup, erzeugt die passende `features.json` (Trockentest, schreibt nichts); live am Pi (`/assistent`) lädt er die bestehende Konfiguration und belegt alle Schritte vor, der Knopf „Übernehmen“ schreibt sie (2FA)

## Screenshots

Das Dashboard läuft direkt am Pi (Port 80) — ohne Cloud, Deutsch/Englisch umschaltbar:

| Startseite | Live-Werte |
|---|---|
| ![Start](docs/screenshots/start.jpg) | ![Live-Werte](docs/screenshots/live-werte.jpg) |

| Alle dekodierten Datenpunkte | Register & Schreibfreigaben |
|---|---|
| ![Alle Werte](docs/screenshots/alle-werte.jpg) | ![Register](docs/screenshots/register.jpg) |

| Integration Loxone / Home Assistant | Funktionen ein-/ausschalten & 2FA |
|---|---|
| ![Integration](docs/screenshots/integration.jpg) | ![Funktionen](docs/screenshots/funktionen.jpg) |

| Inbetriebnahme-Assistent (live am Pi) | |
|---|---|
| ![Assistent](docs/screenshots/assistent.jpg) | |

## Installation

> **ESP32 statt Pi?** [`esp32-gateway/`](esp32-gateway/README.md) enthält eine ESP-IDF-Portierung des Bridge-Kerns (CAN ↔ Modbus-TCP :502, gleiche Registerkarte, gleiche Schreibsicherungen) für PoE-Boards wie Olimex ESP32-EVB oder Waveshare ESP32-S3-POE-ETH. Protokollkern am Host gegen diese Bridge verifiziert (`test/`); noch nicht auf Hardware gelaufen.

Ausführliche Schritt-für-Schritt-Anleitung: **[INSTALL.md](INSTALL.md)**. Kurzform:

```bash
git clone <dieses Repo> && cd hoxpi
bash install.sh --dry-run    # optional: Trockenlauf, ändert nichts
sudo bash install.sh
```

**Bestehende Installation aktualisieren:** `cd hoxpi && git pull && sudo bash install.sh` – deine Einstellungen (alles in `/etc/hoxpi`) bleiben. Ab 1.3 bei der Frage nach automatischen Updates *ja* sagen, dann brauchst du das nicht mehr.

Der Installer fragt nach der **offiziellen Hoval-Datenpunktliste** (xlsx) von hoval.com — sie ist aus Urheberrechtsgründen **nicht** im Repo enthalten. Zwei Generatoren (`tools/`) erzeugen daraus lokal `registers.json` und `reg_texts.json` (Namen + Beschreibungen DE/EN).

> **Hinweis zu Listen-Versionen & Regler-Firmware:** Hoval erweitert die Datenpunktliste laufend (getestet bis **V2-11-12 / Rev. ≥2.38**, neu darin z. B. *Raumsolltemperatur Kühlbetrieb* und Kältekreis-Diagnose). HoxPi kommt mit jeder Listenversion klar — Datenpunkte, die deine Regler-Firmware nicht kennt, antworten am CAN einfach nie und bleiben leer. Das ist normal, kein Fehler. Faustregel: je neuer die TopTronic-E-Regler-Firmware, desto mehr der neuen Datenpunkte antworten.
>
> **Auto-Update:** `tools/update_datapoints.py --check|--apply [--restart]` laedt die aktuelle Liste, erzeugt bei Aenderung beide JSONs neu (mit Backup + Sanity-Check) und kann die Bridge neu starten. Optionaler Monats-Timer: `systemd/hoval-datapoints-update.{service,timer}` — so haelt sich die Registerkarte selbst aktuell, z. B. nachdem der Hoval-Service die Regler-Firmware aktualisiert hat.
>
> **Neue Datenpunkte teilen:** der Discovery-Scanner protokolliert jeden CAN-Datenpunkt, der auf ein GET antwortet. `tools/discovery_export.py --stats` zeigt, welche davon *nicht* in Hovals Liste stehen; mit einer kuratierten `tools/discovery_names.json` (Vorlage `discovery_names.example.json`, nur Eintraege mit `"verified": true`) erzeugt es eine commit-fertige CSV fuer [hoval_datapoints](https://github.com/newstedaut/hoval_datapoints)`/community_additions`. `--all-new` listet auch unbenannte Funde, als UNVERIFIED markiert.
>
> **Fehlerstruktur mitschneiden (dp 29042-29046):** Hovals "Aktiver Fehler 1-5" antworten mit einem 16-Byte-Datensatz, die Modbus-Liste bildet aber alle 9 Felder auf denselben Rohwert ab. `tools/fehler_catcher.py` (admin-Cron, rein lesend, kein sudo) prueft minuetlich 1534/1540/1565... und schneidet bei jeder Aenderung 45 s `candump` mit, setzt die Multiframe-Antworten zusammen und legt sie neben die Modbus-Werte (`~/fehler_catch/`). `--test` erzwingt einen Basis-Mitschnitt. Die Feldoffsets kommen aus dem ersten echten Ereignis.

## Sicherheit

- **Zwei-Faktor-Authentifizierung (TOTP)**: Auf der Dashboard-Seite *Sicherheit* lassen sich alle Schreibaktionen (Register-Freigaben, Netzwerk/IP, Statistik-Schalter) mit jeder Authenticator-App schützen (Google/Microsoft Authenticator, Aegis, 1Password …) — QR-Code scannen, fertig. Anmeldung hält 30 Tage pro Browser; Lesen bleibt frei. Vor dem Betrieb in geteilten Netzen dringend empfohlen
- Im **vertrauenswürdigen Heimnetz** betreiben; keine Cloud, keine Telemetrie — Daten deiner Anlage verlassen dein Netzwerk nie
- **Update-Hinweis** (der Installer fragt, Vorgabe *ja*, im Dashboard unter *Sicherheit → Funktionen* abschaltbar): einmal pro Woche lädt der Pi `latest.json` (Versionsnummer + Link) vom GitHub-Release. Es wird nichts über deine Anlage gesendet, keine Kennung. GitHub zählt diese Abrufe; daraus entsteht das Badge oben (ungefähr: aktive Installationen pro Woche)
- **Automatische Updates** (der Installer fragt): spielt neue Versionen nur ein, wenn sie mit dem Projektschlüssel unterschrieben und einige Tage alt sind, ersetzt nur vorhandene Programmdateien, prüft danach die Dienste und spielt bei einem Fehler alles zurück. Details: [docs/AUTOUPDATE.md](docs/AUTOUPDATE.md)
- **Schwarmwissen** (aus, bis du zustimmst; der Installer fragt ohne Vorgabe): HoxPi-Installationen tauschen anonym aus, welche Datenpunkte antworten und welche Störungsnummern auftraten, über öffentliche Nostr-Relays (nur ausgehend, kein Server, kein offener Port). Du bekommst Hinweise aus baugleichen Anlagen; an deiner Anlage wird dadurch nie etwas verstellt. Details: [docs/SCHWARM.md](docs/SCHWARM.md)
- Schreiben ist ab Werk auf eine kleine, geprüfte Whitelist beschränkt; jeder Write wird zusätzlich validiert
- Der MCP-Server hat keine eigene Anmeldung: wer `enable_write` einschaltet, setzt auch `write_clients` (und am besten `token`) — siehe *MCP-Zugangsschutz* oben
- **Modbus-TCP hat keine eigene Anmeldung**: Port 502 auf den Loxone-Miniserver / HA-Rechner begrenzen, mit `--allow-ip 127.0.0.1,192.0.2.20` oder einer Datei `modbus_allow_ip` neben `hoval_bridge.py` (eine Adresse oder ein Netz pro Zeile). Abgelehnte oder gesperrte Schreibbefehle verändern den Wert, den andere Clients lesen, nicht mehr
- **Dashboard**: POSTs von fremden Seiten (`Origin`) und Anfragen mit fremdem `Host`-Header (DNS-Rebinding) werden abgewiesen; hinter einem Reverse-Proxy mit eigenem Namen diesen in `HOXPI_ALLOWED_HOSTS` eintragen (kommagetrennt). Jeder Browser bekommt sein eigenes 2FA-Setup-Geheimnis; TOTP-Codes sind nicht wiederverwendbar, Fehlversuche je Client begrenzt. Der Keepalive schreibt nur noch 30-046 / 30-057 / 30-066 (0-31) und 03-032 (0-4)
- Sicherheitslücke gefunden? Bitte privat über den Reiter **Security** des Repos → *Report a vulnerability* melden, nicht in einem öffentlichen Issue

## Danksagung

Das Protokoll-Wissen baut auf der Reverse-Engineering-Arbeit von
[hpoeckl/hoval-exporter](https://github.com/hpoeckl/hoval-exporter) (MIT),
[zittix/Hoval-GW](https://github.com/zittix/Hoval-GW),
[chrishrb/hoval-gateway](https://github.com/chrishrb/hoval-gateway) (Apache-2.0) und
[parren/hoval-ultrasource-agent](https://github.com/parren/hoval-ultrasource-agent) (MIT) auf.
Es wurde kein Code übernommen — HoxPi ist eine eigenständige Implementierung.

Besonderer Dank an:

- **Dr. Waag / MyHome-Control** — [myhome-control.de](https://www.myhome-control.de) — für das großzügige Teilen von tiefem TopTronic-E-Parameterwissen. Ein Blick lohnt sich für Loxone-freundliche Hardware (CAN-Gateways, WLED-Controller).
- **[nliaudat/esp_canbus](https://github.com/nliaudat/esp_canbus)** und alle, die am gemeinsamen, community-gepflegten [Hoval-Datenpunkt-Katalog](https://github.com/newstedaut/hoval_datapoints) mitwirken.
- **[ivantichy/loxone-mcp-proxy](https://github.com/ivantichy/loxone-mcp-proxy)** für die Loxone-MCP-Grundlage.
- **Dr. Andreas Schmitz (Akkudoktor)** und das Projekt [Akkudoktor-EOS](https://github.com/Akkudoktor-EOS/EOS) (Apache-2.0) — die Auswertungsseite folgt seiner Idee, das Kennfeld einer Wärmepumpe aus Messdaten zu bilden und einer vorausschauenden Planung zu geben, und gibt es im EOS-Profilformat aus. Es wurde kein Code übernommen. Danke!
- Die gesamte **Hoval- / Loxone- / Home-Assistant-Community** — und alle, die HoxPi testen, Fehler melden und verbessern. 🙏

## Mitentwickeln

Aufbau von HoxPi (Bauteile, Datenfluss, Schutzregeln für Schreibzugriffe, wo man was ändert): [ARCHITECTURE.md](ARCHITECTURE.md). Mitarbeit und die Prüfungen der CI: [CONTRIBUTING.md](CONTRIBUTING.md).

## Unterstützen

HoxPi ist kostenlos und entsteht in meiner Freizeit. Wenn es dir den kommerziellen Gateway erspart: [Spendier mir einen Kaffee ☕](https://buymeacoffee.com/quantumglitch) oder [per PayPal](https://www.paypal.com/donate/?hosted_button_id=HWBBHDSVD3MCC) — das finanziert Test-Hardware und hält das Projekt am Leben.

## Lizenz

[MIT](LICENSE)
