#!/usr/bin/env python3
"""HoxPi-Update-Hinweis: fragt einmal pro Woche bei GitHub, ob es eine neuere Version gibt.

Abgerufen wird nur die kleine Datei latest.json des neuesten Releases
(https://github.com/newstedaut/HoxPi/releases/latest/download/latest.json).
Uebertragen wird dabei nichts ueber die Anlage: keine Kennung, keine Messwerte,
keine Konfiguration. GitHub sieht nur einen Download, wie bei jedem git pull.
GitHub zaehlt diese Downloads; daraus ergibt sich die Zahl aktiver Installationen
im README. Es wird nichts heruntergeladen oder ausgefuehrt ausser dieser Datei.

Abschalten: Dashboard -> Sicherheit -> Funktionen -> "Update-Hinweis" oder in
/etc/hoxpi/features.json  "update_check": {"enabled": false}.

Aufruf (Cron, einmal pro Woche):  python3 hoxpi_update_check.py
Ergebnis: /var/lib/hoxpi/update.json (liest das Dashboard)
"""
import json, os, re, sys, time, urllib.request

import os as _os, sys as _sys
_here = _os.path.dirname(_os.path.abspath(__file__))
_sys.path[:0] = [_here, _os.path.join(_here, "..", "common")]
import hoxpi_paths
P = hoxpi_paths.load()          # every HoxPi path in one place (common/hoxpi_paths.py, Issue #6)
HOXPI_HOME = P.HOME


URL = "https://github.com/newstedaut/HoxPi/releases/latest/download/latest.json"
URL_PREFIX = "https://github.com/newstedaut/HoxPi/"
FEATURES = P.FEATURES
VERSION_FILE = P.VERSION_F
OUT = P.UPDATE_F
VERSION_RE = re.compile(r"^\d{1,3}\.\d{1,3}(\.\d{1,3})?$")


def enabled(path=None):
    """Standard: an. Nur ein ausdrueckliches "enabled": false schaltet ab."""
    path = path or FEATURES
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f).get("update_check", {}).get("enabled", True) is not False
    except (OSError, ValueError, AttributeError):
        return True


def installed(path=None):
    path = path or VERSION_FILE
    try:
        v = open(path, encoding="utf-8").read().strip().lstrip("v")
        return v if VERSION_RE.match(v) else None
    except OSError:
        return None


def vtuple(v):
    return tuple(int(x) for x in v.split("."))


def newer(latest, current):
    if not current:
        return False          # unbekannte eigene Version: keinen falschen Hinweis zeigen
    a, b = vtuple(latest), vtuple(current)
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def fetch(url=URL, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "HoxPi-update-check"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(4097)
    if len(raw) > 4096:
        raise ValueError("latest.json zu gross")
    d = json.loads(raw.decode("utf-8"))
    v = str(d.get("version", "")).lstrip("v")
    if not VERSION_RE.match(v):
        raise ValueError("ungueltige Versionsangabe")
    link = str(d.get("url", ""))
    if not link.startswith(URL_PREFIX):
        link = URL_PREFIX + "releases/latest"
    return v, link


def check(fetcher=fetch, now=None):
    if not enabled():
        return {"enabled": False}
    cur = installed()
    res = {"enabled": True, "checked": int(now or time.time()), "installed": cur}
    try:
        latest, link = fetcher()
        res.update(latest=latest, url=link, update_available=newer(latest, cur))
    except Exception as e:     # offline, GitHub nicht erreichbar ...: nur vermerken
        res.update(error=type(e).__name__)
    return res


def main():
    res = check()
    if not res.get("enabled"):
        try:
            os.remove(OUT)
        except OSError:
            pass
        print("Update-Hinweis ist abgeschaltet")
        return 0
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(res, f)
    os.replace(tmp, OUT)
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
