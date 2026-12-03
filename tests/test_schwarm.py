"""Schwarmwissen: Signatur, Nostr-Ereignisse, Paketinhalt, Auswertung, Ablauf, WebSocket."""
import base64
import hashlib
import json
import os
import socket
import struct
import sys
import threading

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import hoxpi_schwarm as S  # noqa: E402

H = bytes.fromhex
NOW = 1_800_000_000


# ------------------------------------------------------------------ BIP340
def test_bip340_vectors():
    sk0 = (3).to_bytes(32, "big")
    assert S.pubkey_gen(sk0).hex().upper() == "F9308A019258C31049344F85F89D5229B531C845836F99B08601F113BCE036F9"
    assert S.schnorr_sign(bytes(32), sk0, bytes(32)).hex().upper() == (
        "E907831F80848D1069A5371B402410364BDF1C5F8307B0084C55F1CE2DCA8215"
        "25F66A4A85EA8B71E482A74F382D2CE5EBEEE8FDB2172F477DF4900D310536C0")
    sk1 = H("B7E151628AED2A6ABF7158809CF4F3C762E7160F38B4DA56A784D9045190CFEF")
    msg = H("243F6A8885A308D313198A2E03707344A4093822299F31D0082EFA98EC4E6C89")
    sig = S.schnorr_sign(msg, sk1, (1).to_bytes(32, "big"))
    assert sig.hex().upper() == ("6896BD60EEAE296DB48A229FF71DFE071BDE413E6D43F917DC8DCF8C78DE3341"
                                 "8906D11AC976ABCCB20B091292BFF4EA897EFCB639EA871CFA95F6DE339E4B0A")
    pk = S.pubkey_gen(sk1)
    assert S.schnorr_verify(msg, pk, sig)
    assert not S.schnorr_verify(msg[:-1] + b"\x00", pk, sig)
    assert not S.schnorr_verify(msg, pk, sig[:-1] + bytes([sig[-1] ^ 1]))
    assert not S.schnorr_verify(msg, bytes(32), sig)


def test_invalid_secret_keys_rejected():
    for bad in (bytes(32), b"\xff" * 32):
        with pytest.raises(ValueError):
            S.pubkey_gen(bad)


# ------------------------------------------------------------------ Ereignisse
def key(n):
    return hashlib.sha256(b"test%d" % n).digest()


def test_event_roundtrip_and_tamper():
    ev = S.make_event(key(1), S.KIND, [["d", S.D_PACKET]], '{"a":"ä\\n"}', NOW)
    ser = json.dumps([0, ev["pubkey"], NOW, S.KIND, [["d", S.D_PACKET]], '{"a":"ä\\n"}'],
                     separators=(",", ":"), ensure_ascii=False)
    assert ev["id"] == hashlib.sha256(ser.encode()).hexdigest()
    assert S.verify_event(ev)
    for field, val in (("content", "x"), ("created_at", NOW + 1), ("kind", 1), ("tags", [])):
        bad = dict(ev, **{field: val})
        assert not S.verify_event(bad)
    assert not S.verify_event(dict(ev, sig="00" * 64))
    assert not S.verify_event({"id": 1})
    assert not S.verify_event("nix")
    assert not S.verify_event(dict(ev, created_at=True))


# ------------------------------------------------------------------ Paket
REGS = [
    {"reg": 1500, "unit_id": 1, "fg": 2, "fn": 0, "dp": 4, "type": "S16", "name": "WW Ist"},
    {"reg": 1505, "unit_id": 1, "fg": 10, "fn": 1, "dp": 29050, "type": "U32", "name": "Waerme"},
    {"reg": 1506, "unit_id": 1, "fg": 10, "fn": 1, "dp": 29050, "type": "U32", "name": "Waerme"},
    {"reg": 18738, "unit_id": 1, "fg": 10, "fn": 1, "dp": 2053, "type": "S16", "name": "Druck"},
    {"reg": 23600, "unit_id": 520, "fg": 50, "fn": 0, "dp": 37600, "type": "U8", "name": "Feuchte"},
    {"reg": 99, "unit_id": None, "fg": None, "fn": None, "dp": None},
]
BASE_OK = ["2-0-4", "10-1-29050"]
MANY = ["7-0-%d" % i for i in range(20)]            # gemeinsame Datenpunkte einer Bauart


