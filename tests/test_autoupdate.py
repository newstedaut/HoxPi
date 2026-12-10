"""Selbstupdate: Signaturkette, Wartezeit, Einspielen, Pruefung, Rueckweg."""
import hashlib
import io
import json
import os
import sys
import tarfile
import time

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import hoxpi_autoupdate as A      # noqa: E402
import hoxpi_release_sign as R    # noqa: E402
import hoxpi_schwarm as S         # noqa: E402

NOW = 1_800_000_000
KEY = hashlib.sha256(b"projekt-test").digest()
PUB = S.pubkey_gen(KEY).hex()
HOME = "/home/admin"
MANIFEST = {"v": 1, "files": [
    {"src": "bridge/hoval_bridge.py", "dst": "/opt/hoxpi/hoval_bridge.py", "restart": "hoval-bridge"},
    {"src": "mqtt/hoval_mqtt.py", "dst": "{HOME}/hoval-mqtt/hoval_mqtt.py", "restart": "hoval-mqtt"},
    {"src": "watch/hoval_watch.py", "dst": "{HOME}/hoval_watch.py"},
    {"src": "panel/hoxpi_panel.py", "dst": "/opt/hoxpi/hoxpi_panel.py", "restart": "hoxpi-panel"},
]}
NEW = {"bridge/hoval_bridge.py": b"bridge NEU\n", "mqtt/hoval_mqtt.py": b"mqtt NEU\n",
       "watch/hoval_watch.py": b"watch gleich\n", "panel/hoxpi_panel.py": b"panel NEU\n"}


def tarball(version, files=None, manifest=None, extra=None):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        def add(name, data):
            ti = tarfile.TarInfo("hoxpi-%s/%s" % (version, name))
            ti.size = len(data)
            tf.addfile(ti, io.BytesIO(data))
        add("VERSION", (version + "\n").encode())
        add("update-manifest.json", json.dumps(MANIFEST if manifest is None else manifest).encode())
        for n, d in (NEW if files is None else files).items():
            add(n, d)
        for ti in extra or []:
            tf.addfile(ti)
    return buf.getvalue()


class World:
    def __init__(self, tmp_path, version="1.3.0", data=None, key=KEY, created=NOW - 10 * 86400, auto=True,
                 sig_version=None, on=True, inactive_after=(), bridge_writes=True):
        self.root = str(tmp_path)
        self.h = self.root + HOME
        os.makedirs(self.root + "/opt/hoxpi")
        os.makedirs(self.h + "/hoval-mqtt")
        self.put("/opt/hoxpi/hoval_bridge.py", b"bridge ALT\n", 0o755)
        self.put(HOME + "/hoval-mqtt/hoval_mqtt.py", b"mqtt ALT\n", 0o750)
        self.put(HOME + "/hoval_watch.py", b"watch gleich\n", 0o755)
        self.put("/opt/hoxpi/whitelist.json", b'{"meins": 1}', 0o644)
        self.put(HOME + "/hoxpi-version", b"1.2.0\n", 0o644)
        self.put(HOME + "/hoxpi-features.json", json.dumps({"auto_update": {"enabled": True}} if on else {}).encode(), 0o644)
        self.latest = version
        self.data = tarball(version) if data is None else data
        tp = os.path.join(self.root, "paket.tar.gz")
        open(tp, "wb").write(self.data)
        self.sig = R.sign(tp, sig_version or version, key, created=created, auto=auto)
        self.urls, self.calls, self.restarted = [], [], False
        self.inactive_after, self.bridge_writes = set(inactive_after), bridge_writes

    def put(self, path, data, mode):
        p = self.root + path
        open(p, "wb").write(data)
        os.chmod(p, mode)

    def read(self, path):
        return open(self.root + path, "rb").read()

    def fetch(self, url, cap):
        self.urls.append(url)
        if url.endswith("latest.json"):
            return json.dumps({"version": self.latest}).encode()
        if url.endswith(".sig2.json"):
            return json.dumps(self.sig).encode()
        if url.endswith(".tar.gz"):
            return self.data
        raise OSError(url)

    def systemctl(self, *a):
        self.calls.append(a)
        if a[0] == "restart":
            self.restarted = True
        if a[0] == "is-active":
            if a[1] == "hoxpi-panel" or (self.restarted and a[1] in self.inactive_after):
                return 3, "inactive"
            return 0, "active"
        return 0, ""

    def sleep(self, s):
        if self.restarted and self.bridge_writes:
            open(self.root + "/opt/hoxpi/bridge_state.json", "w").write("{}")
            os.utime(self.root + "/opt/hoxpi/bridge_state.json", (time.time() + 5, time.time() + 5))

    def run(self, **kw):
        kw.setdefault("now", NOW)
        return A.run(home=HOME, root=self.root, work="/var/lib/hoxpi-autoupdate", fetch=self.fetch,
                     systemctl=self.systemctl, sleep=self.sleep, pub=PUB, **kw)

    def unchanged(self):
        return (self.read("/opt/hoxpi/hoval_bridge.py") == b"bridge ALT\n" and self.read(HOME + "/hoval-mqtt/hoval_mqtt.py") == b"mqtt ALT\n"
                and self.read(HOME + "/hoxpi-version") == b"1.2.0\n")


