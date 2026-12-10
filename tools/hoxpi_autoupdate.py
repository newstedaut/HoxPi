#!/usr/bin/env python3
"""HoxPi-Selbstupdate: spielt neue, vom Projekt unterschriebene Versionen von selbst ein.

Nur aktiv, wenn in /etc/hoxpi/features.json ausdruecklich  "auto_update": {"enabled": true}  steht
(der Installer fragt; im Dashboard unter Sicherheit -> Funktionen schaltbar). Laeuft als root
einmal am Tag per /etc/cron.d/hoxpi.

Sicherheitskette (jeder Schritt muss stimmen, sonst passiert nichts):
  1. latest.json vom GitHub-Release nennt die neueste Version (wie beim Update-Hinweis).
  2. Zum Release gehoert eine Signaturdatei hoxpi-<Version>.sig2.json. Sie ist mit dem
     Projektschluessel unterschrieben (BIP340/Schnorr). Der geheime Schluessel liegt NICHT bei
     GitHub: Wer nur das GitHub-Konto uebernimmt, kann keinen Code auf die Anlagen bringen.
  3. Das Paket hoxpi-<Version>.tar.gz muss in Groesse und SHA-256 zur Signaturdatei passen.
  4. Wartezeit: Eine Version wird erst eingespielt, wenn sie einige Tage alt ist (Vorgabe 3).
     Ein fehlerhaftes Release kann so zurueckgezogen werden, bevor es die meisten erreicht.
  5. Ersetzt werden nur Programmdateien, die es auf diesem Pi schon gibt (update-manifest.json
     im Paket). Einstellungen, Registerlisten und Dienste-Definitionen bleiben unberuehrt.
  6. Danach werden die betroffenen Dienste neu gestartet und geprueft. Laeuft einer nicht,
     werden alle Dateien zurueckgespielt und diese Version wird nicht noch einmal versucht.

Aufruf:  hoxpi_autoupdate.py            normaler Lauf (Cron, root)
         hoxpi_autoupdate.py --check    zeigt, was passieren wuerde (aendert nichts)
         hoxpi_autoupdate.py --status   letztes Ergebnis
"""
import hashlib

import os as _os, sys as _sys
_here = _os.path.dirname(_os.path.abspath(__file__))
_sys.path[:0] = [_here, _os.path.join(_here, "..", "common")]
import hoxpi_paths
P = hoxpi_paths.load()          # every HoxPi path in one place (common/hoxpi_paths.py, Issue #6)
HOXPI_HOME = P.HOME

import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request

HOME = HOXPI_HOME
BASE = "https://github.com/newstedaut/HoxPi/releases/"
PROJECT_PUB = "c20bff60d26ec6593b86928ecdf3c36e19b1c6d8dcafebd496f0e1599f2225f4"
WORK = "/var/lib/hoxpi-autoupdate"
DELAY_DAYS = 3
MAX_TAR = 30 * 1024 * 1024
RUN_LIMIT_S = 1200
VERSION_RE = re.compile(r"^\d{1,3}\.\d{1,3}(\.\d{1,3})?$")
SERVICE_RE = re.compile(r"^(hoval|hoxpi)-[a-z0-9-]{1,30}$")
SRC_RE = re.compile(r"^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+){0,4}$")
ALLOWED_DST = ("/opt/hoxpi/", "/usr/local/lib/hoxpi/", "{HOME}/")
# Installations in the standard layout (1.4+) read hoxpi-<v>.sig2.json. The old name
# hoxpi-<v>.sig.json is still published, signed "by hand only", so that installations from
# before 1.4 are told to run install.sh instead of getting half an update.
SIG_SUFFIX = ".sig2.json"


# --------------------------------------------------------------------------- BIP340 pruefen
_P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
_G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
      0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)