def bstate(now=NOW, up=7 * 3600, **kw):
    st = {"ts": now, "start": now - up, "never": 1, "never_regs": [18738],
          "reg_age_s": {"1500": 3.0, "1505": 4.0, "1506": 4.0, "23600": 10.0}}
    st.update(kw)
    return st


def test_packet_content_is_structure_only():
    p = S.build_packet(REGS, bstate(), "1.2.0", NOW)
    assert p == {"v": 1, "hoxpi": "1.2.0",
                 "units": {"1": {"ok": ["10-1-29050", "2-0-4"], "never": ["10-1-2053"]},
                           "520": {"ok": ["50-0-37600"], "never": []}}}
    txt = json.dumps(p)
    for leak in ("WW Ist", "Druck", "name", "3.0", "192.168", "reg_age", str(NOW)):
        assert leak not in txt
    assert S.build_packet(REGS, bstate(), "1.2.0", NOW, faults=[121])["faults"] == [121]


def test_faults_from_watch_log_numbers_only(tmp_path):
    import time as _t
    f = tmp_path / "alerts.log"
    day = lambda d: _t.strftime("%Y-%m-%d %H:%M:%S", _t.localtime(NOW - d * 86400))
    f.write_text("%s ALARM Wärmeerzeuger meldet Fehler W:58 (Code 121)\n%s ALARM Fehler B:02 (Code 129)\n"
                 "%s ALARM alt (Code 77)\nkaputte Zeile (Code 5)\n%s x (Code 255)\n%s x (Code 121)\n"
                 % (day(1), day(30), day(200), day(1), day(2)), encoding="utf-8")
    assert S.read_faults(str(f), NOW) == [121, 129]
    assert S.read_faults(str(tmp_path / "fehlt.log"), NOW) is None
    (tmp_path / "leer.log").write_text("")
    assert S.read_faults(str(tmp_path / "leer.log"), NOW) == []


def test_packet_needs_running_fresh_bridge():
    assert S.build_packet(REGS, bstate(up=3600), "1.2.0", NOW) is None          # zu jung
    assert S.build_packet(REGS, bstate(now=NOW - 3600), "1.2.0", NOW) is None   # Zustand veraltet
    assert S.build_packet(REGS, None, "1.2.0", NOW) is None
    assert S.build_packet(REGS, {"ts": "x"}, "1.2.0", NOW) is None
    assert S.build_packet([], bstate(), "1.2.0", NOW) is None


def test_packet_incomplete_never_list_is_not_sent():
    p = S.build_packet(REGS, bstate(never=250), "nicht-eine-version", NOW)
    assert p["never_complete"] is False and "hoxpi" not in p
    assert p["units"]["1"]["never"] == []


def test_parse_packet_strict():
    good = json.dumps(S.build_packet(REGS, bstate(), "1.2.0", NOW))
    assert S.parse_packet(good)["units"]["1"]["never"] == {"10-1-2053"}
    for bad in ("", "[]", '{"v":2,"units":{}}', '{"v":1,"units":{}}', '{"v":1,"units":{"x":{}}}',
                '{"v":1,"units":{"1":{"ok":["1-2"]}}}', '{"v":1,"units":{"1":{"ok":[5]}}}',
                '{"v":1,"units":{"1":{"ok":"1-2-3"}}}', '{"v":1,"units":{"1":[]}}',
                '{"v":1,"units":{"1":{"ok":[]}},"faults":[0]}', '{"v":1,"units":{"1":{"ok":[]}},"faults":["1"]}',
                '{"v":1,"units":{"1":{"ok":[]}},"faults":[true]}', '{"v":1,"units":{"1":{"ok":[]}},"faults":5}',
                json.dumps({"v": 1, "units": {"1": {"ok": ["1-1-%d" % i for i in range(5001)]}}}),
                json.dumps({"v": 1, "units": {str(i): {"ok": []} for i in range(41)}})):
        assert S.parse_packet(bad) is None, bad


# ------------------------------------------------------------------ Auswertung
def pk(units, faults=None):
    return {"units": {u: {"ok": set(e.get("ok", [])), "never": set(e.get("never", []))} for u, e in units.items()},
            "never_complete": True, "faults": None if faults is None else set(faults)}