def test_verify_matches_swarm_implementation():
    msg = hashlib.sha256(b"x").digest()
    sig = S.schnorr_sign(msg, KEY, bytes(32))
    pub = S.pubkey_gen(KEY)
    assert A.schnorr_verify(msg, pub, sig) and S.schnorr_verify(msg, pub, sig)
    assert not A.schnorr_verify(msg, pub, sig[:-1] + bytes([sig[-1] ^ 1]))
    assert not A.schnorr_verify(hashlib.sha256(b"y").digest(), pub, sig)
    assert A.PROJECT_PUB == S.PROJECT_PUB


def test_off_means_no_network(tmp_path):
    w = World(tmp_path, on=False)
    assert w.run() == {"enabled": False} and w.urls == [] and w.unchanged()
    for f in ({"auto_update": {"enabled": "true"}}, {"auto_update": {}}, {"auto_update": None}, [], {"auto_update": {"enabled": 1}}):
        assert not A.enabled(f)


def test_update_replaces_only_existing_program_files(tmp_path):
    w = World(tmp_path)
    res = w.run()
    assert res["state"] == "aktualisiert" and res["installed"] == "1.3.0"
    assert w.read("/opt/hoxpi/hoval_bridge.py") == b"bridge NEU\n" and w.read(HOME + "/hoval-mqtt/hoval_mqtt.py") == b"mqtt NEU\n"
    assert os.stat(w.root + "/opt/hoxpi/hoval_bridge.py").st_mode & 0o777 == 0o755
    assert os.stat(w.root + HOME + "/hoval-mqtt/hoval_mqtt.py").st_mode & 0o777 == 0o750
    assert not os.path.exists(w.root + "/opt/hoxpi/hoxpi_panel.py")              # nicht installiert -> bleibt weg
    assert w.read("/opt/hoxpi/whitelist.json") == b'{"meins": 1}'                # Einstellungen unberuehrt
    assert w.read(HOME + "/hoxpi-version") == b"1.3.0\n"
    assert sorted(res["files"]) == ["/home/admin/hoval-mqtt/hoval_mqtt.py", "/opt/hoxpi/hoval_bridge.py"]
    assert [c for c in w.calls if c[0] == "restart"] == [("restart", "hoval-bridge"), ("restart", "hoval-mqtt")]
    assert res["last_update"] == {"version": "1.3.0", "from": "1.2.0", "ts": NOW, "restarted": ["hoval-bridge", "hoval-mqtt"]}
    assert os.listdir(w.root + "/var/lib/hoxpi-autoupdate") == ["rueckweg-1.3.0"]  # Paket weg, Rueckweg bleibt
    w.latest = "1.3.0"
    assert w.run(now=NOW + 86400)["state"] == "aktuell"


def test_check_mode_changes_nothing(tmp_path):
    w = World(tmp_path)
    res = w.run(dry=True)
    assert res["state"] == "wuerde_aktualisieren" and len(res["files"]) == 2 and w.unchanged()
    assert not os.path.exists(w.h + "/hoxpi-autoupdate.json") and not any(c[0] == "restart" for c in w.calls)


@pytest.mark.parametrize("kw,state", [
    ({"key": hashlib.sha256(b"angreifer").digest()}, "nicht_signiert"),
    ({"sig_version": "1.2.9"}, "nicht_signiert"),
    ({"auto": False}, "nur_von_hand"),
    ({"created": NOW - 3600}, "wartezeit"),
    ({"created": NOW + 5 * 86400}, "nicht_signiert"),
])
def test_signature_chain_blocks(tmp_path, kw, state):
    w = World(tmp_path, **kw)
    assert w.run()["state"] == state and w.unchanged()
    assert not any(u.endswith(".tar.gz") for u in w.urls)


