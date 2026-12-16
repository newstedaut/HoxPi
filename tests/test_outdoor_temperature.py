"""AF1 and HomeVent intake temperature must retain -0.1 °C across zero."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / sub) for sub in ("dashboard", "exporter", "common")]
import hoval_status as dashboard
import hoval_exporter as exporter


@pytest.mark.parametrize("reg", [1477, 23632])
@pytest.mark.parametrize("word,expected", [(65534, "-0,2"), (65535, "-0,1"), (0, "0,0"), (1, "0,1")])
def test_display_crosses_zero(reg, word, expected):
    row = dict(reg=reg, unit="°C", decimal=1, type="S16")
    assert dashboard.fmt(word, "°C", 1, True, reg) == (expected+" °C", "val")
    assert dashboard.decode_reg(row, word) == (expected+" °C", False)


def test_missing_values():
    for reg, word, signed in [(1477, 32768, True), (23632, 32768, True),
                              (1535, 65535, True), (1477, 65535, False)]:
        assert dashboard.fmt(word, "°C", 1, signed, reg)[1] == "muted"
        row = dict(reg=reg, unit="°C", decimal=1, type="S16" if signed else "U16")
        assert dashboard.decode_reg(row, word)[1]
    assert dashboard.fmt(65535, "°C", 1, True)[1] == "muted"


@pytest.mark.parametrize("word", [65535, 32768, None])
def test_exporter(monkeypatch, word):
    def fake_read(addr, words=1):
        if addr in (1477, 23632, 1500) and word is not None:
            return [word]
        return None
    monkeypatch.setattr(exporter, "rd", fake_read)
    lines = exporter.metrics().splitlines()
    for name in ("hoval_aussentemp_c", "hoval_kwl_temp_aussenluft_c"):
        assert [x for x in lines if x.startswith(name+" ")] == (
            [name+" -0.1"] if word == 65535 else [])
    assert not any(x.startswith("hoval_ww_ist_c ") for x in lines)