def test_aggregate_needs_three_independent_peers():
    mine = pk({"1": {"ok": MANY, "never": ["10-1-2053", "9-9-9"]}})
    alive = pk({"1": {"ok": MANY + ["10-1-2053"], "never": ["9-9-9"]}})
    keys = S.dp_keys(REGS)
    two = S.aggregate(mine, {"a": alive, "b": alive}, keys)
    assert two["only_me_dead"] == [] and two["dead_everywhere"] == [] and two["peers"] == 2
    three = S.aggregate(mine, {"a": alive, "b": alive, "c": alive}, keys)
    assert three["only_me_dead"] == [{"dp": "1:10-1-2053", "reg": 18738, "ok": 3, "never": 0}]
    assert three["dead_everywhere"] == [{"dp": "1:9-9-9", "reg": None, "ok": 0, "never": 3}]
    assert three["peers_similar"] == 3


def test_aggregate_compares_only_similar_systems():
    mine = pk({"1": {"ok": MANY, "never": ["10-1-2053"]}})
    other_type = pk({"1": {"ok": ["8-0-%d" % i for i in range(20)] + ["10-1-2053"]}})   # andere Bauart, gleiche Unit
    res = S.aggregate(mine, {c: other_type for c in "abcd"})
    assert res["only_me_dead"] == [] and res["peers_similar"] == 0 and res["peers"] == 4
    other_unit = pk({"2": {"ok": MANY + ["10-1-2053"]}})
    res = S.aggregate(mine, {c: other_unit for c in "abc"})
    assert res["only_me_dead"] == [] and res["foreign_units"] == ["2"]
    assert S.aggregate(None, {c: other_unit for c in "abc"})["foreign_units"] == ["2"]


def test_aggregate_split_opinion_is_no_hint():
    mine = pk({"1": {"ok": MANY, "never": ["10-1-2053"]}})
    alive = pk({"1": {"ok": MANY + ["10-1-2053"]}})
    dead = pk({"1": {"ok": MANY, "never": ["10-1-2053"]}})
    res = S.aggregate(mine, {"a": alive, "b": alive, "c": alive, "d": dead, "e": dead})
    assert res["only_me_dead"] == [] and res["dead_everywhere"] == []


def test_aggregate_fault_statistics():
    mine = pk({"1": {"ok": MANY}}, faults=[121])
    peers = {"a": pk({"1": {"ok": MANY}}, [121, 129]), "b": pk({"1": {"ok": MANY}}, [121]),
             "c": pk({"1": {"ok": MANY}}, [121, 129]), "d": pk({"1": {"ok": MANY}}, []), "e": pk({"1": {"ok": MANY}})}
    res = S.aggregate(mine, peers)
    assert res["faults"] == {"121": 3} and res["fault_peers"] == 4 and res["my_faults"] == [121]


# ------------------------------------------------------------------ Ablauf mit Schein-Relays
class FakeNet:
    """Mehrere Relays im Speicher; verhaelt sich wie NIP-01 mit ersetzbaren Ereignissen."""

    def __init__(self, down=()):
        self.store = {}          # url -> {(pubkey, d): event}
        self.down = set(down)
        self.calls = []

    def connect(self, url, timeout=15):
        self.calls.append(url)
        if url in self.down:
            raise OSError("down")
        return FakeWS(self.store.setdefault(url, {}))


class FakeWS:
    def __init__(self, store):
        self.store, self.q = store, []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def send(self, text):
        m = json.loads(text)
        if m[0] == "EVENT":
            ev = m[1]
            ok = S.verify_event(ev)
            if ok and ev["kind"] == 5:
                for t in ev["tags"]:
                    if t[0] == "a":
                        kind, pub, d = t[1].split(":")
                        if pub == ev["pubkey"]:
                            self.store.pop((pub, d), None)
            elif ok:
                self.store[(ev["pubkey"], S._dtag(ev))] = ev
            self.q.append(json.dumps(["OK", ev["id"], ok, ""]))
        elif m[0] == "REQ":
            for ev in list(self.store.values()):
                for f in m[2:]:
                    if S._dtag(ev) in f.get("#d", []) and ("authors" not in f or ev["pubkey"] in f["authors"]):
                        self.q.append(json.dumps(["EVENT", m[1], ev]))
                        break
            self.q.append(json.dumps(["NOTICE", "hallo"]))
            self.q.append("kein json")
            self.q.append(json.dumps(["EOSE", m[1]]))

    def recv(self):
        return self.q.pop(0) if self.q else None