def test_tampered_fields_and_package(tmp_path):
    w = World(tmp_path)
    w.sig["auto"] = True
    w.sig["created"] -= 1                     # an der Signatur gedreht (z. B. Wartezeit umgehen)
    assert w.run()["state"] == "nicht_signiert" and w.unchanged()
    w = World(tmp_path / "b")
    w.data = w.data[:-1] + bytes([w.data[-1] ^ 1])
    assert w.run()["state"] == "paketfehler" and w.unchanged()
    w = World(tmp_path / "c")
    w.data += b"x"
    assert w.run()["state"] == "paketfehler" and w.unchanged()


def test_waiting_period_and_own_delay(tmp_path):
    w = World(tmp_path, created=NOW - 2 * 86400)
    res = w.run()
    assert res["state"] == "wartezeit" and res["wait_until"] == NOW + 86400
    assert w.run(now=NOW + 86400 + 1)["state"] == "aktualisiert"
    w = World(tmp_path / "b", created=NOW - 60)
    w.put(HOME + "/hoxpi-features.json", json.dumps({"auto_update": {"enabled": True, "delay_days": 0}}).encode(), 0o644)
    assert w.run()["state"] == "aktualisiert"
    for bad in (-1, 31, "0", 1.5, True):
        assert A.delay_days({"auto_update": {"enabled": True, "delay_days": bad}}) == A.DELAY_DAYS


def test_no_downgrade_and_garbage_version(tmp_path):
    w = World(tmp_path, version="1.1.0")
    assert w.run()["state"] == "aktuell" and w.unchanged()
    w.latest = "1.3.0; rm -rf /"
    assert w.run()["state"] == "offline" and w.unchanged()
    assert A.newer("1.10.0", "1.9.9") and not A.newer("1.2", "1.2.0") and not A.newer("x", "1.0")


def test_failed_service_rolls_everything_back(tmp_path):
    w = World(tmp_path, inactive_after=["hoval-mqtt"])
    res = w.run()
    assert res["state"] == "zurueckgespielt" and "hoval-mqtt" in res["text"] and w.unchanged()
    assert os.stat(w.root + "/opt/hoxpi/hoval_bridge.py").st_mode & 0o777 == 0o755
    assert [c[1] for c in w.calls if c[0] == "restart"] == ["hoval-bridge", "hoval-mqtt"] * 2
    assert res["failed"] == ["1.3.0"]
    w.urls.clear()
    res = w.run(now=NOW + 86400)
    assert res["state"] == "uebersprungen" and len(w.urls) == 1 and w.unchanged()      # nicht noch einmal versuchen
    w2 = World(tmp_path / "next", version="1.3.1")
    w2.put(HOME + "/hoxpi-autoupdate.json", json.dumps({"failed": ["1.3.0"]}).encode(), 0o644)
    assert w2.run()["state"] == "aktualisiert"                                          # die naechste Version schon


def test_silent_bridge_rolls_back(tmp_path):
    w = World(tmp_path, bridge_writes=False)
    res = w.run()
    assert res["state"] == "zurueckgespielt" and "Bridge" in res["text"] and w.unchanged()


def signed_world(tmp_path, **tar_kw):
    return World(tmp_path, data=tarball("1.3.0", **tar_kw))


def test_even_signed_packages_cannot_write_elsewhere(tmp_path):
    for i, bad in enumerate([
        {"v": 1, "files": [{"src": "bridge/hoval_bridge.py", "dst": "/etc/passwd"}]},
        {"v": 1, "files": [{"src": "bridge/hoval_bridge.py", "dst": "/opt/hoxpi/../../etc/cron.d/x"}]},
        {"v": 1, "files": [{"src": "../x", "dst": "/opt/hoxpi/hoval_bridge.py"}]},
        {"v": 1, "files": [{"src": "bridge/hoval_bridge.py", "dst": "/opt/hoxpi/hoval_bridge.py", "restart": "ssh"}]},
        {"v": 1, "files": [{"src": "bridge/hoval_bridge.py", "dst": "/opt/hoxpi/hoval_bridge.py", "restart": "hoval-x; reboot"}]},
        {"v": 1, "files": [{"src": "fehlt.py", "dst": "/opt/hoxpi/hoval_bridge.py"}]},
        {"v": 3, "files": []}, [], {"v": 1, "files": "x"},
    ]):
        w = signed_world(tmp_path / str(i), manifest=bad)
        assert w.run()["state"] == "paketfehler" and w.unchanged(), bad
    link = tarfile.TarInfo("hoxpi-1.3.0/bridge/link")
    link.type, link.linkname = tarfile.SYMTYPE, "/etc/shadow"
    out = tarfile.TarInfo("hoxpi-1.3.0/../../raus")
    other = tarfile.TarInfo("anderer-ordner/x")
    for i, ti in enumerate([link, out, other]):
        w = signed_world(tmp_path / ("t%d" % i), extra=[ti])
        assert w.run()["state"] == "paketfehler" and w.unchanged()
    w = World(tmp_path / "v")
    w.data = tarball("9.9.9")
    tp = os.path.join(w.root, "p2.tar.gz")
    open(tp, "wb").write(w.data)
    w.sig = R.sign(tp, "1.3.0", KEY, created=NOW - 10 * 86400)      # Paket einer anderen Version unter falschem Namen
    assert w.run()["state"] == "paketfehler" and w.unchanged()


