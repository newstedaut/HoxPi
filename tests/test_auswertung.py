"""Analysis page: house line, measured heat-pump map and the heating / hot-water split, all from the owner's own data."""
import importlib, json, os, sys, time
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "dashboard"), os.path.join(ROOT, "common")]
import verlauf_module as am

STEP = 300
DAY = 86400
T0 = int(time.mktime((2026, 11, 1, 0, 0, 0, 0, 0, -1)))     # local midnight


def sample(ts, out=0.0, flow=35.0, th=0.0, el=0.0, ww=0):
    return {"ts": ts, "out": out, "flow": flow, "th": th, "el": el, "ww": ww}


def day_of(i, out, th, el, ww_hours=0, flow=35.0):
    """One full day: constant outdoor temperature and heating power, optionally hot-water charging at the start."""
    rows = []
    for k in range(DAY // STEP):
        is_ww = k < ww_hours * 12
        rows.append(sample(T0 + i * DAY + k * STEP, out, 55.0 if is_ww else flow,
                           9.0 if is_ww else th, 3.0 if is_ww else el, 1 if is_ww else 0))
    return rows


def test_a_day_is_split_into_heating_and_hot_water():
    d = am.daily(day_of(0, 2.0, 4.0, 1.0, ww_hours=2))
    assert len(d) == 1
    assert d[0]["heat_th_kwh"] == pytest.approx(4.0 * 22) and d[0]["heat_el_kwh"] == pytest.approx(1.0 * 22)
    assert d[0]["ww_th_kwh"] == pytest.approx(18.0) and d[0]["ww_el_kwh"] == pytest.approx(6.0)
    assert d[0]["out"] == pytest.approx(2.0)


def test_days_with_gaps_are_left_out():
    rows = day_of(0, 2.0, 4.0, 1.0)[: (DAY // STEP) // 2]     # half a day only
    assert am.daily(rows) == []


def test_house_line_recovers_slope_and_heating_limit():
    rows = []
    for i, out in enumerate(range(-8, 12)):                    # 20 days, -8 .. +11 degC
        p = 0.160 * (16.0 - out)                               # 160 W/K, heating limit 16 degC
        rows += day_of(i, float(out), p, p / 4)
    h = am.house_line(am.daily(rows))
    assert h["ok"] is True
    assert h["w_per_k"] == pytest.approx(160, abs=1) and h["limit_c"] == pytest.approx(16.0, abs=0.1)
    assert h["load_kw"]["-15"] == pytest.approx(0.160 * 31, abs=0.05)
    assert h["r"] < -0.99 and h["days"] == 17                  # only clear heating days (mean of 8 degC or less)
    assert h["load_pm_kw"]["-15"] == pytest.approx(0.0, abs=0.01)   # a perfect line leaves no doubt


def test_house_line_says_so_when_there_is_too_little_data():
    rows = []
    for i in range(5):
        rows += day_of(i, 3.0 + i * 0.2, 2.0, 0.5)
    h = am.house_line(am.daily(rows))
    assert h["ok"] is False and h["grund"]


def test_house_line_rejects_a_rising_line():
    rows = []
    for i, out in enumerate(range(-8, 12)):
        rows += day_of(i, float(out), 1.0 + 0.1 * (out + 8), 0.5)   # more heat on warmer days: not a house
    assert am.house_line(am.daily(rows))["ok"] is False


def test_map_cell_is_energy_weighted_and_needs_enough_hours():
    rows = []
    rows.append(sample(T0, 0.4, 24.0, 2.0, 1.5))               # first minutes of the run: part standstill, not a field
    for k in range(1, 73):                                     # 6 h at 0 degC / 35 degC: COP 4
        rows.append(sample(T0 + k * STEP, 0.4, 34.0, 8.0, 2.0))
    rows.append(sample(T0 + 73 * STEP, 0.4, 36.0, 3.0, 1.5))   # last minutes of the run
    for k in range(74, 86):                                    # standstill does not count as operation
        rows.append(sample(T0 + k * STEP, 0.0, 30.0, 0.0, 0.02))
    for k in range(86, 100):                                   # 1 h inside a run at -10 / 45: too short to count
        rows.append(sample(T0 + k * STEP, -9.0, 46.0, 9.0, 4.5))
    m = am.perf_map(rows)
    assert [(c["out"], c["flow"]) for c in m] == [(0, 35)]
    assert m[0]["cop"] == pytest.approx(4.0) and m[0]["hours"] == pytest.approx(6.0)
    assert m[0]["th_max_kw"] == pytest.approx(8.0) and m[0]["th_min_kw"] == pytest.approx(8.0)


def test_month_table_adds_up():
    rows = day_of(0, 2.0, 4.0, 1.0, ww_hours=2) + day_of(1, 2.0, 4.0, 1.0, ww_hours=2)
    mo = am.monthly(am.daily(rows))
    assert len(mo) == 1 and mo[0]["monat"] == "2026-11" and mo[0]["tage"] == 2
    assert mo[0]["heat_el_kwh"] == pytest.approx(44.0) and mo[0]["ww_cop"] == pytest.approx(3.0)
    assert mo[0]["heat_cop"] == pytest.approx(4.0)


def test_eos_profile_has_the_shape_eos_expects():
    cells = [{"out": 0, "flow": 35, "cop": 4.0, "hours": 10, "th_max_kw": 9.0, "th_min_kw": 6.0},
             {"out": -5, "flow": 35, "cop": 3.4, "hours": 5, "th_max_kw": 10.0, "th_min_kw": 7.0}]
    p = am.eos_profile(cells, "Hoval UltraSource B comfort C (17)")
    assert p["heat_pump_type"] == "air_to_water" and p["profile_id"] == "hoval_ultrasource_b_comfort_c_17_measured"
    assert p["provenance"]["quality"] == "measured" and "HoxPi" in p["provenance"]["source"]
    assert {"outdoor_temperature_c": 0.0, "delivery_temperature_c": 35.0, "cop": 4.0} in p["cop_points"]
    assert {"outdoor_temperature_c": -5.0, "delivery_temperature_c": 35.0, "thermal_power_w": 10000.0} in p["thermal_max_points"]
    assert len(p["thermal_min_points"]) == 2 and p["cop_includes_defrost"] is True
    assert all(isinstance(v, float) for pt in p["cop_points"] for v in pt.values())     # EOS validates strictly
    assert am.eos_profile([], "x") is None


def test_series_are_joined_and_broken_values_dropped():
    raw = {"out": {T0: 1.0, T0 + STEP: 2.0, T0 + 2 * STEP: float("nan")},
           "flow": {T0: 35.0, T0 + STEP: 36.0, T0 + 2 * STEP: 35.0},
           "th": {T0: 5.0, T0 + STEP: -1.0, T0 + 2 * STEP: 5.0}, "el": {T0: 1.0, T0 + STEP: 1.0, T0 + 2 * STEP: 1.0},
           "ww": {T0: 0.0}}
    rows = am.join(raw)
    assert [r["ts"] for r in rows] == [T0, T0 + STEP]           # the nan row is gone
    assert rows[1]["th"] == 0.0 and rows[1]["ww"] == 0          # negative power counts as none; missing status = no charge


def test_api_answers_even_when_the_history_database_is_down(monkeypatch):
    def boom(*a, **k):
        raise OSError("connection refused")
    monkeypatch.setattr(am, "fetch_all", boom)
    am._cache.clear()
    st, body, ct, _ = am.auswertung_api({"days": ["30"]})
    d = json.loads(body)
    assert st == 200 and d["ok"] is False and "connection refused" in d["fehler"]


def test_api_delivers_analysis_and_the_eos_download(monkeypatch):
    rows = []
    for i, out in enumerate(range(-8, 12)):
        p = 0.160 * (16.0 - out)
        rows += day_of(i, float(out), max(p, 2.0), max(p, 2.0) / 4)
    monkeypatch.setattr(am, "fetch_all", lambda days: rows)
    am._cache.clear()
    st, body, ct, hdr = am.auswertung_api({"days": ["90"]})
    d = json.loads(body)
    assert d["ok"] and d["haus"]["ok"] and d["kennfeld"] and d["monate"] and d["tage"]
    st, body, ct, hdr = am.auswertung_api({"days": ["90"], "eos": ["1"], "name": ["Hoval Test"]})
    assert "attachment" in hdr.get("Content-Disposition", "")
    assert json.loads(body)["profile_id"] == "hoval_test_measured"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_page_names_and_thanks_the_eos_project(lang):
    page = am.auswertung_page(lang)
    assert "Andreas Schmitz" in page and "Akkudoktor" in page and "github.com/Akkudoktor-EOS/EOS" in page
    assert "/api/auswertung" in page and "eos=1" in page


def test_page_is_wired_into_the_dashboard_without_a_new_program_file():
    """Self-update only replaces files that already exist on the Pi, so the analysis lives in the history module."""
    read = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()
    hs = read("dashboard/hoval_status.py")
    assert '"/auswertung"' in hs and "/api/auswertung" in hs and "auswertung_page" in hs
    assert not os.path.exists(os.path.join(ROOT, "dashboard", "auswertung_module.py"))


def test_scattered_days_give_an_honest_margin():
    import random
    random.seed(3)
    rows = []
    for i, out in enumerate([-3, -2, -1, 0, 1, 2, 3, 4, 5, 6, 7, 8]):
        p = 0.160 * (16.0 - out) + random.uniform(-0.5, 0.5)
        rows += day_of(i, float(out), p, p / 4)
    h = am.house_line(am.daily(rows))
    assert h["ok"] and h["load_pm_kw"]["-15"] > h["load_pm_kw"]["-5"] > 0      # further from the data = less certain