def make_pi(tmp_path, name, on=True, never=(18738,), up=7 * 3600):
    home = tmp_path / name
    bridge = home / "hoval-bridge"
    bridge.mkdir(parents=True)
    (home / "hoxpi-features.json").write_text(json.dumps({"schwarm": {"enabled": True}} if on else {}))
    (home / "hoxpi-version").write_text("1.2.0\n")
    regs = REGS + [{"reg": 40000 + i, "unit_id": 1, "fg": 7, "fn": 0, "dp": i, "type": "U8"} for i in range(20)]
    (bridge / "registers.json").write_text(json.dumps(regs))
    ages = {str(r["reg"]): 1.0 for r in regs if r["fg"] is not None and r["reg"] not in never}
    (bridge / "bridge_state.json").write_text(json.dumps(
        {"ts": NOW, "start": NOW - up, "never": len(never), "never_regs": list(never), "reg_age_s": ages}))
    return str(home), str(bridge)


def run_pi(pi, net, **kw):
    return S.run(now=kw.pop("now", NOW), home=pi[0], bridge_dir=pi[1], connect=net.connect, **kw)


def test_not_enabled_means_no_network_and_no_files(tmp_path):
    net = FakeNet()
    pi = make_pi(tmp_path, "aus", on=False)
    assert run_pi(pi, net) == {"enabled": False}
    assert net.calls == []
    assert not os.path.exists(os.path.join(pi[0], "hoxpi-schwarm.key"))
    for feats in ({"schwarm": {"enabled": "true"}}, {"schwarm": {"enabled": 1}}, {"schwarm": {}}, {"schwarm": None}, []):
        assert not S.enabled(feats)
    assert S.enabled({"schwarm": {"enabled": True}})


def test_swarm_of_four_exchanges_and_hints(tmp_path):
    net = FakeNet()
    others = [make_pi(tmp_path, "pi%d" % i, never=()) for i in range(3)]
    for o in others:
        res = run_pi(o, net)
        assert len(res["pub_relays"]) == S.PUB_TARGET and res["read_relays"] == S.READ_TARGET
    me = make_pi(tmp_path, "ich")
    res = run_pi(me, net)
    assert res["swarm"]["peers"] == 3
    assert res["swarm"]["only_me_dead"] == [{"dp": "1:10-1-2053", "reg": 18738, "ok": 3, "never": 0}]
    assert os.stat(os.path.join(me[0], "hoxpi-schwarm.key")).st_mode & 0o777 == 0o600
    # auf den Relays liegt nur das Paket: keine Namen, keine Werte
    for store in net.store.values():
        for ev in store.values():
            assert set(json.loads(ev["content"])) <= {"v", "hoxpi", "units", "never_complete", "faults"}
            assert ["d", S.D_PACKET] in ev["tags"] and ev["tags"][1][0] == "expiration"
    # zweiter Lauf am selben Tag: nichts neu senden, Signaturen nicht erneut pruefen
    before = {u: dict(s) for u, s in net.store.items()}
    calls = []
    orig = S.schnorr_verify
    S.schnorr_verify = lambda *a: calls.append(1) or orig(*a)
    try:
        res2 = run_pi(me, net, now=NOW + 3600)
    finally:
        S.schnorr_verify = orig
    assert before == net.store and res2["pub_ts"] == NOW and res2["swarm"]["peers"] == 3
    assert calls == []
    # nach einer Woche wird erneuert
    (open(os.path.join(me[1], "bridge_state.json"), "w")).write(json.dumps(
        {"ts": NOW + 7 * 86400, "start": NOW, "never": 1, "never_regs": [18738],
         "reg_age_s": {"1500": 1, "1505": 1, "1506": 1, "23600": 1}}))
    assert run_pi(me, net, now=NOW + 7 * 86400)["pub_ts"] == NOW + 7 * 86400


