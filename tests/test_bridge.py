import json, threading, time
import can
import pytest
import hoval_bridge as hb
from conftest import FakeBus, answer


# ---------- IDs und Kodierung ----------
def test_ids():
    assert hb.unit_node(1) == 1 and hb.unit_node(2) == 2
    assert hb.unit_node(520) == 8 and hb.unit_node(143) == 15
    assert hb.poll_arb(1) == hb.ARB_POLL == 0x06E40801
    assert hb.poll_arb(2) == 0x06E40802
    assert hb.system_wez_arb(2) == 0x1FE00802          # von einem Nutzer mit zwei WP verifiziert
    assert hb.system_poll_arb(520) == hb.ARB_HV_POLL   # dieselbe Regel wie beim bewaehrten HomeVent-Poll
    assert hb.system_poll_arb(143) == 0x1FE0888F
    assert hb.src_node(0x1FE0888F) == 17 and hb.src_node(0x1FE00802) == 1


def test_parse_units():
    assert hb.parse_units("143, 144;143") == [143, 144]
    assert hb.parse_units("") == [] and hb.parse_units(None) == [] and hb.parse_units("abc,-1") == []


@pytest.mark.parametrize("typ,raw,exp", [
    ("U8", b"\xfe", 254), ("S8", b"\xfe", -2), ("U16", b"\x01\x02", 258), ("LIST", b"\x00\x03", 3),
    ("S16", b"\xff\x9c", -100), ("U32", b"\x00\x01\x8c\xb0", 101552), ("S32", b"\xff\xff\xff\xff", -1),
])
def test_decode(typ, raw, exp):
    assert hb.decode_value(typ, raw) == exp
    assert hb.decode_value(typ, b"") is None


def test_to_registers():
    assert hb.to_registers("S16", -100) == [0xFF9C]
    assert hb.to_registers("U32", 101552) == [0x0001, 0x8CB0]


# ---------- Empfang ----------
def test_sender_filter_keeps_two_heat_pumps_apart(make_bridge):
    b = make_bridge()
    b.handle_frame(answer(1, 0, 0, 0, b"\x00\x32"))      # WEZ 1: 5,0
    b.handle_frame(answer(2, 0, 0, 0, b"\xff\xce"))      # WEZ 2: -5,0
    assert b.block.values[1477] == 0x0032
    assert b.block.values[1610] == 0xFFCE
    assert 28840 not in b.block.values                   # PS hat nicht geantwortet -> bleibt leer


def test_without_sender_filter_old_behaviour(make_bridge):
    b = make_bridge(sender_filter=False)
    b.handle_frame(answer(2, 0, 0, 0, b"\x00\x32"))
    assert b.block.values[1477] == b.block.values[1610] == 0x0032


def test_only_answers_are_decoded(make_bridge):
    b = make_bridge()
    m = answer(1, 0, 0, 0, b"\x00\x32")
    m.data[1] = hb.OP_SET                                 # fremdes SET auf dem Bus ist kein Messwert
    b.handle_frame(m)
    assert b.block.values == {}


def test_multiframe_u32_fills_both_words_once(make_bridge):
    b = make_bridge()
    node, seq = 1, 0x2A
    arb0 = 0x1F000000 | (node << 11) | 0x7FF
    arb1 = 0x1E000000 | (node << 11) | 0x7FF
    msg = bytes([0x42, 60, 7, 0x04, 0x09, 0x00, 0x01, 0x8C, 0xB0])      # dp 1033 = 0x0409
    start = bytes([1 << 3, seq]) + msg[:6]
    cont = bytes([seq]) + msg[6:] + b"\xAA\xBB"                          # + 2 Byte CRC
    b.handle_frame(can.Message(arbitration_id=arb0, data=start, is_extended_id=True))
    assert 27488 not in b.block.values
    b.handle_frame(can.Message(arbitration_id=arb1, data=cont, is_extended_id=True))
    assert (b.block.values[27488], b.block.values[27489]) == (0x0001, 0x8CB0)
    assert 27490 not in b.block.values                   # die Low-Zeile darf nicht nach reg+1/+2 schreiben
    assert set(b._seen_from_can) == {27488}


