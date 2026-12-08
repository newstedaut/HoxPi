#!/usr/bin/env python3
"""HoxPi-Schwarmwissen: HoxPi-Installationen tauschen anonym Strukturwissen aus.

Nur aktiv, wenn in hoxpi-features.json ausdruecklich  "schwarm": {"enabled": true}  steht
(der Installer fragt ohne Vorgabe; im Dashboard unter Sicherheit -> Funktionen schaltbar).

Was passiert (einmal am Tag per Cron, nur ausgehende Verbindungen, kein offener Port):
  1. Der Pi baut ein kleines Wissenspaket: welche Datenpunkte (Unit, fg-fn-dp) an dieser
     Anlage antworten und welche nie, dazu die Nummern der Stoerungen der letzten 90 Tage.
     KEINE Messwerte, keine Zeitpunkte, keine IP, keine Seriennummer, kein Standort,
     keine Namen.   Ansehen:  hoxpi_schwarm.py --show
  2. Er unterschreibt es mit einem zufaelligen Schluessel (sagt nichts ueber den Besitzer)
     und legt es auf mehreren oeffentlichen Nostr-Relays ab (offenes, dezentrales Netz;
     es gibt keinen HoxPi-Server). Hoechstens einmal pro Woche neu, wenn sich nichts aendert.
  3. Er liest die Pakete der anderen, prueft jede Unterschrift und zaehlt aus. Verglichen
     wird nur mit Anlagen gleicher Bauart (mind. 80 % dieselben Datenpunkte). Eine Aussage
     gilt erst, wenn mindestens 3 unabhaengige Installationen sie melden.
  4. Ergebnis: hoxpi-schwarm.json (Hinweise fuers Dashboard). Der Schwarm aendert NUR
     Anzeige und Hinweise. Es wird nie etwas an der Anlage geschrieben.

Abschalten: Der Pi zieht sein Paket zurueck (Loeschbitte an die Relays), loescht Schluessel
und Ergebnisdatei. Pakete tragen ausserdem ein Ablaufdatum (90 Tage).

Nur Python-Standardbibliothek: BIP340-Schnorr-Signatur, WebSocket-Client und Nostr-Protokoll
(NIP-01, NIP-09, NIP-40, NIP-78) sind hier selbst enthalten, damit nichts von fremden
Paketen abhaengt.

Aufruf:  hoxpi_schwarm.py            normaler Lauf (Cron)
         hoxpi_schwarm.py --show     zeigt das Paket, das gesendet wuerde (ohne Netz)
         hoxpi_schwarm.py --status   zeigt das letzte Ergebnis
Betreuer: --new-project-key DATEI | --publish-relays RELAYS.json SCHLUESSELDATEI
"""
import base64

def _hoxpi_home():
    """Install directory of HoxPi: $HOXPI_HOME, else HOXPI_HOME= in /etc/default/hoxpi
    (written by install.sh), else /home/admin (old default, unchanged for existing installs)."""
    import os as _o
    h = _o.environ.get("HOXPI_HOME", "").strip()
    if not h:
        try:
            with open("/etc/default/hoxpi", encoding="utf-8") as _f:
                for _l in _f:
                    if _l.startswith("HOXPI_HOME="):
                        h = _l.split("=", 1)[1].strip().strip('"').strip("'")
                        break
        except OSError:
            pass
    return (h or "/home/admin").rstrip("/")


HOXPI_HOME = _hoxpi_home()

import hashlib
import json
import os
import re
import secrets
import socket
import ssl
import struct
import sys
import time

HOME = HOXPI_HOME
BRIDGE_DIR = os.environ.get("HOXPI_BRIDGE_DIR", os.path.join(HOME, "hoval-bridge"))

