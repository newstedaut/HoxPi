# HoxPi architecture

*Kurzfassung auf Deutsch am Ende.*

This page explains what HoxPi consists of, how data flows, who is allowed to write to the heating system and where to change what.
It describes the code as it is today (release see `VERSION`). Planned restructuring is tracked in issue #14 and listed at the end.

## 1. The big picture

```
 Hoval TopTronic E  ──CAN bus 50 kbit/s──  USB-CAN adapter ── can0 (SocketCAN, can0.service)
                                                   │
                         ┌─────────────────────────┴──────────────────────────┐
                         │                                                    │
                hoval-bridge (bridge/)                           hoxpi-panel (panel/)  optional,
        CAN ⇄ Modbus TCP :502, Modbus write gate                 DRY by default: second operating
                         │                                       panel on the bus for /display
     Modbus TCP 127.0.0.1:502 (FC3 read, FC6 write)
   ┌──────────┬──────────┬───────────┬─────────────┬───────────────┬──────────────┐
exporter    mqtt        mcp        dashboard      watch/           external Modbus
(Prometheus)(Home       (AI, :8808)(web UI, :80)  keepalive        clients (Loxone, HA),
            Assistant)                            (cron jobs)      only from allowed IPs
```

**Rule of thumb:** only two programs talk to the CAN bus – the **bridge** and the optional **panel daemon**.
Modbus clients use the bridge and its write checks. The panel daemon uses CAN directly and applies its own write safeguards.

## 2. Components

| Folder | Runs as | What it does |
|---|---|---|
| `bridge/` | `hoval-bridge.service` | Polls the TopTronic E over CAN, decodes the answers and serves them as Modbus holding registers in the layout of the official Hoval TTE-GW register map (`registers.json`), so the official Loxone templates work unchanged. Handles writes (FC6) after checking whitelist, value range, rate limit and cold cache. Keeps a warm cache and a state file for the other components. |
| `exporter/` | `hoval-exporter.service` | Reads selected registers from the bridge and exposes them as Prometheus metrics (history, Grafana). |
| `mqtt/` | `hoval-mqtt.service` | Publishes selected registers to MQTT with Home Assistant auto-discovery; whitelisted registers also get control entities, which write through the bridge. |
| `mcp/` | `hoxpi-mcp.service` | MCP server (port 8808) so AI assistants can read values, history and descriptions. Writing is off by default and, when enabled, still goes through the bridge checks. |
| `dashboard/` | `hoval-status.service` | Web interface (port 80): live values, history (`verlauf_module.py`), wall-panel page `/display` (`display_module.py`), security and feature switches. |
| `panel/` | `hoxpi-panel.service` | Optional: registers the Pi as an additional operating panel on the CAN bus to feed `/display`. Dry by default (sends nothing), collision guard, night lock. |
| `watch/` | cron (`/etc/cron.d/hoxpi`) | `hoval_watch.py`: fault and short-cycling alerts (log, MQTT, webhook). `hoval_sollzustand.py`: restores a configured basic operating mode after a power cut – off on a new installation. |
| `keepalive/` | cron | Rewrites volatile datapoints needed to run the Hoval Loxone template without relays – off on a new installation. |
| `backup/` | cron 03:17 | Nightly configuration backup (settings, keys, units, cron), 14 archives. |
| `tools/` | various | Register table generators (`gen_registers.py`, `gen_reg_texts.py`), datapoint updates, can0 watchdog, update check and self-update, release signing, optional anonymous "swarm" knowledge exchange, ESP32 helpers. |
| `common/` | library | `hoxpi_paths.py`: the only place where file paths are defined. |
| `systemd/`, `prometheus/`, `grafana/`, `avahi/` | config | Service units and configuration installed by `install.sh`. |
| `assistant/` | static page | Commissioning assistant. |
| `esp32-gateway/` | separate firmware | Alternative gateway on an ESP32 (C, ESP-IDF). Not part of the Pi installation. |
| `docs/` | documentation | Topic pages (display, cooling, auto-update, swarm) and screenshots. |
| `wissen/` | documentation | Observations and analyses from a real installation (German). Not code. |
| `tests/` | CI | pytest suite and `ci/check_install.sh` for the install test. |
| `display/` | **not installed** | Development scripts from earlier versions of `/display`. Not used by `install.sh`, not tested, will be cleaned up (see section 6). The shipped page is `dashboard/display_module.py`. |

## 3. Who may write to the heating system