def _add(a, b):
    if a is None:
        return b
    if b is None:
        return a
    if a[0] == b[0] and a[1] != b[1]:
        return None
    if a == b:
        lam = 3 * a[0] * a[0] * pow(2 * a[1], -1, _P) % _P
    else:
        lam = (b[1] - a[1]) * pow(b[0] - a[0], -1, _P) % _P
    x = (lam * lam - a[0] - b[0]) % _P
    return x, (lam * (a[0] - x) - a[1]) % _P


def _mul(pt, n):
    r = None
    while n:
        if n & 1:
            r = _add(r, pt)
        pt = _add(pt, pt)
        n >>= 1
    return r


def schnorr_verify(msg, pubkey, sig):
    if len(msg) != 32 or len(pubkey) != 32 or len(sig) != 64:
        return False
    x = int.from_bytes(pubkey, "big")
    r = int.from_bytes(sig[:32], "big")
    s = int.from_bytes(sig[32:], "big")
    if x >= _P or r >= _P or s >= _N:
        return False
    y2 = (pow(x, 3, _P) + 7) % _P
    y = pow(y2, (_P + 1) // 4, _P)
    if pow(y, 2, _P) != y2:
        return False
    pt = (x, y if y % 2 == 0 else _P - y)
    t = hashlib.sha256(b"BIP0340/challenge").digest()
    e = int.from_bytes(hashlib.sha256(t + t + sig[:32] + pubkey + msg).digest(), "big") % _N
    rr = _add(_mul(_G, s), _mul(pt, _N - e))
    return rr is not None and rr[1] % 2 == 0 and rr[0] == r


def release_digest(version, sha256, size, created, auto):
    """Was unterschrieben wird: Version, Inhalt, Groesse, Zeitpunkt und ob es von selbst eingespielt werden darf."""
    return hashlib.sha256(("hoxpi-release-v1\n%s\n%s\n%d\n%d\n%d\n" % (version, sha256, size, created, 1 if auto else 0)).encode()).digest()


def check_sig(sig, version, now, pub=None):
    """Geprueftes Signaturblatt als dict, sonst ValueError mit Grund."""
    pub = PROJECT_PUB if pub is None else pub
    if not isinstance(sig, dict):
        raise ValueError("Signaturdatei unlesbar")
    v, sha, size, created, auto, s = (sig.get(k) for k in ("version", "sha256", "size", "created", "auto", "sig"))
    if v != version or not isinstance(v, str) or not VERSION_RE.match(v):
        raise ValueError("Signaturdatei gehoert zu einer anderen Version")
    if not (isinstance(sha, str) and re.match(r"^[0-9a-f]{64}$", sha) and isinstance(s, str) and re.match(r"^[0-9a-f]{128}$", s)):
        raise ValueError("Signaturdatei unvollstaendig")
    if type(size) is not int or not 0 < size <= MAX_TAR or type(created) is not int or type(auto) is not bool:
        raise ValueError("Signaturdatei unvollstaendig")
    if created > now + 86400:
        raise ValueError("Signatur aus der Zukunft")
    if not schnorr_verify(release_digest(v, sha, size, created, auto), bytes.fromhex(pub), bytes.fromhex(s)):
        raise ValueError("Unterschrift ungueltig")
    return {"version": v, "sha256": sha, "size": size, "created": created, "auto": auto}


# --------------------------------------------------------------------------- Hilfen
def vtuple(v):
    return tuple(int(x) for x in v.split("."))


def newer(a, b):
    try:
        ta, tb = vtuple(a), vtuple(b)
    except (ValueError, AttributeError):
        return False
    n = max(len(ta), len(tb))
    return ta + (0,) * (n - len(ta)) > tb + (0,) * (n - len(tb))


def fetch(url, cap):
    req = urllib.request.Request(url, headers={"User-Agent": "HoxPi-autoupdate"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read(cap + 1)
    if len(data) > cap:
        raise ValueError("Antwort zu gross")
    return data


def systemctl(*args):
    try:
        p = subprocess.run(["systemctl"] + list(args), capture_output=True, text=True, timeout=120)
        return p.returncode, p.stdout.strip()
    except Exception as e:
        return 1, type(e).__name__


def _load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def enabled(feats):
    try:
        return feats["auto_update"]["enabled"] is True
    except (KeyError, TypeError):
        return False


def delay_days(feats):
    try:
        d = feats["auto_update"].get("delay_days", DELAY_DAYS)
        return d if type(d) is int and 0 <= d <= 30 else DELAY_DAYS
    except (KeyError, TypeError, AttributeError):
        return DELAY_DAYS


def check_manifest(man, home):
    """Manifest aus dem Paket pruefen -> Liste (src, dst, restart). Auch ein unterschriebenes
    Paket darf nur in die drei HoxPi-Verzeichnisse schreiben."""
    if not isinstance(man, dict) or man.get("v") not in (1, 2) or not isinstance(man.get("files"), list) or len(man["files"]) > 200:
        raise ValueError("Manifest ungueltig")
    out = []
    for e in man["files"]:
        if not isinstance(e, dict):
            raise ValueError("Manifest ungueltig")
        src, dst, svc = e.get("src"), e.get("dst"), e.get("restart")
        if not (isinstance(src, str) and SRC_RE.match(src) and ".." not in src):
            raise ValueError("Manifest: Quelle ungueltig")
        if not (isinstance(dst, str) and dst.startswith(ALLOWED_DST) and ".." not in dst
                and re.match(r"^[A-Za-z0-9._/{}-]+$", dst) and not dst.endswith("/")):
            raise ValueError("Manifest: Ziel ungueltig")
        if svc is not None and not (isinstance(svc, str) and SERVICE_RE.match(svc)):
            raise ValueError("Manifest: Dienst ungueltig")
        out.append((src, dst.replace("{HOME}", home.rstrip("/")), svc))
    return out


def extract(data, dest):
    """Paket auspacken: nur normale Dateien und Ordner, nichts ausserhalb von dest."""
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
        members = tf.getmembers()
        if len(members) > 5000:
            raise ValueError("Paket hat zu viele Dateien")
        top = None
        for m in members:
            parts = m.name.split("/")
            if m.name.startswith("/") or ".." in parts or not (m.isfile() or m.isdir()):
                if m.type == tarfile.XGLTYPE:      # pax-Kopf von git archive
                    continue
                raise ValueError("Paket enthaelt unerlaubten Eintrag: " + m.name[:60])
            top = parts[0] if top is None else top
            if parts[0] != top:
                raise ValueError("Paket hat mehr als einen Hauptordner")
        for m in members:
            if m.isdir():
                os.makedirs(os.path.join(dest, m.name), exist_ok=True)
            elif m.isfile():
                p = os.path.join(dest, m.name)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with tf.extractfile(m) as src, open(p, "wb") as out:
                    shutil.copyfileobj(src, out)
    return os.path.join(dest, top)


def _same(a, b):
    try:
        with open(a, "rb") as fa, open(b, "rb") as fb:
            return fa.read() == fb.read()
    except OSError:
        return False


def _replace(src, dst):
    """Neue Datei mit Besitzer und Rechten der alten atomar einsetzen."""
    st = os.stat(dst)
    tmp = dst + ".hoxpi-neu"
    shutil.copyfile(src, tmp)
    os.chmod(tmp, st.st_mode & 0o7777)
    try:
        os.chown(tmp, st.st_uid, st.st_gid)
    except PermissionError:
        pass
    os.replace(tmp, dst)


def bridge_state_files(pp, bridge_py):
    """Wo die Bridge ihren Zustandsbericht schreibt: am Platz des Layouts (Standard-Layout:
    /var/lib/hoxpi) und - fuer Installationen von vor 1.4 - neben dem Programm."""
    out = []
    for f in (getattr(pp, "BRIDGE_STATE", None), os.path.join(os.path.dirname(bridge_py), "bridge_state.json")):
        if f and f not in out:
            out.append(f)
    return out


def healthy(services, bridge_state, since, systemctl=systemctl, sleep=time.sleep, now=time.time, wait=20, rounds=3):
    """Alle neu gestarteten Dienste muessen ueber mehrere Pruefungen hinweg laufen; die Bridge
    muss ausserdem wieder ihren Zustandsbericht schreiben (bridge_state: Datei oder Liste moeglicher Dateien)."""
    if isinstance(bridge_state, str):
        bridge_state = [bridge_state]
    for _ in range(rounds):
        sleep(wait)
        for s in services:
            if systemctl("is-active", s)[1] != "active":
                return False, "Dienst %s laeuft nicht" % s
    if bridge_state:
        for _ in range(12):
            for f in bridge_state:
                try:
                    if os.path.getmtime(f) >= since:
                        return True, ""
                except OSError:
                    pass
            sleep(15)
        return False, "Bridge schreibt keinen Zustandsbericht"
    return True, ""


# --------------------------------------------------------------------------- Ablauf
def run(now=None, home=None, root="", work=None, fetch=fetch, systemctl=systemctl, sleep=time.sleep,
        pub=None, dry=False, clock=time.time, before_apply=None):
    now = int(now or time.time())
    explicit_home = home is not None
    home = home or HOME
    work = work or WORK
    rhome = root + home if root else home
    # tests (and old callers) pass a home directory -> legacy file names below it
    pp = hoxpi_paths.load({"HOXPI_HOME": rhome}) if (explicit_home or root) else P
    f_status = pp.AUTOUPDATE_F
    feats = _load(pp.FEATURES) or {}
    old = _load(f_status)
    old = old if isinstance(old, dict) else {}
    res = {"enabled": True, "checked": now, "failed": old.get("failed", []), "last_update": old.get("last_update")}

    def done(state, **kw):
        res.update(state=state, **kw)
        if not dry:
            tmp = f_status + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(res, f)
            os.chmod(tmp, 0o644)
            os.replace(tmp, f_status)
        return res

    if not enabled(feats):
        if not dry:
            try:
                os.remove(f_status)
            except OSError:
                pass
        return {"enabled": False}
    try:
        with open(pp.VERSION_F, encoding="utf-8") as f:
            cur = f.read(32).strip()
    except OSError:
        cur = ""
    res["installed"] = cur
    if not VERSION_RE.match(cur):
        return done("keine_version", text="Installierte Version unbekannt - einmal install.sh ausfuehren")
    try:
        latest = str(json.loads(fetch(BASE + "latest/download/latest.json", 4096).decode("utf-8")).get("version", "")).lstrip("v")
        if not VERSION_RE.match(latest):
            raise ValueError("ungueltige Versionsangabe")
    except Exception as e:
        return done("offline", text="GitHub nicht erreichbar (%s)" % type(e).__name__)
    res["latest"] = latest
    if not newer(latest, cur):
        return done("aktuell")
    if latest in res["failed"]:
        return done("uebersprungen", text="Version %s ist hier schon einmal fehlgeschlagen - wartet auf die naechste" % latest)
    try:
        sig = check_sig(json.loads(fetch(BASE + "download/v%s/hoxpi-%s%s" % (latest, latest, SIG_SUFFIX), 4096).decode("utf-8")), latest, now, pub)
    except Exception as e:
        return done("nicht_signiert", text="Version %s hat kein gueltig unterschriebenes Paket (%s) - bitte von Hand aktualisieren" % (latest, str(e)[:60] or type(e).__name__))
    if not sig["auto"]:
        return done("nur_von_hand", text="Version %s braucht ein Update von Hand (git pull, sudo bash install.sh)" % latest)
    wait_until = sig["created"] + delay_days(feats) * 86400
    if now < wait_until:
        return done("wartezeit", wait_until=wait_until)
    try:
        data = fetch(BASE + "download/v%s/hoxpi-%s.tar.gz" % (latest, latest), sig["size"])
        if len(data) != sig["size"] or hashlib.sha256(data).hexdigest() != sig["sha256"]:
            raise ValueError("Paket passt nicht zur Signatur")
    except Exception as e:
        return done("paketfehler", text="Paket nicht ladbar oder veraendert (%s)" % (str(e)[:60] or type(e).__name__))

    os.makedirs(root + work, mode=0o700, exist_ok=True)
    tmpd = tempfile.mkdtemp(prefix="paket-", dir=root + work)
    try:
        try:
            top = extract(data, tmpd)
            plan_all = check_manifest(_load(os.path.join(top, "update-manifest.json")), home)
            with open(os.path.join(top, "VERSION"), encoding="utf-8") as f:
                if f.read(32).strip() != latest:
                    raise ValueError("VERSION im Paket passt nicht")
        except Exception as e:
            return done("paketfehler", text="Paket ungueltig (%s)" % (str(e)[:60] or type(e).__name__))
        plan = []
        for src, dst, svc in plan_all:
            s, d = os.path.join(top, src), root + dst
            if not os.path.isfile(s):
                return done("paketfehler", text="Im Paket fehlt " + src)
            if os.path.isfile(d) and not os.path.islink(d) and not _same(s, d):
                plan.append((s, d, svc))
        res["files"] = [d[len(root):] for _, d, _ in plan]
        vfile = pp.VERSION_F
        if dry:
            return done("wuerde_aktualisieren")
        # --- einspielen, mit Rueckweg ---
        if before_apply:
            before_apply()            # ab hier darf der Lauf nicht mehr von aussen abgebrochen werden
        rb = os.path.join(root + work, "rueckweg-" + latest)
        shutil.rmtree(rb, ignore_errors=True)
        os.makedirs(rb, mode=0o700)
        saved = []
        services = []
        t0 = clock()
        try:
            for i, (s, d, svc) in enumerate(plan):
                keep = os.path.join(rb, "%03d" % i)
                shutil.copy2(d, keep)
                saved.append((keep, d))
                _replace(s, d)
                if svc and svc not in services and systemctl("is-active", svc)[1] == "active":
                    services.append(svc)
            for svc in services:
                systemctl("restart", svc)
            t0 = clock()
            bridge_state = None
            for _, d, svc in plan:
                if svc == "hoval-bridge" and svc in services:
                    bridge_state = bridge_state_files(pp, d)
            ok, why = healthy(services, bridge_state, t0, systemctl, sleep, clock)
        except Exception as e:
            ok, why = False, "Fehler beim Einspielen: " + type(e).__name__
        if not ok:
            for keep, d in saved:
                try:
                    _replace(keep, d)
                except OSError:
                    pass
            for svc in services:
                systemctl("restart", svc)
            res["failed"] = (res["failed"] + [latest])[-20:]
            return done("zurueckgespielt", text="Version %s zurueckgespielt: %s" % (latest, why))
        _replace_or_write(vfile, latest)
        res["installed"] = latest
        res["last_update"] = {"version": latest, "from": cur, "ts": now, "restarted": services}
        return done("aktualisiert")
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)


def _replace_or_write(path, version):
    st = os.stat(path)
    tmp = path + ".hoxpi-neu"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(version + "\n")
    os.chmod(tmp, st.st_mode & 0o7777)
    try:
        os.chown(tmp, st.st_uid, st.st_gid)
    except PermissionError:
        pass
    os.replace(tmp, path)


def main(argv):
    if "--status" in argv:
        print(json.dumps(_load(P.AUTOUPDATE_F) or {"enabled": False}, indent=1))
        return 0
    dry = "--check" in argv
    if not dry:
        if os.geteuid() != 0:
            print("Bitte als root ausfuehren (sudo)")
            return 1
        try:
            import fcntl
            import signal
            os.makedirs(WORK, mode=0o700, exist_ok=True)
            lock = open(os.path.join(WORK, "lock"), "w")
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            signal.alarm(RUN_LIMIT_S)
        except OSError:
            print("Selbstupdate laeuft bereits")
            return 0
    cancel = None
    if not dry:
        import signal as _sig
        cancel = lambda: _sig.alarm(0)
    res = run(dry=dry, work=tempfile.mkdtemp(prefix="hoxpi-check-") if dry else None, before_apply=cancel)
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
