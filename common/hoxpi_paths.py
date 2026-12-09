#!/usr/bin/env python3
"""One place for every path HoxPi uses (Issue #6).

Standard layout (Filesystem Hierarchy Standard), written by install.sh:
  /opt/hoxpi         program files (read-only at run time)
  /etc/hoxpi         configuration
  /var/lib/hoxpi     state, caches, generated register tables
  /var/log/hoxpi     logs
  /var/backups/hoxpi nightly backups

Which layout applies:
  1. $HOXPI_HOME set                      -> legacy layout below that directory
  2. /etc/default/hoxpi has HOXPI_LAYOUT=fhs -> standard layout
  3. /etc/default/hoxpi has HOXPI_HOME=...   -> legacy layout (install older than 1.4)
  4. /etc/hoxpi exists                    -> standard layout
  5. otherwise                            -> legacy layout below /home/admin
$HOXPI_ROOT prefixes the standard layout (tests, images): $HOXPI_ROOT/etc/hoxpi, ...

The legacy layout (everything below one home directory, program files reached through
<home>/hoval-bridge) is kept so that an installation from before 1.4 keeps running until
`sudo bash install.sh` has moved it.
"""
import os

_DEFAULTS = "/etc/default/hoxpi"


def _read_defaults(path=_DEFAULTS):
    out = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    out[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    return out


def resolve(environ=None, defaults=None, etc_exists=None):
    """Return ("fhs", root) or ("legacy", home)."""
    env = os.environ if environ is None else environ
    root = (env.get("HOXPI_ROOT") or "").rstrip("/")
    home = (env.get("HOXPI_HOME") or "").strip().rstrip("/")
    if home:
        return "legacy", home
    if root:
        return "fhs", root
    d = _read_defaults() if defaults is None else defaults
    if d.get("HOXPI_LAYOUT", "").lower() == "fhs":
        return "fhs", ""
    if d.get("HOXPI_HOME"):
        return "legacy", d["HOXPI_HOME"].rstrip("/")
    if os.path.isdir("/etc/hoxpi") if etc_exists is None else etc_exists:
        return "fhs", ""
    return "legacy", "/home/admin"


def layout(kind, base):
    """All paths for one layout as a dict (also used by install.sh for the migration)."""
    j = os.path.join
    if kind == "fhs":
        code, etc = base + "/opt/hoxpi", base + "/etc/hoxpi"
        state, log = base + "/var/lib/hoxpi", base + "/var/log/hoxpi"
        return {
            "LAYOUT": "fhs", "HOME": state,
            "CODE": code, "ETC": etc, "STATE": state, "LOG": log,
            "BACKUP_DIR": base + "/var/backups/hoxpi",
            "VERSION_F": j(code, "VERSION"), "ASSISTENT_HTML": j(code, "hoxpi_assistent.html"),
            "FEATURES": j(etc, "features.json"), "SOLL_CFG": j(etc, "sollzustand.json"),
            "WHITELIST": j(etc, "whitelist.json"), "AUTH": j(etc, "auth.json"),
            "LABELS": j(etc, "labels.json"), "WATCH_CFG": j(etc, "watch.json"),
            "MCP_CFG": j(etc, "mcp.json"), "PANEL_CFG": j(etc, "panel.json"),
            "MODBUS_ALLOW": j(etc, "modbus_allow_ip"), "WARTUNG": j(etc, "WARTUNG"),
            "REGISTERS": j(state, "registers.json"), "REG_TEXTS": j(state, "reg_texts.json"),
            "DATAPOINTS_VERSION": j(state, "datapoints_version.json"),
            "BRIDGE_STATE": j(state, "bridge_state.json"), "BRIDGE_CACHE": j(state, "cache_last.json"),
            "PANEL_DIR": j(state, "panel"), "WATCH_DIR": j(state, "watch"),
            "WATCH_STATE": j(state, "watch", "state.json"),
            "SOLL_STATE": j(state, "sollzustand_state.json"),
            "UPDATE_F": j(state, "update.json"), "AUTOUPDATE_F": j(state, "autoupdate.json"),
            "SCHWARM_F": j(state, "schwarm.json"), "SCHWARM_KEY": j(state, "schwarm.key"),
            "SCHWARM_LOCK": j(state, "schwarm.lock"),
            "DISCOVERY_FOUND": j(state, "discovery", "discovery_found.json"),
            "ALERTS_LOG": j(log, "alerts.log"), "SOLL_LOG": j(log, "sollzustand.log"),
            "KEEPALIVE_LOG": j(log, "keepalive.log"),
            "PANEL_LOG": j(log, "panel.log"), "PANEL_AUDIT_LOG": j(log, "panel_audit_writes.log"),
        }
    h = base
    b = j(h, "hoval-bridge")
    return {
        "LAYOUT": "legacy", "HOME": h,
        "CODE": b, "ETC": h, "STATE": h, "LOG": h,
        "BACKUP_DIR": j(h, "hoxpi-backups"),
        "VERSION_F": j(h, "hoxpi-version"), "ASSISTENT_HTML": j(b, "hoxpi_assistent.html"),
        "FEATURES": j(h, "hoxpi-features.json"), "SOLL_CFG": j(h, "hoxpi-sollzustand.json"),
        "WHITELIST": j(b, "whitelist.json"), "AUTH": j(b, "auth.json"),
        "LABELS": j(b, "labels.json"), "WATCH_CFG": j(h, "hoval-watch", "config.json"),
        "MCP_CFG": j(h, "hoxpi-mcp", "config.json"), "PANEL_CFG": j(h, "hoxpi_panel", "config.json"),
        "MODBUS_ALLOW": j(b, "modbus_allow_ip"), "WARTUNG": j(h, "WARTUNG"),
        "REGISTERS": j(b, "registers.json"), "REG_TEXTS": j(b, "reg_texts.json"),
        "DATAPOINTS_VERSION": j(b, "datapoints_version.json"),
        "BRIDGE_STATE": j(b, "bridge_state.json"), "BRIDGE_CACHE": j(b, "cache_last.json"),
        "PANEL_DIR": j(h, "hoxpi_panel"), "WATCH_DIR": j(h, "hoval-watch"),
        "WATCH_STATE": j(h, "hoval-watch", "state.json"),
        "SOLL_STATE": j(h, ".sollzustand_state.json"),
        "UPDATE_F": j(h, "hoxpi-update.json"), "AUTOUPDATE_F": j(h, "hoxpi-autoupdate.json"),
        "SCHWARM_F": j(h, "hoxpi-schwarm.json"), "SCHWARM_KEY": j(h, "hoxpi-schwarm.key"),
        "SCHWARM_LOCK": j(h, ".hoxpi-schwarm.lock"),
        "DISCOVERY_FOUND": j(h, "discovery_data", "discovery_found.json"),
        "ALERTS_LOG": j(h, "hoval-watch", "alerts.log"), "SOLL_LOG": j(h, "sollzustand.log"),
        "KEEPALIVE_LOG": "/tmp/keepalive.log",
        "PANEL_LOG": j(h, "hoxpi_panel", "panel.log"),
        "PANEL_AUDIT_LOG": j(h, "hoxpi_panel", "audit_writes.log"),
    }


def load(environ=None):
    """Paths for the current environment as a namespace: P = hoxpi_paths.load(); P.FEATURES ..."""
    import types
    kind, base = resolve(environ)
    return types.SimpleNamespace(LEGACY=(kind == "legacy"), **layout(kind, base))


_L = layout(*resolve())


if __name__ == "__main__":          # `python3 hoxpi_paths.py [NAME]` - used by shell scripts
    import sys
    if len(sys.argv) > 1:
        print(_L[sys.argv[1]])
    else:
        for k in sorted(_L):
            print("%s=%s" % (k, _L[k]))