KIND = 30078                              # NIP-78: anwendungseigene Daten, ersetzbar je Schluessel
D_PACKET = "hoxpi-schwarm-v1"             # Wissenspaket einer Installation
D_RELAYS = "hoxpi-schwarm-relays-v1"      # Relay-Liste, unterschrieben vom Projektschluessel
# Oeffentlicher Projektschluessel: nur damit unterschriebene Relay-Listen werden uebernommen.
PROJECT_PUB = "c20bff60d26ec6593b86928ecdf3c36e19b1c6d8dcafebd496f0e1599f2225f4"
# Am 03.12.2026 von einem HoxPi aus geprueft: nehmen das Paket an, liefern es aus, befolgen die Loeschbitte.
# Verschiedene Betreiber. Reihenfolge = Treffpunkt-Reihenfolge (siehe relay_candidates).
DEFAULT_RELAYS = [
    "wss://relay.damus.io",
    "wss://nos.lol",
    "wss://relay.primal.net",
    "wss://nostr.mom",
    "wss://offchain.pub",
    "wss://relay.snort.social",
    "wss://nostr.oxtr.dev",
    "wss://relay.nostr.net",
    "wss://nostr.bitcoiner.social",
    "wss://purplerelay.com",
]
MIN_PEERS = 3                             # so viele unabhaengige Installationen braucht eine Aussage
SIMILAR = 0.8                             # "gleiche Bauart": so gross muss die Ueberdeckung der antwortenden Datenpunkte sein
FAULT_DAYS = 90
PUB_TARGET = 5                            # auf so vielen Relays ablegen
READ_TARGET = 3                           # von so vielen Relays lesen
REPUBLISH_S = 6 * 86400
EXPIRE_S = 90 * 86400
MIN_UPTIME_S = 6 * 3600                   # erst dann ist "antwortet nie" belastbar
MAX_STATE_AGE_S = 900
MAX_CONTENT = 32768                       # ein echtes Paket hat rund 8 KB
MAX_MSG = 131072
MAX_RELAY_BYTES = 12 * 1024 * 1024        # so viel nimmt der Pi je Relay und Lauf hoechstens an
RUN_LIMIT_S = 900                         # danach beendet sich der Lauf selbst, egal was haengt
RELAY_BUDGET_S = 45
# nur Namen (keine IP-Adressen), nur verschluesselt
RELAY_RE = re.compile(r"^wss://(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}"
                      r"(?::\d{2,5})?(?:/[A-Za-z0-9._~/-]{0,60})?$")
DP_RE = re.compile(r"^\d{1,3}-\d{1,3}-\d{1,5}$")
UNIT_RE = re.compile(r"^\d{1,5}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX128 = re.compile(r"^[0-9a-f]{128}$")
VERSION_RE = re.compile(r"^\d{1,3}\.\d{1,3}(\.\d{1,3})?$")


# --------------------------------------------------------------------------- BIP340 (secp256k1)
_P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
_G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
      0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)


def _tagged(tag, msg):
    t = hashlib.sha256(tag.encode()).digest()
    return hashlib.sha256(t + t + msg).digest()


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


