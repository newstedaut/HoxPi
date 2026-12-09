"""Die Bridge am Stueck: virtueller CAN-Bus + echter Modbus-TCP-Server (pymodbus).
Ein kleiner "Waermeerzeuger" auf dem virtuellen Bus beantwortet GET und merkt sich SET."""
import socket, struct, threading, time, types, json
import can
import pytest

pytest.importorskip("pymodbus")
import hoval_bridge as hb


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


class Plant(threading.Thread):
    """Knoten 1: beantwortet GET fuer dp 5051 (fg 2) und 3050 (fg 1), uebernimmt SET."""
    def __init__(self, channel):
        super().__init__(daemon=True)
        self.bus = can.Bus(interface="virtual", channel=channel)
        self.values = {(2, 0, 5051): b"\x01\xf4", (1, 0, 3050): b"\x00\x01"}   # 50,0 C / Modus 1
        self.sets = []; self.stop = False
    def run(self):
        while not self.stop:
            m = self.bus.recv(0.1)
            if m is None or len(m.data) < 6:
                continue
            op, key = m.data[1], (m.data[2], m.data[3], (m.data[4] << 8) | m.data[5])
            if op == hb.OP_SET:
                self.sets.append((m.arbitration_id, key, bytes(m.data[6:])))
                if key in self.values:
                    v = bytes(m.data[6:])
                    self.values[key] = v if len(v) == 2 else b"\x00" + v
            elif op == hb.OP_GET and key in self.values:
                data = bytes([0x01, hb.OP_RESPONSE, key[0], key[1], key[2] >> 8, key[2] & 0xFF]) + self.values[key]
                self.bus.send(can.Message(arbitration_id=0x1F000000 | (1 << 11) | 0x7FF, data=data, is_extended_id=True))


def mb(port, fc, addr, val):
    with socket.create_connection(("127.0.0.1", port), 3) as s:
        s.settimeout(3)
        s.sendall(struct.pack(">HHHBBHH", 7, 0, 6, 1, fc, addr, val))
        r = s.recv(260)
    assert r[:2] == b"\x00\x07"
    if r[7] & 0x80:
        return ("exception", r[8])
    return struct.unpack(">H", r[9:11])[0] if fc == 3 else True


@pytest.fixture
def running(regfile, tmp_path, monkeypatch):
    channel = "hoxpi-test-%d" % time.time_ns()
    monkeypatch.setattr(hb, "WHITELIST_FILE", str(tmp_path / "wl.json"))
    monkeypatch.setattr(hb, "_wl_cache", {"mtime": None, "set": None})
    monkeypatch.setattr(hb, "CACHE_FILE", str(tmp_path / "cache.json"))
    monkeypatch.setattr(hb, "STATE_FILE", str(tmp_path / "state.json"))
    (tmp_path / "wl.json").write_text(json.dumps({"allowed": [1497, 1478]}))
    port = free_port()
    args = types.SimpleNamespace(registers=regfile, can=channel, host="127.0.0.1", port=port, allow_ip="127.0.0.1",
                                 enable_write=True, sender_filter=True, poll_delay=0.002, poll_interval=0.05,
                                 fast_interval=0.0, dead_skip=10, poll_units="", wez_system_id=False,
                                 dry_run=False, no_poll=False)
    b = hb.Bridge(args)
    def open_virtual():
        bus = can.Bus(interface="virtual", channel=channel)
        with b._send_lock:
            b.bus = bus
    monkeypatch.setattr(b, "open_can", open_virtual)
    plant = Plant(channel); plant.start()
    threading.Thread(target=b.run, daemon=True).start()
    deadline = time.time() + 10
    while time.time() < deadline:
        try:
            if 1497 in b._seen_from_can and mb(port, 3, 1497, 1) == 500:
                break
        except OSError:
            pass
        time.sleep(0.05)
    else:
        pytest.fail("Bridge kam nicht hoch")
    yield b, plant, port
    b._stop.set(); plant.stop = True


def test_read_write_roundtrip_over_modbus(running):
    b, plant, port = running
    assert mb(port, 3, 1497, 1) == 500                      # Wert der "Anlage" steht im Register
    assert mb(port, 6, 1497, 520) is True                   # erlaubter Schreibbefehl
    t0 = time.time()
    while time.time() - t0 < 5 and plant.values[(2, 0, 5051)] != b"\x02\x08":
        time.sleep(0.02)
    assert plant.sets[-1] == (hb.ARB_WRITE, (2, 0, 5051), b"\x02\x08")
    assert mb(port, 3, 1497, 1) == 520


def test_rejected_write_does_not_fake_a_reading(running):
    b, plant, port = running
    mb(port, 6, 1497, 9999)                                 # ausserhalb 10-70 C
    mb(port, 6, 1477, 123)                                  # nicht freigegeben (Aussentemperatur)
    time.sleep(0.3)
    assert mb(port, 3, 1497, 1) == 500 and mb(port, 3, 1477, 1) == 0
    assert plant.sets == []


def test_state_and_cache_files_are_written(running, tmp_path):
    b, plant, port = running
    t0 = time.time()                                        # the first sweep may still be running
    while True:
        b.write_state(); b.save_cache()
        st = json.load(open(hb.STATE_FILE))
        if (st["seen_can"] >= 2 and "wez" in st["sweep_s"]) or time.time() - t0 > 5:
            break
        time.sleep(0.05)
    assert st["seen_can"] >= 2 and "wez" in st["sweep_s"]
    assert json.load(open(hb.CACHE_FILE))["regs"]["1497"] == 500


@pytest.mark.parametrize("allow,expected", [("127.0.0.1", "ACCEPTED"), ("192.0.2.0/24", "ACCEPTED"),
                                            ("203.0.113.9", "REJECTED")])
def test_modbus_ip_filter(regfile, allow, expected):
    import os, subprocess, sys
    if allow.startswith("192."):
        allow += ",127.0.0.0/8"                              # Liste aus Netz + localhost
    helper = os.path.join(os.path.dirname(os.path.abspath(__file__)), "helper_ipfilter.py")
    out = subprocess.run([sys.executable, helper, regfile, allow], capture_output=True, text=True, timeout=30)
    assert out.stdout.strip().splitlines()[-1] == expected, out.stderr[-800:]