def test_forged_and_duplicate_packets_do_not_count(tmp_path):
    net = FakeNet()
    me = make_pi(tmp_path, "ich")
    content = json.dumps({"v": 1, "units": {"1": {"ok": ["10-1-2053"], "never": []}}})
    relay = net.store.setdefault(S.DEFAULT_RELAYS[0], {})
    good = S.make_event(key(1), S.KIND, S.packet_tags(NOW), content, NOW)
    relay[("a", "x")] = good
    relay[("b", "x")] = S.make_event(key(1), S.KIND, S.packet_tags(NOW), content, NOW - 5)      # gleicher Schluessel
    forged = S.make_event(key(2), S.KIND, S.packet_tags(NOW), content, NOW)
    forged["pubkey"] = S.pubkey_gen(key(3)).hex()                                              # fremder Name
    relay[("c", "x")] = forged
    relay[("d", "x")] = S.make_event(key(4), S.KIND, S.packet_tags(NOW), content, NOW - 200 * 86400)  # uralt
    relay[("e", "x")] = S.make_event(key(5), S.KIND, S.packet_tags(NOW), "muell", NOW)
    relay[("f", "x")] = S.make_event(key(6), 1, S.packet_tags(NOW), content, NOW)                # falsche Art
    for u in S.DEFAULT_RELAYS[1:]:
        net.store[u] = dict(relay)
    res = run_pi(me, net)
    assert res["swarm"]["peers"] == 1 and res["swarm"]["only_me_dead"] == []


def test_dead_relays_are_skipped_and_remembered(tmp_path):
    net = FakeNet(down=S.DEFAULT_RELAYS[:-2])
    me = make_pi(tmp_path, "ich")
    res = run_pi(me, net)
    assert res["pub_relays"] == S.DEFAULT_RELAYS[-2:] and res["read_relays"] == 2
    assert all(res["relay_fails"][u] == 1 for u in S.DEFAULT_RELAYS[:-2])
    net.down = set(S.DEFAULT_RELAYS)
    res = run_pi(me, net, now=NOW + 86400)
    assert res["read_relays"] == 0 and res["swarm"]["peers"] == 0 and res["pub_ts"] == NOW      # Ergebnis bleibt
    assert res["relay_fails"][S.DEFAULT_RELAYS[0]] == 2


def test_switch_off_retracts_and_cleans_up(tmp_path):
    net = FakeNet()
    me = make_pi(tmp_path, "ich")
    run_pi(me, net)
    assert sum(len(s) for s in net.store.values()) == S.PUB_TARGET
    open(os.path.join(me[0], "hoxpi-features.json"), "w").write(json.dumps({"schwarm": {"enabled": False}}))
    assert run_pi(me, net, now=NOW + 60) == {"enabled": False}
    assert sum(len(s) for s in net.store.values()) == 0
    assert not os.path.exists(os.path.join(me[0], "hoxpi-schwarm.key"))
    assert not os.path.exists(os.path.join(me[0], "hoxpi-schwarm.json"))
    n = len(net.calls)
    assert run_pi(me, net, now=NOW + 120) == {"enabled": False} and len(net.calls) == n          # danach still


def test_switch_off_offline_retries_then_gives_up(tmp_path):
    net = FakeNet()
    me = make_pi(tmp_path, "ich")
    run_pi(me, net)
    open(os.path.join(me[0], "hoxpi-features.json"), "w").write("{}")
    net.down = set(S.DEFAULT_RELAYS)
    for i in range(5):
        assert run_pi(me, net, now=NOW + i) == {"enabled": False, "retract": "offen"}
        assert os.path.exists(os.path.join(me[0], "hoxpi-schwarm.key"))
    assert run_pi(me, net, now=NOW + 9) == {"enabled": False}
    assert not os.path.exists(os.path.join(me[0], "hoxpi-schwarm.key"))


def test_young_bridge_reads_but_does_not_send(tmp_path):
    net = FakeNet()
    me = make_pi(tmp_path, "ich", up=600)
    res = run_pi(me, net)
    assert res["packet_ready"] is False and res["pub_relays"] == [] and res["read_relays"] == S.READ_TARGET
    assert sum(len(s) for s in net.store.values()) == 0


# ------------------------------------------------------------------ Relay-Listen
def test_relay_validation_only_tls_hostnames():
    ok = ["wss://relay.damus.io", "wss://nos.lol:443/abc"]
    bad = ["ws://relay.damus.io", "wss://1.2.3.4", "wss://user@x.com", "wss://localhost", "https://x.com",
           "wss://x.com/?a=b", "wss://x.com/#a", "wss://[::1]", 5, None, "wss://" + "a" * 70 + ".com"]
    assert S.valid_relays(ok + bad + ok) == ok
    assert len(S.valid_relays(["wss://r%d.example.com" % i for i in range(30)])) == 16
    assert all(S.RELAY_RE.match(r) for r in S.DEFAULT_RELAYS)