def test_error_frames_are_counted_not_parsed(make_bridge):
    b = make_bridge()
    b.handle_frame(can.Message(arbitration_id=0, data=b"\x00" * 8, is_error_frame=True))
    assert b.err_count == 1 and b.rx_count == 0


def test_rx_loop_survives_a_bus_failure(make_bridge, monkeypatch):
    b = make_bridge()
    monkeypatch.setattr(hb, "RX_RETRY", 0.0)
    first = FakeBus([answer(1, 0, 0, 0, b"\x00\x01")], fail=OSError(100, "Network is down"))
    second = FakeBus([answer(1, 0, 0, 0, b"\x00\x02")], on_empty=b._stop.set)
    b.bus = first
    def reopen():
        b.bus = second
    monkeypatch.setattr(b, "open_can", reopen)
    t = threading.Thread(target=b.rx_loop, daemon=True); t.start(); t.join(5)
    assert not t.is_alive()
    assert b.block.values[1477] == 2                      # Frame NACH dem Ausfall kam an
    assert b.bus_reopens == 1 and first.closed


def test_reopen_retries_until_the_adapter_is_back(make_bridge, monkeypatch):
    b = make_bridge()
    monkeypatch.setattr(hb, "RX_RETRY", 0.0)
    tries = []
    def reopen():
        tries.append(1)
        if len(tries) < 3:
            raise OSError(19, "No such device")
        b.bus = FakeBus()
    monkeypatch.setattr(b, "open_can", reopen)
    b._reopen_bus()
    assert len(tries) == 3 and b.bus_reopens == 1


# ---------- Schreiben ----------
def sets(b):
    return [(m.arbitration_id, bytes(m.data)) for m in b.bus.sent]


def test_write_needs_enable_flag(make_bridge):
    b = make_bridge(whitelist=[1497], enable_write=False)
    b._seen_from_can[1497] = time.time()
    assert b.on_write(1497, [500]) == set() and b.bus.sent == []


def test_write_accepts_valid_value(make_bridge):
    b = make_bridge(whitelist=[1497])
    b._seen_from_can[1497] = time.time()
    assert b.on_write(1497, [500]) == {1497}
    assert sets(b) == [(hb.ARB_WRITE, bytes([0x01, 0x46, 2, 0, 0x13, 0xBB, 0x01, 0xF4]))]


def test_write_list_type_is_one_byte(make_bridge):
    b = make_bridge(whitelist=[1478])
    b._seen_from_can[1478] = time.time()
    assert b.on_write(1478, [4]) == {1478}
    assert sets(b)[0][1] == bytes([0x01, 0x46, 1, 0, 0x0B, 0xEA, 0x04])


@pytest.mark.parametrize("reg,value,why", [
    (1477, 10, "nicht in der Whitelist"),
    (1497, 900, "ueber dem Maximum"),
    (1497, 50, "unter dem Minimum"),
    (1630, 500, "WEZ 2: kein gepruefter SET-Weg"),
    (28839, 100, "PS-Modul: kein gepruefter SET-Weg"),
    (27488, 1, "32-Bit-Register"),
    (27489, 1, "32-Bit-Register, zweites Wort"),
    (9999, 1, "unbekanntes Register"),
])
def test_write_rejections(make_bridge, reg, value, why):
    b = make_bridge(whitelist=[1497, 1630, 28839, 27488, 27489, 9999])
    for r in (1477, 1497, 1630, 28839, 27488, 27489):
        b._seen_from_can[r] = time.time()
    assert b.on_write(reg, [value]) == set(), why
    assert b.bus.sent == [], why


def test_write_blocked_until_register_was_read_from_can(make_bridge):
    b = make_bridge(whitelist=[1497])
    assert b.on_write(1497, [500]) == set() and b.bus.sent == []


def test_write_rate_limit(make_bridge):
    b = make_bridge(whitelist=[1497])
    b._seen_from_can[1497] = time.time()
    assert b.on_write(1497, [500]) == {1497}
    assert b.on_write(1497, [510]) == set()
    assert len(b.bus.sent) == 1


def test_multi_register_write_reports_only_accepted(make_bridge):
    b = make_bridge(whitelist=[1477, 1478])              # 1477 ist frei, hat aber keinen Wert vom CAN
    b._seen_from_can[1478] = time.time()
    assert b.on_write(1477, [1, 3]) == {1478}