def _lift_x(x):
    if x >= _P:
        return None
    y2 = (pow(x, 3, _P) + 7) % _P
    y = pow(y2, (_P + 1) // 4, _P)
    if pow(y, 2, _P) != y2:
        return None
    return x, (y if y % 2 == 0 else _P - y)


def pubkey_gen(seckey):
    d = int.from_bytes(seckey, "big")
    if not 1 <= d <= _N - 1:
        raise ValueError("ungueltiger Schluessel")
    return _mul(_G, d)[0].to_bytes(32, "big")


def schnorr_sign(msg, seckey, aux):
    d0 = int.from_bytes(seckey, "big")
    if not 1 <= d0 <= _N - 1:
        raise ValueError("ungueltiger Schluessel")
    pt = _mul(_G, d0)
    d = d0 if pt[1] % 2 == 0 else _N - d0
    px = pt[0].to_bytes(32, "big")
    t = bytes(a ^ b for a, b in zip(d.to_bytes(32, "big"), _tagged("BIP0340/aux", aux)))
    k0 = int.from_bytes(_tagged("BIP0340/nonce", t + px + msg), "big") % _N
    if k0 == 0:
        raise ValueError("Nonce 0")
    r = _mul(_G, k0)
    k = k0 if r[1] % 2 == 0 else _N - k0
    rx = r[0].to_bytes(32, "big")
    e = int.from_bytes(_tagged("BIP0340/challenge", rx + px + msg), "big") % _N
    sig = rx + ((k + e * d) % _N).to_bytes(32, "big")
    if not schnorr_verify(msg, px, sig):
        raise ValueError("Signatur nicht pruefbar")
    return sig


def schnorr_verify(msg, pubkey, sig):
    if len(pubkey) != 32 or len(sig) != 64:
        return False
    pt = _lift_x(int.from_bytes(pubkey, "big"))
    r = int.from_bytes(sig[:32], "big")
    s = int.from_bytes(sig[32:], "big")
    if pt is None or r >= _P or s >= _N:
        return False
    e = int.from_bytes(_tagged("BIP0340/challenge", sig[:32] + pubkey + msg), "big") % _N
    rr = _add(_mul(_G, s), _mul(pt, _N - e))
    return rr is not None and rr[1] % 2 == 0 and rr[0] == r


# --------------------------------------------------------------------------- Nostr-Ereignisse
def event_id(pubkey, created_at, kind, tags, content):
    ser = json.dumps([0, pubkey, created_at, kind, tags, content], separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(ser.encode("utf-8")).hexdigest()


def make_event(seckey, kind, tags, content, now):
    pub = pubkey_gen(seckey).hex()
    eid = event_id(pub, int(now), kind, tags, content)
    sig = schnorr_sign(bytes.fromhex(eid), seckey, os.urandom(32)).hex()
    return {"id": eid, "pubkey": pub, "created_at": int(now), "kind": kind, "tags": tags,
            "content": content, "sig": sig}


def verify_event(ev, check_sig=True):
    """True nur, wenn Aufbau, Kennung und Unterschrift stimmen."""
    try:
        if not isinstance(ev, dict):
            return False
        pub, eid, sig = ev.get("pubkey"), ev.get("id"), ev.get("sig")
        if not (isinstance(pub, str) and HEX64.match(pub) and isinstance(eid, str) and HEX64.match(eid)
                and isinstance(sig, str) and HEX128.match(sig)):
            return False
        ca, kind, tags, content = ev.get("created_at"), ev.get("kind"), ev.get("tags"), ev.get("content")
        if type(ca) is not int or type(kind) is not int or not isinstance(content, str) or len(content) > MAX_CONTENT:
            return False
        if not isinstance(tags, list) or len(tags) > 20:
            return False
        for t in tags:
            if not isinstance(t, list) or len(t) > 6 or not all(isinstance(x, str) and len(x) < 200 for x in t):
                return False
        if event_id(pub, ca, kind, tags, content) != eid:
            return False
        return not check_sig or schnorr_verify(bytes.fromhex(eid), bytes.fromhex(pub), bytes.fromhex(sig))
    except Exception:
        return False


def _dtag(ev):
    for t in ev.get("tags", []):
        if len(t) >= 2 and t[0] == "d":
            return t[1]
    return None


# --------------------------------------------------------------------------- WebSocket (RFC 6455)
class WS:
    """Kleiner WebSocket-Client: nur Textnachrichten, wss:// (ws:// nur fuer Tests)."""

    def __init__(self, url, timeout=15):
        m = re.match(r"^(wss?)://([^/:]+)(?::(\d+))?(/.*)?$", url)
        if not m:
            raise ValueError("keine WebSocket-Adresse")
        scheme, host, port, path = m.group(1), m.group(2), m.group(3), m.group(4) or "/"
        port = int(port) if port else (443 if scheme == "wss" else 80)
        self.buf = b""
        self.deadline = time.time() + 3 * timeout     # harte Grenze, auch gegen troepfelnde Gegenstellen
        self.sock = socket.create_connection((host, port), timeout=timeout)
        try:
            if scheme == "wss":
                self.sock = ssl.create_default_context().wrap_socket(self.sock, server_hostname=host)
            key = base64.b64encode(os.urandom(16)).decode()
            hostport = host if port in (80, 443) else "%s:%d" % (host, port)
            self.sock.sendall(("GET %s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                               "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\nUser-Agent: HoxPi-Schwarm\r\n\r\n"
                               % (path, hostport, key)).encode())
            while b"\r\n\r\n" not in self.buf:
                chunk = self.sock.recv(4096)
                if not chunk or len(self.buf) > 16384 or time.time() > self.deadline:
                    raise OSError("kein WebSocket-Handshake")
                self.buf += chunk
            head, self.buf = self.buf.split(b"\r\n\r\n", 1)
            lines = head.decode("latin-1").split("\r\n")
            if len(lines[0].split()) < 2 or lines[0].split()[1] != "101":
                raise OSError("Relay lehnt ab: " + lines[0][:60])
            hdr = {l.split(":", 1)[0].strip().lower(): l.split(":", 1)[1].strip() for l in lines[1:] if ":" in l}
            want = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
            if hdr.get("sec-websocket-accept") != want:
                raise OSError("falsche Handshake-Antwort")
        except Exception:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass

    def _read(self, n):
        while len(self.buf) < n:
            if time.time() > self.deadline:
                raise TimeoutError("Relay zu langsam")
            chunk = self.sock.recv(65536)
            if not chunk:
                raise OSError("Verbindung beendet")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def _frame(self, opcode, payload):
        mask = os.urandom(4)
        n = len(payload)
        if n < 126:
            head = struct.pack("!BB", 0x80 | opcode, 0x80 | n)
        elif n < 65536:
            head = struct.pack("!BBH", 0x80 | opcode, 0x80 | 126, n)
        else:
            head = struct.pack("!BBQ", 0x80 | opcode, 0x80 | 127, n)
        self.sock.sendall(head + mask + bytes(b ^ mask[i & 3] for i, b in enumerate(payload)))

    def send(self, text):
        self._frame(0x1, text.encode("utf-8"))

    def recv(self):
        """Naechste Textnachricht; None, wenn die Gegenseite schliesst."""
        msg, first = b"", None
        while True:
            b0, b1 = self._read(2)
            n = b1 & 0x7F
            if n == 126:
                n = struct.unpack("!H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack("!Q", self._read(8))[0]
            if n > MAX_MSG or len(msg) + n > MAX_MSG:
                raise OSError("Nachricht zu gross")
            mask = self._read(4) if b1 & 0x80 else None
            data = self._read(n)
            if mask:
                data = bytes(b ^ mask[i & 3] for i, b in enumerate(data))
            op = b0 & 0x0F
            if op == 0x8:
                return None
            if op == 0x9:
                self._frame(0xA, data)
                continue
            if op == 0xA:
                continue
            if op in (0x0, 0x1, 0x2):
                first = op if first is None else first
                msg += data
                if b0 & 0x80:
                    if first != 0x1:              # Binaernachricht: verwerfen
                        msg, first = b"", None
                        continue
                    return msg.decode("utf-8", "replace")


# --------------------------------------------------------------------------- Relay-Gespraech
def _msg(ws, budget=None):
    raw = ws.recv()
    if raw is None:
        return None
    if budget is not None:
        budget[0] -= len(raw)
    try:
        m = json.loads(raw)
    except (ValueError, RecursionError):
        return []
    return m if isinstance(m, list) else []


def relay_publish(ws, ev, deadline):
    ws.send(json.dumps(["EVENT", ev], separators=(",", ":"), ensure_ascii=False))
    while time.time() < deadline:
        m = _msg(ws)
        if m is None:
            return False, "geschlossen"
        if len(m) >= 3 and m[0] == "OK" and m[1] == ev["id"]:
            return m[2] is True, (str(m[3])[:80] if len(m) > 3 else "")
    return False, "Zeit abgelaufen"


def relay_fetch(ws, filters, deadline, max_events=1500):
    sub = "hx" + secrets.token_hex(4)
    ws.send(json.dumps(["REQ", sub] + list(filters), separators=(",", ":")))
    out, budget = [], [MAX_RELAY_BYTES]
    while time.time() < deadline and len(out) < max_events and budget[0] > 0:
        m = _msg(ws, budget)
        if m is None:
            break
        if len(m) >= 3 and m[0] == "EVENT" and m[1] == sub and isinstance(m[2], dict):
            out.append(m[2])
        elif len(m) >= 2 and m[0] in ("EOSE", "CLOSED") and m[1] == sub:
            break
    try:
        ws.send(json.dumps(["CLOSE", sub]))
    except Exception:
        pass
    return out


# --------------------------------------------------------------------------- Wissenspaket
def _load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _save(path, obj, mode=0o644):
    tmp = path + ".tmp"
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode), "w", encoding="utf-8") as f:
        json.dump(obj, f)
    os.replace(tmp, path)


def _rm(path):
    try:
        os.remove(path)
    except OSError:
        pass


def dp_keys(regs):
    """Registerliste -> {Register: (Unit, 'fg-fn-dp')}; nur ganzzahlige, plausible Adressen."""
    out = {}
    for r in regs or []:
        try:
            u, fg, fn, dp, reg = r.get("unit_id"), r.get("fg"), r.get("fn"), r.get("dp"), r.get("reg")
            if None in (u, fg, fn, dp, reg):
                continue
            out[int(reg)] = (str(int(u)), "%d-%d-%d" % (int(fg), int(fn), int(dp)))
        except (TypeError, ValueError, AttributeError):
            continue
    return out


def read_faults(path, now, days=FAULT_DAYS):
    """Fehlercodes des Waermeerzeugers aus dem Protokoll des Stoerungs-Waechters (nur die Nummern,
    ohne Zeitpunkte). None, wenn es das Protokoll nicht gibt; [] heisst: keine Stoerung."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 524288))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return None
    lo = time.strftime("%Y-%m-%d", time.localtime(now - days * 86400))
    codes = set()
    for l in lines:
        m = re.search(r"\(Code (\d{1,3})\)", l)
        if m and re.match(r"^\d{4}-\d{2}-\d{2} ", l) and l[:10] >= lo and 0 < int(m.group(1)) < 255:
            codes.add(int(m.group(1)))
    return sorted(codes)[:80]


def build_packet(regs, bstate, version, now, faults=None):
    """Das Paket, das gesendet wird. None, solange die Bridge keine belastbare Aussage hat."""
    if not isinstance(bstate, dict):
        return None
    try:
        if now - float(bstate["ts"]) > MAX_STATE_AGE_S or float(bstate["ts"]) - float(bstate["start"]) < MIN_UPTIME_S:
            return None
        ages = bstate["reg_age_s"]
        never_regs = [int(a) for a in bstate.get("never_regs", [])]
        never_complete = int(bstate.get("never", -1)) == len(never_regs)
    except (KeyError, TypeError, ValueError):
        return None
    keys = dp_keys(regs)
    units = {}
    for reg, (u, k) in keys.items():
        if str(reg) in ages:
            units.setdefault(u, {"ok": set(), "never": set()})["ok"].add(k)
    if never_complete:
        for reg in never_regs:
            if reg in keys:
                u, k = keys[reg]
                e = units.setdefault(u, {"ok": set(), "never": set()})
                if k not in e["ok"]:
                    e["never"].add(k)
    if not units:
        return None
    p = {"v": 1, "units": {u: {"ok": sorted(e["ok"]), "never": sorted(e["never"])} for u, e in sorted(units.items())}}
    if isinstance(version, str) and VERSION_RE.match(version):
        p["hoxpi"] = version
    if not never_complete:
        p["never_complete"] = False
    if isinstance(faults, list):
        p["faults"] = faults
    return p


def parse_packet(content):
    """Fremdes Paket streng pruefen; None bei allem, was nicht exakt dem Schema entspricht."""
    try:
        p = json.loads(content)
        if not isinstance(p, dict) or p.get("v") != 1 or not isinstance(p.get("units"), dict):
            return None
        if not 0 < len(p["units"]) <= 40:
            return None
        units = {}
        for u, e in p["units"].items():
            if not UNIT_RE.match(u) or not isinstance(e, dict):
                return None
            ok, never = e.get("ok", []), e.get("never", [])
            if not isinstance(ok, list) or not isinstance(never, list) or len(ok) + len(never) > 5000:
                return None
            if not all(isinstance(x, str) and DP_RE.match(x) for x in ok + never):
                return None
            units[u] = {"ok": set(ok), "never": set(never) - set(ok)}
        faults = p.get("faults")
        if faults is not None and not (isinstance(faults, list) and len(faults) <= 80
                                       and all(type(c) is int and 0 < c < 255 for c in faults)):
            return None
        return {"units": units, "never_complete": p.get("never_complete") is not False,
                "faults": None if faults is None else set(faults)}
    except Exception:              # auch RecursionError bei absichtlich tief verschachteltem Inhalt
        return None


def similar(a, b):
    """Ueberdeckung zweier Mengen antwortender Datenpunkte (0..1)."""
    return len(a & b) / len(a | b) if a and b else 0.0


def aggregate(mine, peers, keys=None, min_peers=MIN_PEERS):
    """mine: eigenes Paket (geprueft) oder None; peers: {pubkey: Paket} ohne das eigene.

    Verglichen wird nur mit Anlagen gleicher Bauart: dieselbe Unit und mindestens 80 % dieselben
    antwortenden Datenpunkte. So wird eine Belaria nicht mit einer UltraSource verglichen."""
    res = {"peers": len(peers), "peers_similar": 0, "only_me_dead": [], "dead_everywhere": [],
           "foreign_units": [], "faults": {}, "fault_peers": 0, "my_faults": []}
    seen_units, fcount = {}, {}
    for p in peers.values():
        for u in p["units"]:
            seen_units[u] = seen_units.get(u, 0) + 1
        if p.get("faults") is not None:
            res["fault_peers"] += 1
            for c in p["faults"]:
                fcount[c] = fcount.get(c, 0) + 1
    res["faults"] = {str(c): n for c, n in sorted(fcount.items(), key=lambda x: (-x[1], x[0])) if n >= min_peers}
    if not mine:
        res["foreign_units"] = sorted(u for u, n in seen_units.items() if n >= min_peers)
        return res
    my_units = mine["units"]
    res["my_faults"] = sorted(mine.get("faults") or [])
    res["foreign_units"] = sorted(u for u, n in seen_units.items() if n >= min_peers and u not in my_units)
    rev = {}
    for reg, (u, k) in (keys or {}).items():
        rev.setdefault((u, k), reg)
    sim_any = set()
    for u, e in sorted(my_units.items()):
        with_unit = [(pk, p["units"][u]) for pk, p in peers.items() if u in p["units"]]
        sim = [(pk, pu) for pk, pu in with_unit if similar(e["ok"], pu["ok"]) >= SIMILAR]
        sim_any.update(pk for pk, _ in sim)
        for k in sorted(e["never"]):
            n_ok = sum(1 for _, pu in sim if k in pu["ok"])
            n_never = sum(1 for _, pu in sim if k in pu["never"])
            all_ok = sum(1 for _, pu in with_unit if k in pu["ok"])
            all_never = sum(1 for _, pu in with_unit if k in pu["never"])
            if n_ok >= min_peers and n_ok >= 2 * n_never:
                res["only_me_dead"].append({"dp": u + ":" + k, "reg": rev.get((u, k)), "ok": n_ok, "never": n_never})
            elif all_never >= min_peers and all_ok == 0:
                res["dead_everywhere"].append({"dp": u + ":" + k, "reg": rev.get((u, k)), "ok": 0, "never": all_never})
    res["peers_similar"] = len(sim_any)
    return res


# --------------------------------------------------------------------------- Ablauf
def enabled(feats):
    """Nur ein ausdrueckliches true schaltet ein (anders als beim Update-Hinweis)."""
    try:
        return feats["schwarm"]["enabled"] is True
    except (KeyError, TypeError):
        return False


def valid_relays(lst, limit=16):
    out = []
    for r in lst if isinstance(lst, list) else []:
        if isinstance(r, str) and RELAY_RE.match(r) and r not in out:
            out.append(r)
    return out[:limit]


def relay_candidates(feats, st):
    """Feste Reihenfolge statt Zufall: alle Installationen versuchen dieselben Relays zuerst
    und treffen sich so sicher (jede legt auf den ersten 5 erreichbaren ab und liest von den
    ersten 3). Faellt eines aus, ruecken alle gemeinsam zum naechsten."""
    own = valid_relays((feats.get("schwarm") or {}).get("relays")) if isinstance(feats, dict) else []
    if own:
        cand = own
    else:
        cand = valid_relays(st.get("project_relays")) + [r for r in DEFAULT_RELAYS]
        cand = list(dict.fromkeys(cand))
    fails = st.get("relay_fails", {})
    return sorted(cand, key=lambda r: 1 if fails.get(r, 0) >= 5 else 0)   # dauerhaft tote zuletzt (stabil)


def load_key(path, create=True):
    try:
        with open(path) as f:
            k = bytes.fromhex(f.read().strip())
        pubkey_gen(k)
        return k
    except (OSError, ValueError):
        if not create:
            return None
    while True:
        k = secrets.token_bytes(32)
        try:
            pubkey_gen(k)
            break
        except ValueError:
            continue
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write(k.hex() + "\n")
    return k


def packet_tags(now):
    return [["d", D_PACKET], ["expiration", str(int(now) + EXPIRE_S)]]


def accept_peer(ev, now, check_sig=True):
    """Geprueftes Paket eines anderen oder None."""
    if ev.get("kind") != KIND or _dtag(ev) != D_PACKET:
        return None
    ca = ev.get("created_at")
    if type(ca) is not int or ca > now + 86400 or ca < now - EXPIRE_S:
        return None
    if not verify_event(ev, check_sig):
        return None
    return parse_packet(ev["content"])


def accept_project_relays(ev, now, project_pub=None):
    project_pub = PROJECT_PUB if project_pub is None else project_pub
    if not project_pub or ev.get("pubkey") != project_pub or ev.get("kind") != KIND or _dtag(ev) != D_RELAYS:
        return None
    if type(ev.get("created_at")) is not int or ev["created_at"] > now + 86400 or not verify_event(ev):
        return None
    try:
        lst = valid_relays(json.loads(ev["content"]).get("relays"))
    except Exception:
        return None
    return lst if len(lst) >= 3 else None


def run(now=None, home=None, bridge_dir=None, connect=WS, project_pub=None):
    now = int(now or time.time())
    home = home or HOME
    bridge_dir = bridge_dir or BRIDGE_DIR
    project_pub = PROJECT_PUB if project_pub is None else project_pub
    f_state = os.path.join(home, "hoxpi-schwarm.json")
    f_key = os.path.join(home, "hoxpi-schwarm.key")
    feats = _load(os.path.join(home, "hoxpi-features.json")) or {}
    st = _load(f_state)
    st = st if isinstance(st, dict) else {}

    if not enabled(feats):
        key = load_key(f_key, create=False)
        if key and st.get("pub_relays") and st.get("retract_tries", 0) < 5:
            ev = make_event(key, 5, [["a", "%d:%s:%s" % (KIND, pubkey_gen(key).hex(), D_PACKET)], ["k", str(KIND)]], "", now)
            done = 0
            for url in valid_relays(st.get("pub_relays")):
                try:
                    with connect(url) as ws:
                        if relay_publish(ws, ev, time.time() + RELAY_BUDGET_S)[0]:
                            done += 1
                except Exception:
                    pass
            if not done:
                st["retract_tries"] = st.get("retract_tries", 0) + 1
                st["enabled"] = False
                _save(f_state, st)
                return {"enabled": False, "retract": "offen"}
        _rm(f_key)
        _rm(f_state)
        return {"enabled": False}

    key = load_key(f_key)
    pub = pubkey_gen(key).hex()
    regs = _load(os.path.join(bridge_dir, "registers.json"))
    keys = dp_keys(regs)
    version = None
    try:
        with open(os.path.join(home, "hoxpi-version"), encoding="utf-8") as f:
            version = f.read(32).strip()
    except OSError:
        pass
    packet = build_packet(regs, _load(os.path.join(bridge_dir, "bridge_state.json")), version, now,
                          read_faults(os.path.join(home, "hoval-watch", "alerts.log"), now))
    content = json.dumps(packet, separators=(",", ":"), sort_keys=True) if packet else None
    chash = hashlib.sha256(content.encode()).hexdigest() if content else None
    need_pub = bool(content) and (chash != st.get("pub_hash") or now - st.get("pub_ts", 0) > REPUBLISH_S
                                  or len(st.get("pub_relays", [])) < 2)
    ev = make_event(key, KIND, packet_tags(now), content, now) if need_pub else None

    filters = [{"kinds": [KIND], "#d": [D_PACKET], "limit": 1000}]
    if project_pub:
        filters.append({"kinds": [KIND], "authors": [project_pub], "#d": [D_RELAYS], "limit": 1})
    raw, pub_ok, read_ok, errors = {}, [], 0, {}
    fails = dict(st.get("relay_fails", {}))
    for url in relay_candidates(feats, st):
        want_pub = ev is not None and len(pub_ok) < PUB_TARGET
        want_read = read_ok < READ_TARGET
        if not want_pub and not want_read:
            break
        try:
            with connect(url) as ws:
                deadline = time.time() + RELAY_BUDGET_S
                ws.deadline = deadline + 5
                if want_pub:
                    ok, why = relay_publish(ws, ev, deadline)
                    if ok:
                        pub_ok.append(url)
                    else:
                        errors[url] = "abgelehnt: " + why
                if want_read:
                    for e in relay_fetch(ws, filters, deadline):
                        eid = e.get("id")
                        if isinstance(eid, str) and len(raw) < 6000:
                            raw.setdefault(eid, e)
                    read_ok += 1
            fails.pop(url, None)
        except Exception as e:
            errors[url] = type(e).__name__
            fails[url] = fails.get(url, 0) + 1

    # auswerten: je Schluessel nur das neueste gueltige Paket
    known = st.get("verified", {})
    verified, newest, project_relays, project_ts = {}, {}, None, st.get("project_relays_ts", 0)
    for eid, e in raw.items():
        pk = e.get("pubkey")
        if pk == project_pub and project_pub and _dtag(e) == D_RELAYS:
            lst = accept_project_relays(e, now, project_pub)
            if lst and e["created_at"] > project_ts:
                project_relays, project_ts = lst, e["created_at"]
            continue
        if not isinstance(pk, str) or pk == pub:
            continue
        ca = e.get("created_at")
        if type(ca) is not int or (pk in newest and newest[pk][0] >= ca):
            continue
        tag = eid + e.get("sig", "")[:16] if isinstance(e.get("sig"), str) else None
        if tag and known.get(tag) is False:
            continue
        try:
            p = accept_peer(e, now, check_sig=not (tag and known.get(tag) is True))
        except Exception:
            p = None
        if tag:
            verified[tag] = p is not None
        if p is not None:
            newest[pk] = (ca, p)
    peers = {pk: v[1] for pk, v in newest.items()}
    mine = parse_packet(content) if content else None

    out = {"enabled": True, "checked": now, "pubkey": pub, "min_peers": MIN_PEERS,
           "pub_hash": st.get("pub_hash"), "pub_ts": st.get("pub_ts", 0), "pub_relays": st.get("pub_relays", []),
           "read_relays": read_ok, "errors": errors, "relay_fails": fails,
           "verified": dict(list(verified.items())[:6000]),
           "project_relays": project_relays or st.get("project_relays", []), "project_relays_ts": project_ts,
           "packet_ready": bool(content)}
    if ev is not None and pub_ok:
        out.update(pub_hash=chash, pub_ts=now, pub_relays=pub_ok)
    if read_ok:
        agg = aggregate(mine, peers, keys)
        for k in ("only_me_dead", "dead_everywhere"):
            agg[k] = agg[k][:300]
        out["swarm"] = agg
    elif "swarm" in st:
        out["swarm"] = st["swarm"]
    _save(f_state, out)
    return out


def main(argv):
    if "--new-project-key" in argv:
        path = argv[argv.index("--new-project-key") + 1]
        if os.path.exists(path):
            print("Datei gibt es schon - nichts geaendert")
            return 1
        print("PROJECT_PUB =", pubkey_gen(load_key(path)).hex())
        return 0
    if "--publish-relays" in argv:
        i = argv.index("--publish-relays")
        lst = valid_relays((_load(argv[i + 1]) or {}).get("relays"))
        key = load_key(argv[i + 2], create=False)
        if len(lst) < 3 or not key:
            print("braucht mindestens 3 gueltige wss://-Relays und den Projektschluessel")
            return 1
        now = int(time.time())
        ev = make_event(key, KIND, [["d", D_RELAYS]], json.dumps({"relays": lst}, separators=(",", ":")), now)
        n = 0
        for url in list(dict.fromkeys(lst + DEFAULT_RELAYS)):
            try:
                with WS(url) as ws:
                    ok, why = relay_publish(ws, ev, time.time() + RELAY_BUDGET_S)
                print(url, "ok" if ok else "abgelehnt: " + why)
                n += ok
            except Exception as e:
                print(url, "Fehler:", type(e).__name__)
        return 0 if n else 1
    if "--show" in argv:
        regs = _load(os.path.join(BRIDGE_DIR, "registers.json"))
        now = time.time()
        ver = None
        try:
            with open(os.path.join(HOME, "hoxpi-version"), encoding="utf-8") as f:
                ver = f.read(32).strip()
        except OSError:
            pass
        p = build_packet(regs, _load(os.path.join(BRIDGE_DIR, "bridge_state.json")), ver, now,
                         read_faults(os.path.join(HOME, "hoval-watch", "alerts.log"), now))
        print(json.dumps(p, indent=1, sort_keys=True) if p else
              "Noch kein Paket: die Bridge muss mindestens 6 Stunden laufen und aktuell sein.")
        return 0
    if "--status" in argv:
        st = _load(os.path.join(HOME, "hoxpi-schwarm.json")) or {}
        st.pop("verified", None)
        print(json.dumps(st, indent=1))
        return 0
    # nie zwei Laeufe gleichzeitig, und kein Lauf haengt ewig
    try:
        import fcntl
        import signal
        lock = open(os.path.join(HOME, ".hoxpi-schwarm.lock"), "w")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        signal.alarm(RUN_LIMIT_S)
    except ImportError:
        pass
    except OSError:
        print("Schwarmwissen laeuft bereits")
        return 0
    res = run()
    if not res.get("enabled"):
        print("Schwarmwissen ist abgeschaltet")
        return 0
    sw = res.get("swarm", {})
    print("Schwarm: %d andere Installationen, %d Hinweise, gesendet an %d Relays, gelesen von %d"
          % (sw.get("peers", 0), len(sw.get("only_me_dead", [])) + len(sw.get("dead_everywhere", [])),
             len(res.get("pub_relays", [])), res.get("read_relays", 0)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