def test_project_relay_list_needs_project_signature(tmp_path):
    proj = key(77)
    proj_pub = S.pubkey_gen(proj).hex()
    new = ["wss://neu%d.example.org" % i for i in range(4)]
    content = json.dumps({"relays": new + ["ws://boese.example", "wss://10.0.0.1"]})
    net = FakeNet()
    me = make_pi(tmp_path, "ich")
    for u in S.DEFAULT_RELAYS:
        net.store[u] = {
            ("p", S.D_RELAYS): S.make_event(proj, S.KIND, [["d", S.D_RELAYS]], content, NOW - 10),
            ("x", S.D_RELAYS): S.make_event(key(78), S.KIND, [["d", S.D_RELAYS]],
                                            json.dumps({"relays": ["wss://angreifer%d.example" % i for i in range(4)]}), NOW),
        }
    res = run_pi(me, net, project_pub=proj_pub)
    assert res["project_relays"] == new
    st = json.load(open(os.path.join(me[0], "hoxpi-schwarm.json")))
    cand = S.relay_candidates({}, st)
    assert cand == new + S.DEFAULT_RELAYS
    # ohne Projektschluessel im Code wird keine Liste uebernommen
    me2 = make_pi(tmp_path, "ich2")
    assert run_pi(me2, net, project_pub="")["project_relays"] == []
    # eigene Liste in hoxpi-features.json hat Vorrang
    assert S.relay_candidates({"schwarm": {"relays": ["wss://mein.relay.example"]}}, st) == ["wss://mein.relay.example"]


def test_relays_failing_often_are_tried_last():
    st = {"relay_fails": {S.DEFAULT_RELAYS[0]: 9}}
    assert S.relay_candidates({}, {}) == S.DEFAULT_RELAYS
    assert S.relay_candidates({}, st) == S.DEFAULT_RELAYS[1:] + S.DEFAULT_RELAYS[:1]


# ------------------------------------------------------------------ WebSocket gegen echten Socket
def _ws_server(srv, script):
    conn, _ = srv.accept()
    buf = b""
    while b"\r\n\r\n" not in buf:
        buf += conn.recv(4096)
    k = [l.split(b":", 1)[1].strip() for l in buf.split(b"\r\n") if l.lower().startswith(b"sec-websocket-key")][0]
    acc = base64.b64encode(hashlib.sha1(k + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
    conn.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                 b"Sec-WebSocket-Accept: " + acc + b"\r\n\r\n")

    def read_frame():
        h = conn.recv(2)
        n = h[1] & 0x7F
        if n == 126:
            n = struct.unpack("!H", conn.recv(2))[0]
        mask = conn.recv(4)
        data = b""
        while len(data) < n:
            data += conn.recv(n - len(data))
        return h[0] & 0x0F, bytes(b ^ mask[i & 3] for i, b in enumerate(data))

    script(conn, read_frame)
    conn.close()
    srv.close()


def test_websocket_client_frames():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    got = {}

    def script(conn, read_frame):
        got["first"] = read_frame()
        conn.sendall(b"\x89\x02hi")                                   # Ping
        conn.sendall(b"\x01\x03abc" + b"\x80\x03def")                 # zerteilte Textnachricht
        big = ("x" * 300).encode()
        conn.sendall(b"\x81\x7e" + struct.pack("!H", len(big)) + big)  # 16-Bit-Laenge
        conn.sendall(b"\x82\x01\x00")                                 # Binaer: wird verworfen
        got["pong"] = read_frame()
        got["big"] = read_frame()
        conn.sendall(b"\x88\x00")                                     # Close

    t = threading.Thread(target=_ws_server, args=(srv, script), daemon=True)
    t.start()
    ws = S.WS("ws://127.0.0.1:%d/" % srv.getsockname()[1], timeout=5)
    ws.send("hallo ä")
    assert ws.recv() == "abcdef"
    assert ws.recv() == "x" * 300
    ws.send("y" * 200)
    assert ws.recv() is None
    ws.close()
    t.join(5)
    assert got["first"] == (1, "hallo ä".encode()) and got["pong"] == (0xA, b"hi") and got["big"] == (1, b"y" * 200)


def test_websocket_rejects_non_upgrade():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)

    def serve():
        conn, _ = srv.accept()
        conn.recv(4096)
        conn.sendall(b"HTTP/1.1 403 Forbidden\r\n\r\n")
        conn.close()

    threading.Thread(target=serve, daemon=True).start()
    with pytest.raises(OSError):
        S.WS("ws://127.0.0.1:%d/" % srv.getsockname()[1], timeout=5)
    srv.close()
    with pytest.raises(ValueError):
        S.WS("http://example.com")