def test_heating_request_zeroes_the_cooling_partner(make_bridge):
    b = make_bridge(whitelist=[1490, 19482])
    for r in (1490, 19482):
        b._seen_from_can[r] = time.time()
    assert b.on_write(1490, [350]) == {1490}
    s = sets(b)
    assert len(s) == 2
    assert s[1] == (hb.ARB_WRITE, bytes([0x01, 0x46, 1, 0, 0x1B, 0x87, 0, 0]))   # dp 7047 <- 0
    b.bus.sent.clear(); b._last_write.clear()
    assert b.on_write(1490, [0]) == {1490}               # 0 = keine Anforderung: erlaubt, ohne Partner-Write
    assert len(b.bus.sent) == 1


def test_ventilation_write_uses_its_own_id(make_bridge):
    b = make_bridge(whitelist=[23622])
    b._seen_from_can[23622] = time.time()
    assert b.on_write(23622, [2]) == {23622}
    assert sets(b)[0][0] == hb.ARB_HV_POLL


def test_broken_whitelist_fails_closed(make_bridge, tmp_path):
    b = make_bridge(whitelist=[1497])
    b._seen_from_can[1497] = time.time()
    open(hb.WHITELIST_FILE, "w").write("{kaputt")
    hb._wl_cache.update(mtime=None, set=None)
    assert hb.current_whitelist() == set()
    assert b.on_write(1497, [500]) == set()


def test_missing_whitelist_uses_builtin_list(make_bridge):
    make_bridge()
    assert hb.current_whitelist() is hb.WRITE_WHITELIST


# ---------- Pollen ----------
def test_targets_default(make_bridge):
    b = make_bridge()
    wez, hv = b.build_targets()
    arbs = {(a, r["reg"]) for a, r in wez}
    assert (hb.ARB_POLL, 1477) in arbs and (0x06E40802, 1610) in arbs
    assert [a for a, _ in hv] == [hb.ARB_HV_POLL]
    assert b._extra_targets == []
    assert 28839 not in b._poll_regs and 28840 not in b._poll_regs   # PS wird nicht gefragt -> kein "never"
    assert 27489 in b._poll_regs                                      # zweites Wort des 32-Bit-Paars zaehlt mit


def test_targets_with_extra_unit_and_system_ids(make_bridge):
    b = make_bridge(poll_units="143", wez_system_id=True)
    wez, hv = b.build_targets()
    assert (0x1FE00802, 1610) in {(a, r["reg"]) for a, r in wez}
    assert (hb.ARB_POLL, 1477) in {(a, r["reg"]) for a, r in wez}      # WEZ 1 bleibt bei msg_id 6
    assert sorted((a, r["reg"]) for a, r in b._extra_targets) == [(0x1FE0888F, 28839), (0x1FE0888F, 28840)]
    assert {28839, 28840} <= b._poll_regs


def test_poll_units_cannot_redirect_known_units(make_bridge):
    b = make_bridge(poll_units="1,2,520")
    b.build_targets()
    assert b._extra_targets == []


def run_sweeps(b, targets, alive_reg, sweeps):
    """Laesst poll_targets laufen, bis das lebende Ziel `sweeps`-mal gefragt wurde."""
    counts = {}
    class Bus:
        def send(self, msg):
            dp = (msg.data[4] << 8) | msg.data[5]
            counts[dp] = counts.get(dp, 0) + 1
            if counts.get(alive_reg, 0) >= sweeps:
                b._stop.set()
    b.bus = Bus()
    t = threading.Thread(target=b.poll_targets, args=(targets, 0.0, "wez"), daemon=True)
    t.start(); t.join(10)
    assert not t.is_alive()
    return counts


def test_silent_targets_are_polled_less_often(make_bridge):
    b = make_bridge(dead_skip=4)
    wez, _ = b.build_targets()
    targets = [(a, r) for a, r in wez if r["reg"] in (1497, 17326)]    # 1497 antwortet, 17326 nie
    assert [r["reg"] for _, r in targets] == [1497, 17326]             # das stumme Ziel steht am Ende
    b._seen_from_can[1497] = time.time()
    c = run_sweeps(b, targets, 5051, 12)
    assert c[5051] == 12
    assert c[999] == hb.DEAD_AFTER + 3            # Durchlauf 1-3 voll, danach nur 4, 8 und 12
    assert b._slow["wez"] == 1