def test_symlinked_target_is_not_followed(tmp_path):
    w = World(tmp_path)
    os.remove(w.root + "/opt/hoxpi/hoval_bridge.py")
    w.put("/opt/hoxpi/echt.py", b"bridge ALT\n", 0o755)
    os.symlink(w.root + "/opt/hoxpi/echt.py", w.root + "/opt/hoxpi/hoval_bridge.py")
    res = w.run()
    assert res["state"] == "aktualisiert" and w.read("/opt/hoxpi/echt.py") == b"bridge ALT\n"
    assert res["files"] == ["/home/admin/hoval-mqtt/hoval_mqtt.py"]


def test_repo_manifest_is_valid_and_complete():
    base = os.path.join(os.path.dirname(__file__), "..")
    plan = A.check_manifest(json.load(open(os.path.join(base, "update-manifest.json"))), "/home/admin")
    assert len(plan) >= 15
    for src, dst, svc in plan:
        assert os.path.isfile(os.path.join(base, src)), src
        assert not dst.endswith((".json", ".key")) or dst.endswith("hoxpi-version")


def test_sign_tool_roundtrip(tmp_path):
    tp = tmp_path / "p.tar.gz"
    tp.write_bytes(tarball("1.3.0"))
    doc = R.sign(str(tp), "1.3.0", KEY, created=NOW)
    assert A.check_sig(doc, "1.3.0", NOW, PUB)["auto"] is True
    with pytest.raises(ValueError):
        A.check_sig(doc, "1.3.0", NOW)                      # nicht der echte Projektschluessel
    with pytest.raises(ValueError):
        A.check_sig(dict(doc, auto=False), "1.3.0", NOW, PUB)
    with pytest.raises(ValueError):
        R.sign(str(tp), "keine-version", KEY)


# ---- found by the reference installation on 10.12.2026 ----
def test_bridge_report_is_looked_for_where_the_layout_keeps_it(tmp_path):
    """In the standard layout the bridge writes /var/lib/hoxpi/bridge_state.json, not next to its program."""
    import hoxpi_paths
    pp = hoxpi_paths.load({"HOXPI_ROOT": str(tmp_path)})
    files = A.bridge_state_files(pp, str(tmp_path) + "/opt/hoxpi/hoval_bridge.py")
    assert pp.BRIDGE_STATE in files and pp.BRIDGE_STATE.endswith("/var/lib/hoxpi/bridge_state.json")
    os.makedirs(os.path.dirname(pp.BRIDGE_STATE))
    open(pp.BRIDGE_STATE, "w").write("{}")
    t = time.time()
    os.utime(pp.BRIDGE_STATE, (t + 5, t + 5))
    ok, why = A.healthy(["hoval-bridge"], files, t, systemctl=lambda *a: (0, "active"), sleep=lambda s: None)
    assert ok, why


def test_bridge_report_missing_everywhere_still_fails(tmp_path):
    import hoxpi_paths
    pp = hoxpi_paths.load({"HOXPI_ROOT": str(tmp_path)})
    files = A.bridge_state_files(pp, str(tmp_path) + "/opt/hoxpi/hoval_bridge.py")
    ok, why = A.healthy(["hoval-bridge"], files, time.time(), systemctl=lambda *a: (0, "active"), sleep=lambda s: None)
    assert not ok and "Zustandsbericht" in why


def test_package_with_windows_line_endings_is_not_signed(tmp_path):
    """git archive on Windows (core.autocrlf) converts line endings - such a package must never be signed."""
    import io, tarfile
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for name, data in (("hoxpi-9.9.9/VERSION", b"9.9.9\n"), ("hoxpi-9.9.9/backup/hoxpi_backup.sh", b"#!/bin/bash\r\necho x\r\n")):
            ti = tarfile.TarInfo(name); ti.size = len(data)
            t.addfile(ti, io.BytesIO(data))
    p = tmp_path / "p.tar.gz"
    p.write_bytes(buf.getvalue())
    with pytest.raises(ValueError, match="Zeilenenden"):
        R.sign(str(p), "9.9.9", KEY)
