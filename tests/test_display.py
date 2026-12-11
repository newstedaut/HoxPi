"""Display page: configurable heating-circuit name and the full-screen mode (same page, no extra route)."""
import importlib, json, os, sys
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "dashboard"), os.path.join(ROOT, "common")]


@pytest.fixture
def dm(tmp_path, monkeypatch):
    monkeypatch.setenv("HOXPI_PANEL_DIR", str(tmp_path))
    monkeypatch.setenv("HOXPI_BRIDGE_DIR", str(tmp_path))
    import display_module
    m = importlib.reload(display_module)
    m._tmp = tmp_path
    yield m
    monkeypatch.undo()
    importlib.reload(display_module)


def test_heating_circuit_name_defaults_to_generic(dm):
    assert dm.display_api({})["home"]["hk_name"] == "Heizkreis 1"


def test_heating_circuit_name_comes_from_the_panel_settings(dm):
    (dm._tmp / "config.json").write_text(json.dumps({"hk_name": "  Untergeschoss  "}), encoding="utf-8")
    assert dm.display_api({})["home"]["hk_name"] == "Untergeschoss"


@pytest.mark.parametrize("bad", ["", "   ", 7, None, ["x"], "x" * 200])
def test_unusable_names_fall_back_or_are_cut(dm, bad):
    (dm._tmp / "config.json").write_text(json.dumps({"hk_name": bad}), encoding="utf-8")
    name = dm.display_api({})["home"]["hk_name"]
    assert name == "Heizkreis 1" or (isinstance(bad, str) and bad.strip() and len(name) <= 28)


def test_page_has_a_full_screen_switch_and_no_second_page(dm):
    page = dm.display_page("de")
    assert 'id="fsBtn"' in page and "#voll" in page and "requestFullscreen" in page
    assert "align-items:flex-start" in page          # the frame must not be squeezed when the page is scaled down


def test_humidity_is_read_from_the_extract_air_datapoint(dm):
    """HomeVent reports the humidity of the extract air on 50/0/37600; 40652 never carried a value."""
    import time
    vals = {"50_0_37600": {"fg": 50, "fn": 0, "dp": 37600, "val": 58, "ts": time.time()}}
    (dm._tmp / "page_values.json").write_text(json.dumps(vals), encoding="utf-8")
    f = dm.display_api({})["home"]["feuchte"]
    assert f["v"] == 58 and f["alt"] is False


def test_console_icons_do_not_inherit_the_chart_margins(dm):
    """The dashboard centres charts with svg{margin:auto}; in the console that tears icon and value apart."""
    assert ".tte-wrap svg{margin:0" in dm.display_page("de")