def test_silent_target_returns_to_normal_once_it_answers(make_bridge):
    b = make_bridge(dead_skip=4)
    wez, _ = b.build_targets()
    targets = [(a, r) for a, r in wez if r["reg"] in (1497, 17326)]
    b._seen_from_can[1497] = b._seen_from_can[17326] = time.time()
    c = run_sweeps(b, targets, 5051, 12)
    assert c[999] == 12 and b._slow.get("wez", 0) == 0


def test_all_silent_means_keep_asking(make_bridge):
    b = make_bridge(dead_skip=4)
    wez, _ = b.build_targets()
    targets = [(a, r) for a, r in wez if r["reg"] in (1497, 17326)]
    c = run_sweeps(b, targets, 5051, 12)          # nichts antwortet (Anlage aus): nichts auslassen
    assert c[999] == 12


def test_dead_skip_off(make_bridge):
    b = make_bridge(dead_skip=0)
    wez, _ = b.build_targets()
    targets = [(a, r) for a, r in wez if r["reg"] in (1497, 17326)]
    b._seen_from_can[1497] = time.time()
    assert run_sweeps(b, targets, 5051, 12)[999] == 12


# ---------- Zustandsbericht / Cache ----------
def test_state_file_reports_never_and_frozen(make_bridge, tmp_path, monkeypatch):
    monkeypatch.setattr(hb, "STATE_FILE", str(tmp_path / "state.json"))
    b = make_bridge()
    b.build_targets()
    b._seen_from_can[1477] = time.time() - 10_000
    b._seen_from_can[27488] = time.time()
    b.write_state()
    st = json.load(open(hb.STATE_FILE))
    assert 1477 in st["frozen_regs"] and 17326 in st["never_regs"]
    assert 27489 not in st["never_regs"]          # Low-Wort erbt die Frische des High-Worts
    assert st["bus_reopens"] == 0 and st["slow_polled"] == {}


def test_state_file_marks_display_gated(make_bridge, tmp_path, monkeypatch):
    # Issue #1: JAZ/el. Energie WEZ 1 kommen erst nach Display-Abfrage -> eigene Kennzeichnung
    monkeypatch.setattr(hb, "STATE_FILE", str(tmp_path / "state.json"))
    b = make_bridge()
    b.build_targets()
    b.write_state()
    st = json.load(open(hb.STATE_FILE))
    gated = set(st["display_gated_regs"])
    assert gated <= set(st["never_regs"])
    assert 17326 not in gated
    for a in gated:
        r = b.regmap.by_reg[a]
        assert (r["fg"], r["fn"], r["dp"]) in hb.DISPLAY_GATED_DP
    jaz = [a for a in b._poll_regs if (b.regmap.by_reg[a].get("fg"), b.regmap.by_reg[a].get("fn"),
                                        b.regmap.by_reg[a].get("dp")) == (10, 1, 23008)]
    assert all(a in gated for a in jaz)


def test_cache_roundtrip_does_not_count_as_seen(make_bridge, tmp_path, monkeypatch):
    monkeypatch.setattr(hb, "CACHE_FILE", str(tmp_path / "cache.json"))
    b = make_bridge()
    b.handle_frame(answer(1, 0, 0, 0, b"\x00\x32"))
    assert b.save_cache() == 1
    b2 = make_bridge(whitelist=[1477])
    assert b2.load_cache() == 1 and b2.block.values[1477] == 0x32
    assert 1477 not in b2._seen_from_can          # Schreibsperre bleibt, bis der CAN selbst antwortet


# ---------- Modbus-Filter ----------
def test_ip_filter():
    nets = hb._nets("127.0.0.1, 192.0.2.0/24")
    assert hb._ip_allowed("192.0.2.20", nets) and hb._ip_allowed("::ffff:192.0.2.20", nets)
    assert not hb._ip_allowed("198.51.100.20", nets) and not hb._ip_allowed("unsinn", nets)
