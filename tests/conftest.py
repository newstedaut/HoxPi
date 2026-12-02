"""Gemeinsame Testhilfen. Die Registerkarte hier ist ERFUNDEN (nur Aufbau wie die
echte): Hovals Datenpunktliste wird aus Urheberrechtsgruenden nicht mitgeliefert."""
import json, os, sys, types
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "bridge"))
sys.path.insert(0, os.path.join(ROOT, "mcp"))


def row(reg, unit, fg, fn, dp, typ="S16", name="x", mn=None, mx=None, writable="Yes"):
    return {"reg": reg, "unit_id": unit, "unit_name": "U%d" % unit, "fg": fg, "fn": fn, "dp": dp,
            "type": typ, "name": name, "min": mn, "max": mx, "writable": writable, "decimal": 1, "unit": ""}


ROWS = [
    row(1477, 1, 0, 0, 0, "S16", "outdoor"),                     # gleicher dp an WEZ 1 und WEZ 2
    row(1610, 2, 0, 0, 0, "S16", "outdoor"),
    row(1497, 1, 2, 0, 5051, "S16", "dhw normal", 100, 700),
    row(1630, 2, 2, 0, 5051, "S16", "dhw normal", 100, 700),
    row(1478, 1, 1, 0, 3050, "LIST", "mode", 0, 8),
    row(1490, 1, 1, 0, 7048, "S16", "const heat", 100, 800),     # Exklusionspaar HK1
    row(19482, 1, 1, 0, 7047, "S16", "const cool", 100, 300),
    row(27488, 1, 60, 7, 1033, "U32", "energy_high"),            # 32-Bit-Paar
    row(27489, 1, 60, 7, 1033, "U32", "energy low"),
    row(17326, 1, 9, 0, 999, "S16", "never answers"),
    row(23622, 520, 50, 0, 40650, "LIST", "vent mode", 0, 5),
    row(28839, 143, 4, 0, 7046, "S16", "buffer offset", 0, 900),
    row(28840, 143, 0, 0, 0, "S16", "outdoor"),                  # dp wie beim WEZ, anderes Modul
]


@pytest.fixture
def regfile(tmp_path):
    p = tmp_path / "registers.json"
    p.write_text(json.dumps(ROWS), encoding="utf-8")
    return str(p)


class FakeBlock:
    def __init__(self):
        self.values = {}
    def set_internal(self, address, values):
        for i, v in enumerate(values):
            self.values[address + i] = v


class FakeBus:
    def __init__(self, frames=(), fail=None, on_empty=None):
        self.frames = list(frames); self.sent = []; self.fail = fail; self.on_empty = on_empty
        self.closed = False
    def send(self, msg):
        self.sent.append(msg)
    def __iter__(self):
        for f in self.frames:
            yield f
        if self.on_empty:
            self.on_empty()
        if self.fail:
            raise self.fail
    def shutdown(self):
        self.closed = True


@pytest.fixture
def make_bridge(regfile, tmp_path, monkeypatch):
    import hoval_bridge as hb
    wl = tmp_path / "whitelist.json"
    monkeypatch.setattr(hb, "WHITELIST_FILE", str(wl))
    monkeypatch.setattr(hb, "_wl_cache", {"mtime": None, "set": None})
    def _make(whitelist=None, **kw):
        if whitelist is not None:
            wl.write_text(json.dumps({"allowed": list(whitelist)}))
        a = dict(registers=regfile, can="can0", enable_write=True, sender_filter=True, poll_delay=0.0,
                 poll_interval=0.0, fast_interval=0.0, dead_skip=10, poll_units="", wez_system_id=False,
                 dry_run=False, no_poll=False)
        a.update(kw)
        b = hb.Bridge(types.SimpleNamespace(**a))
        b.block = FakeBlock()
        b.bus = FakeBus()
        return b
    return _make


def answer(node, fg, fn, dp, value_bytes):
    """Einzel-Frame-Antwort (0x42) eines Busknotens, wie sie auf dem CAN steht."""
    import can
    arb = 0x1F000000 | (node << 11) | 0x7FF
    data = bytes([0x01, 0x42, fg, fn, (dp >> 8) & 0xFF, dp & 0xFF]) + bytes(value_bytes)
    return can.Message(arbitration_id=arb, data=data, is_extended_id=True)