# ------------------------------------------------------------------ Dashboard
def test_dashboard_panel_treats_swarm_file_as_untrusted(tmp_path, monkeypatch):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dashboard"))
    hs = pytest.importorskip("hoval_status")
    f = tmp_path / "s.json"
    monkeypatch.setattr(hs, "SCHWARM_F", str(f))
    assert hs.schwarm_panel() == ""
    f.write_text(json.dumps({"swarm": {"only_me_dead": [], "dead_everywhere": [], "faults": {}}}))
    assert "3" in hs.schwarm_panel() and "<details" not in hs.schwarm_panel()
    f.write_text(json.dumps({"swarm": {
        "only_me_dead": [{"dp": "<script>x</script>", "reg": None, "ok": 4, "never": 0},
                         {"dp": "1:2-0-4", "reg": "<img>", "ok": "<b>", "never": 0}, "<script>"],
        "dead_everywhere": [{"dp": "1:9-9-9", "reg": 18738, "ok": 0, "never": 5}],
        "faults": {"121": 4, "<script>": 3, "129": "<x>"}, "fault_peers": 6, "my_faults": [121, "<y>"]}}))
    h = hs.schwarm_panel()
    assert "<script>" not in h and "<img>" not in h and "<b>" not in h.replace("<b>auch bei dir</b>", "").replace("<b>also on yours</b>", "")
    assert "&lt;script&gt;" in h and "18738" in h and "W:58" in h and "4" in h
    f.write_text("[1,2]")
    assert hs.schwarm_panel() == ""


# ------------------------------------------------------------------ boeswillige Gegenstellen
def test_hostile_content_cannot_crash_the_run(tmp_path):
    net = FakeNet()
    me = make_pi(tmp_path, "ich")
    deep = "[" * 100000 + "]" * 100000
    relay = net.store.setdefault(S.DEFAULT_RELAYS[0], {})
    relay[("a", "x")] = S.make_event(key(1), S.KIND, S.packet_tags(NOW), deep[:30000], NOW)
    relay[("b", "x")] = S.make_event(key(2), S.KIND, S.packet_tags(NOW), '{"v":1,"units":' + "[" * 5000, NOW)
    relay[("c", "x")] = {"id": "x" * 64, "pubkey": 5, "created_at": "morgen", "kind": S.KIND, "tags": [["d", S.D_PACKET]]}
    relay[("d", "x")] = dict(S.make_event(key(3), S.KIND, S.packet_tags(NOW), "{}", NOW), created_at=10 ** 30)
    res = run_pi(me, net)
    assert res["swarm"]["peers"] == 0 and res["read_relays"] == S.READ_TARGET
    assert S.parse_packet(deep) is None


def test_fetch_stops_at_byte_budget_and_event_limit(monkeypatch):
    class Flood:
        def __init__(self): self.n = 0
        def send(self, t): self.sub = json.loads(t)[1] if t.startswith('["REQ"') else getattr(self, "sub", "")
        def recv(self):
            self.n += 1
            return json.dumps(["EVENT", self.sub, {"content": "x" * 1000}])
    monkeypatch.setattr(S, "MAX_RELAY_BYTES", 50000)
    f = Flood()
    assert len(S.relay_fetch(f, [{}], S.time.time() + 30)) < 60
    monkeypatch.setattr(S, "MAX_RELAY_BYTES", 10 ** 9)
    assert len(S.relay_fetch(Flood(), [{}], S.time.time() + 30, max_events=25)) == 25


def test_websocket_slow_drip_hits_deadline():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)

    def script(conn, read_frame):
        import time as _t
        conn.sendall(b"\x81\x7e" + struct.pack("!H", 300))
        for _ in range(40):
            try:
                conn.sendall(b"x")
            except OSError:
                break
            _t.sleep(0.1)

    threading.Thread(target=_ws_server, args=(srv, script), daemon=True).start()
    ws = S.WS("ws://127.0.0.1:%d/" % srv.getsockname()[1], timeout=5)
    ws.deadline = S.time.time() + 0.5
    with pytest.raises(TimeoutError):
        ws.recv()
    ws.close()