HoxPi currently has two write paths: Modbus through the bridge, and direct CAN through the optional panel daemon.

1. **Bridge (`bridge/hoval_bridge.py`, `on_write`)** – every Modbus write passes the **whitelist** (`/etc/hoxpi/whitelist.json`; if the file is broken (invalid JSON), all writes are blocked; if it does not exist, the built-in default list `WRITE_WHITELIST` applies), the value range, a rate limit and the cold-cache check (no writes right after start before the bus has answered).
2. **Modbus client filter** – addresses given with `--allow-ip` or in `/etc/hoxpi/modbus_allow_ip` limit who may connect to port 502.
3. **Callers** (mqtt, mcp, watch, keepalive, sollzustand) write only through the bridge. MCP writing is additionally off by default and limited to `write_clients`.
4. **Panel daemon** – sends nothing in its default dry mode. When enabled for live operation, it writes directly to CAN, not through Modbus. Its own safeguards include a fixed allowlist of three HK1 room setpoints, a code check, a night lock, read-back verification and an audit log. See the header of `panel/hoxpi_panel.py`.

The automatic writers – keepalive, setpoint guard, MCP writing and the panel daemon – are **off on a fresh installation** and have to be switched on deliberately (dashboard: Security → Features, or their config file).

## 4. Files on the Pi

All paths come from `common/hoxpi_paths.py` – never hard-code a path.

| Path | Content |
|---|---|
| `/opt/hoxpi` | program files (root) |
| `/etc/hoxpi` | settings: `features.json`, `whitelist.json`, `sollzustand.json`, `mcp.json`, `panel.json`, `watch.json`, `auth.json`, `modbus_allow_ip` |
| `/var/lib/hoxpi` | state: `registers.json`, `reg_texts.json`, `bridge_state.json`, `cache_last.json`, `panel/`, `discovery/` |
| `/var/log/hoxpi` | logs |
| `/var/backups/hoxpi` | configuration backups |
| `/etc/cron.d/hoxpi` | cron jobs (user `hoxpi`, backup as root) |

## 5. Where do I change …

| I want to … | Look at |
|---|---|
| support a new value / register | `tools/gen_registers.py` (built from the official datapoint list), then the consumer (`exporter/`, `mqtt/`, `dashboard/`) |
| change how values are decoded | `bridge/hoval_bridge.py`: `decode_value`, `to_registers` |
| change write protection | For Modbus: `bridge/hoval_bridge.py` (`current_whitelist`, `RegMap.writable`, `Bridge.on_write`); tests in `tests/test_bridge.py`, `tests/test_mcp_guard.py`. For the direct-CAN panel: `panel/hoxpi_panel.py`. |
| add a dashboard page | `dashboard/hoval_status.py` (routing), own module like `verlauf_module.py` |
| add a file or setting | `common/hoxpi_paths.py`, `install.sh`, `update-manifest.json` |

## 6. Planned restructuring (issue #14)

One pull request per step, no behaviour change, CI green before merge:

1. Extract `WriteGuard` and `ClientIpFilter` into separate, tested classes. The shared guard is intended to let the bridge and panel reuse write validation while retaining their separate CAN connections and existing safeguards.
2. Value ↔ register conversion as its own module.
3. Domain logic (frozen detection, warm cache, polling) as its own layer.
4. `hoxpi_can`: CAN protocol and response matching without sockets/globals (last – highest risk).
5. `hoval_bridge.py` = command line + wiring only; read-only debug CLI.
6. Then the other large files (`dashboard/hoval_status.py`), duplicates and the `display/` leftovers.

### Possible future direction

The bridge, panel and setpoint guard could eventually run on separate devices behind a common interface. This is not part of the current roadmap.

---

## Kurzfassung (Deutsch)

Die **Bridge** verbindet den CAN-Bus mit Modbus TCP. Sie prüft alle Modbus-Schreibzugriffe anhand von Whitelist, Wertebereich, Rate-Limit und Kalt-Cache-Sperre.
Das optionale **Bedienteil** (`panel/`) ist standardmäßig stumm. Im Live-Betrieb schreibt es direkt auf den CAN-Bus und hat eigene Schutzregeln.
Die automatischen Schreibfunktionen (Keepalive, Sollzustand, MCP-Schreiben, Bedienteil) sind nach einer Neuinstallation deaktiviert. Pfade stehen nur in
`common/hoxpi_paths.py`. Der Ordner `display/` wird nicht installiert (Altbestand). Der geplante Umbau steht in Abschnitt 6.
