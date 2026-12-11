#!/usr/bin/env python3
"""Standalone-Modul: verlauf_page() und verlauf_api_handler()
Wird von hoval_status.py importiert über:
  from verlauf_module import verlauf_page, verlauf_api_handler
"""
import json, re, time

PROM = "http://127.0.0.1:9090"

METRICS = [
    ("hoval_vorlauf_c",      "Vorlauf °C",   "Flow °C",     "#e2001a"),
    ("hoval_ruecklauf_c",    "Rücklauf °C", "Return °C","#c2185b"),
    ("hoval_aussentemp_c",   "Außentemp °C","Outdoor °C","#41bdf5"),
    ("hoval_ww_ist_c",       "WW-Ist °C",    "DHW actual °C","#ff9800"),
    ("hoval_p_el_kw",        "Leistung el. kW",   "Power el. kW",    "#555"),
    ("hoval_p_th_kw",        "Leistung th. kW",   "Power th. kW",    "#69b41e"),
    ("hoval_cop",            "COP",               "COP",             "#9c27b0"),
    ("hoval_modulation_pct", "Modulation %",      "Modulation %",    "#607d8b"),
]


def verlauf_api_handler(q):
    """Gibt (status, body_bytes, content_type) zurück."""
    import urllib.request as ur
    metric = (q.get("metric", [""])[0] or "").strip()
    if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', metric):
        return 400, b'{"error":"bad metric"}', "application/json"
    hours = max(1, min(720, int(q.get("hours", ["24"])[0])))
    end   = int(time.time())
    start = end - hours * 3600
    step  = max(60, hours * 3600 // 300)
    url   = f"{PROM}/api/v1/query_range?query={metric}&start={start}&end={end}&step={step}"
    try:
        with ur.urlopen(url, timeout=5) as r:
            raw = r.read()
        return 200, raw, "application/json"
    except Exception as e:
        return 502, json.dumps({"error": str(e)}).encode(), "application/json"


def verlauf_page(lang="de"):
    """Gibt HTML-Body-String zurück (lang = "de" | "en")."""
    en = (lang == "en")
    metrics_js = json.dumps([
        {"m": m, "label": (len_ if en else lde), "color": col}
        for m, lde, len_, col in METRICS
    ])
    t_title = "History" if en else "Verlauf"
    t_sub = ("Temperatures, power and COP of the last 24&nbsp;h / 7&nbsp;days / 30&nbsp;days." if en
             else "Temperaturen, Leistung und COP der letzten 24&nbsp;h / 7&nbsp;Tage / 30&nbsp;Tage.")
    j_nodata = "No data" if en else "Keine Daten"
    j_loading = "Loading data\u2026" if en else "Lade Daten\u2026"
    j_updated = "Updated: " if en else "Aktualisiert: "
    j_error = "Error: " if en else "Fehler: "
    return f"""<h1>&#128200; {t_title}</h1>
<p style="color:#6c7787;margin:.2rem 0 1.2rem">{t_sub}</p>

<div style="display:flex;gap:.5rem;margin-bottom:1.2rem;flex-wrap:wrap">
  <button onclick="vload(24)"  id="b24"  class="rbtn act">24 h</button>
  <button onclick="vload(168)" id="b168" class="rbtn">7 d</button>
  <button onclick="vload(720)" id="b720" class="rbtn">30 d</button>
</div>

<style>
.rbtn{{padding:.4rem 1.1rem;border:2px solid #dde2ec;border-radius:8px;background:#fff;
      cursor:pointer;font-weight:600;font-size:.92rem;color:#555;transition:all .15s}}
.rbtn.act{{border-color:#e2001a;background:#e2001a;color:#fff}}
.vgraph{{background:#fff;border-radius:12px;box-shadow:0 1px 4px #0001;
         padding:1rem 1.2rem 1.2rem;margin-bottom:1rem}}
.vgraph h3{{margin:0 0 .6rem;font-size:1rem;color:#1c2531}}
svg.vchart text{{font-family:system-ui,sans-serif;font-size:11px;fill:#6c7787}}
</style>

<div id="vcharts"></div>
<div id="vstat" style="color:#aaa;font-size:.85rem;margin-top:.5rem"></div>

<script>
var VMETRICS={metrics_js};
var vcur=24;
function vfmt(ts,hours){{
  var d=new Date(ts*1000);
  if(hours<=24) return d.getHours().toString().padStart(2,'0')+':'+d.getMinutes().toString().padStart(2,'0');
  return (d.getDate()).toString().padStart(2,'0')+'.'+(d.getMonth()+1).toString().padStart(2,'0')+' '+d.getHours().toString().padStart(2,'0')+'h';
}}
function vdraw(area,values,color,hours){{
  if(!values||values.length<2){{area.innerHTML='<span style="color:#aaa;font-size:.85rem">{j_nodata}</span>';return;}}
  var W=Math.max(300,area.getBoundingClientRect().width||600),H=130;
  var PADl=42,PADr=10,PADt=8,PADb=26;
  var iW=W-PADl-PADr,iH=H-PADt-PADb;
  var nums=values.map(function(v){{return parseFloat(v[1]);}}).filter(Number.isFinite);
  var mn=Math.min.apply(null,nums),mx=Math.max.apply(null,nums),rng=mx-mn||1;
  mn-=rng*.05;mx+=rng*.05;rng=mx-mn;
  var ts0=parseFloat(values[0][0]),ts1=parseFloat(values[values.length-1][0]),tsR=ts1-ts0||1;
  function px(ts){{return PADl+((parseFloat(ts)-ts0)/tsR)*iW;}}
  function py(v) {{return PADt+iH-((parseFloat(v)-mn)/rng)*iH;}}
  var pts=values.map(function(v){{return px(v[0]).toFixed(1)+','+py(v[1]).toFixed(1);}}).join(' ');
  var ticks='',xticks='';
  for(var i=0;i<=4;i++){{
    var tv=mn+rng*i/4,ty=py(tv).toFixed(1);
    ticks+='<line x1="'+PADl+'" x2="'+(PADl+iW)+'" y1="'+ty+'" y2="'+ty+'" stroke="#eee" stroke-width="1"/>';
    ticks+='<text x="'+(PADl-4)+'" y="'+(parseFloat(ty)+3.5).toFixed(1)+'" text-anchor="end">'+tv.toFixed(1)+'</text>';
  }}
  for(var j=0;j<=4;j++){{
    var xts=ts0+tsR*j/4,xpx=(PADl+j/4*iW).toFixed(1);
    xticks+='<text x="'+xpx+'" y="'+(H-6)+'" text-anchor="middle">'+vfmt(xts,hours)+'</text>';
  }}
  var last=nums[nums.length-1];
  area.innerHTML='<svg class="vchart" width="'+W+'" height="'+H+'" viewBox="0 0 '+W+' '+H+'">'
    +ticks+xticks
    +'<polyline points="'+pts+'" fill="none" stroke="'+color+'" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/>'
    +'<text x="'+(W-PADr)+'" y="'+(PADt+11)+'" text-anchor="end" font-weight="700" fill="'+color+'" font-size="12">'+last.toFixed(2)+'</text>'
    +'</svg>';
}}
function vload(hours){{
  vcur=hours;
  ['b24','b168','b720'].forEach(function(id){{document.getElementById(id).classList.remove('act');}});
  document.getElementById(hours===24?'b24':hours===168?'b168':'b720').classList.add('act');
  var box=document.getElementById('vcharts');
  box.innerHTML='';
  document.getElementById('vstat').textContent='{j_loading}';
  var done=0;
  VMETRICS.forEach(function(m){{
    var wrap=document.createElement('div');wrap.className='vgraph';
    var h3=document.createElement('h3');h3.textContent=m.label;wrap.appendChild(h3);
    var area=document.createElement('div');area.style.width='100%';wrap.appendChild(area);
    box.appendChild(wrap);
    fetch('/api/verlauf_data?metric='+m.m+'&hours='+hours)
      .then(function(r){{return r.json();}})
      .then(function(d){{
        var res=d.data&&d.data.result&&d.data.result[0];
        vdraw(area,res?res.values:null,m.color,hours);
        if(++done===VMETRICS.length) document.getElementById('vstat').textContent='{j_updated}'+new Date().toLocaleTimeString();
      }})
      .catch(function(e){{area.textContent='{j_error}'+e;done++;}});
  }});
}}
window.addEventListener('load',function(){{vload(24);}});
window.addEventListener('resize',function(){{vload(vcur);}});
</script>"""


# ====================================================================================================
# Auswertung (/auswertung): Haus-Kennlinie, gemessenes Kennfeld der Waermepumpe, Heizen/Warmwasser.
# Alles aus den eigenen Messwerten in Prometheus; keine Hausautomation noetig.
# Steht in diesem Modul, weil das Selbstupdate nur Dateien ersetzt, die es auf dem Pi schon gibt.
#
# Die Idee, das Kennfeld aus Messdaten zu bilden und einer Planung bereitzustellen, und das Format der
# Ausgabe (HeatPumpProfile) stammen aus Akkudoktor-EOS von Dr. Andreas Schmitz
# (https://github.com/Akkudoktor-EOS/EOS, Apache-2.0). Danke! Es wurde kein Code uebernommen.
# ====================================================================================================
import math

STEP = 300                              # s; Raster der Auswertung
AUSW_METRICS = {"out": "hoval_aussentemp_c", "flow": "hoval_vorlauf_c", "th": "hoval_p_th_kw",
                "el": "hoval_p_el_kw", "ww": "hoval_ww_status"}
RUN_EL_KW = 0.3                         # darueber gilt der Verdichter als laufend
MIN_CELL_H = 5.0                        # ein Kennfeld-Feld braucht so viele Betriebsstunden
# Kennlinie nur aus klaren Heiztagen: naeher an der Heizgrenze heizt die Sonne mit und die Punkte liegen nicht mehr auf einer Geraden
MIN_DAYS, MIN_SPAN_K, MAX_OUT_C = 10, 5.0, 8.0
EOS_URL = "https://github.com/Akkudoktor-EOS/EOS"
_cache = {}                             # days -> (ts, result)
CACHE_S = 1800


def _prom_range(query, start, end, step=STEP):
    """{ts: value} of the first series of a Prometheus range query."""
    import urllib.request as ur
    from urllib.parse import urlencode
    url = PROM + "/api/v1/query_range?" + urlencode({"query": query, "start": start, "end": end, "step": step})
    with ur.urlopen(url, timeout=25) as r:
        d = json.loads(r.read().decode("utf-8"))
    if d.get("status") != "success":
        raise ValueError(str(d.get("error", "Prometheus: keine Antwort"))[:120])
    res = d.get("data", {}).get("result") or []
    out = {}
    for ts, v in (res[0].get("values") or []) if res else []:
        try:
            out[int(float(ts))] = float(v)
        except (TypeError, ValueError):
            continue
    return out


def fetch_all(days):
    """5-minute means of the last <days> days, joined to rows (see join)."""
    end = int(time.time()) // STEP * STEP
    start = end - int(days) * 86400
    raw = {k: {} for k in AUSW_METRICS}
    for k, metric in AUSW_METRICS.items():
        q = ("max_over_time(%s[5m])" if k == "ww" else "avg_over_time(%s[5m])") % metric
        t = start
        while t < end:                                  # Prometheus liefert hoechstens 11000 Punkte je Abfrage
            e = min(end, t + 30 * 86400 - STEP)
            raw[k].update(_prom_range(q, t, e))
            t = e + STEP
    return join(raw)


def _num(v):
    return v if isinstance(v, (int, float)) and math.isfinite(v) else None


def join(raw):
    """One row per time step that has outdoor temperature and both powers; broken values are dropped."""
    rows = []
    for ts in sorted(raw.get("out", {})):
        out, th, el = _num(raw["out"].get(ts)), _num(raw.get("th", {}).get(ts)), _num(raw.get("el", {}).get(ts))
        if out is None or th is None or el is None:
            continue
        ww = _num(raw.get("ww", {}).get(ts))
        rows.append({"ts": ts, "out": out, "flow": _num(raw.get("flow", {}).get(ts)),
                     "th": max(0.0, th), "el": max(0.0, el), "ww": 1 if ww and ww > 0 else 0})
    return rows


def daily(rows):
    """Per local day: mean outdoor temperature and the energy for heating and for hot water (kWh)."""
    days = {}
    for r in rows:
        days.setdefault(time.strftime("%Y-%m-%d", time.localtime(r["ts"])), []).append(r)
    out = []
    h = STEP / 3600.0
    for tag in sorted(days):
        rs = days[tag]
        if len(rs) < 0.9 * 86400 / STEP:                # Tage mit Luecken wuerden die Kennlinie verfaelschen
            continue
        heat = [r for r in rs if not r["ww"]]
        ww = [r for r in rs if r["ww"]]
        d = {"tag": tag, "out": sum(r["out"] for r in rs) / len(rs),
             "heat_th_kwh": sum(r["th"] for r in heat) * h, "heat_el_kwh": sum(r["el"] for r in heat) * h,
             "ww_th_kwh": sum(r["th"] for r in ww) * h, "ww_el_kwh": sum(r["el"] for r in ww) * h}
        d["heat_kw"] = d["heat_th_kwh"] / (len(rs) * h)
        out.append(d)
    return out


def house_line(days):
    """Straight line 'mean heating power over mean outdoor temperature' of the heating days."""
    pts = [(d["out"], d["heat_kw"] * 1000.0) for d in days if d["out"] <= MAX_OUT_C]
    res = {"ok": False, "days": len(pts), "punkte": [[round(x, 1), round(y / 1000.0, 2)] for x, y in pts]}
    if len(pts) < MIN_DAYS:
        res["grund"] = "zu_wenig_tage"
        return res
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    if max(xs) - min(xs) < MIN_SPAN_K:
        res["grund"] = "zu_wenig_spanne"
        return res
    n = len(pts)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    sxy = sum((x - mx) * (y - my) for x, y in pts)
    m = sxy / sxx
    b = my - m * mx
    if m >= 0 or syy == 0:
        res["grund"] = "kein_zusammenhang"
        return res
    # Unsicherheit der Geraden an der Stelle t (2 Standardfehler): waechst, je weiter t unter dem kaeltesten Messtag liegt
    sd = math.sqrt(max(0.0, sum((y - (m * x + b)) ** 2 for x, y in pts)) / (n - 2))
    pm = lambda t: 2.0 * sd * math.sqrt(1.0 / n + (t - mx) ** 2 / sxx)
    res.update(ok=True, w_per_k=round(-m, 1), limit_c=round(-b / m, 1), r=round(sxy / math.sqrt(sxx * syy), 3),
               out_min=round(min(xs), 1), out_max=round(max(xs), 1),
               load_kw={str(t): round(max(0.0, m * t + b) / 1000.0, 2) for t in (-5, -10, -15)},
               load_pm_kw={str(t): round(pm(t) / 1000.0, 2) for t in (-5, -10, -15)})
    return res


def _bin5(v):
    return int(math.floor(v / 5.0 + 0.5) * 5)


def _pct(vals, p):
    s = sorted(vals)
    return s[min(len(s) - 1, max(0, int(math.ceil(p / 100.0 * len(s))) - 1))]


def perf_map(rows):
    """Measured map: per outdoor/flow temperature field the energy-weighted COP and the range of heat output.

    Only time steps inside a run count (the step before and the one after are running too): the first and the
    last minutes of a run are part standstill and would show up as fields of their own with made-up values.
    """
    run = [r for r in rows if r["el"] >= RUN_EL_KW and r["flow"] is not None]
    ts_run = {r["ts"] for r in run}
    cells = {}
    for r in run:
        if r["ts"] - STEP not in ts_run or r["ts"] + STEP not in ts_run:
            continue
        c = cells.setdefault((_bin5(r["out"]), _bin5(r["flow"])), {"n": 0, "th": 0.0, "el": 0.0, "vals": []})
        c["n"] += 1
        c["th"] += r["th"]
        c["el"] += r["el"]
        if r["th"] > 0:
            c["vals"].append(r["th"])
    out = []
    for (o, f), c in sorted(cells.items()):
        hours = c["n"] * STEP / 3600.0
        if hours < MIN_CELL_H or c["el"] <= 0 or not c["vals"]:
            continue
        cop = c["th"] / c["el"]
        if not 1.0 <= cop <= 9.0:
            continue
        out.append({"out": o, "flow": f, "cop": round(cop, 2), "hours": round(hours, 1),
                    "th_max_kw": round(_pct(c["vals"], 95), 2), "th_min_kw": round(_pct(c["vals"], 10), 2)})
    return out


def monthly(days):
    mo = {}
    for d in days:
        m = mo.setdefault(d["tag"][:7], {"monat": d["tag"][:7], "tage": 0, "out": 0.0, "heat_th_kwh": 0.0,
                                         "heat_el_kwh": 0.0, "ww_th_kwh": 0.0, "ww_el_kwh": 0.0})
        m["tage"] += 1
        m["out"] += d["out"]
        for k in ("heat_th_kwh", "heat_el_kwh", "ww_th_kwh", "ww_el_kwh"):
            m[k] += d[k]
    out = []
    for k in sorted(mo):
        m = mo[k]
        m["out"] = round(m["out"] / m["tage"], 1)
        m["heat_cop"] = round(m["heat_th_kwh"] / m["heat_el_kwh"], 2) if m["heat_el_kwh"] > 0 else None
        m["ww_cop"] = round(m["ww_th_kwh"] / m["ww_el_kwh"], 2) if m["ww_el_kwh"] > 0 else None
        for kk in ("heat_th_kwh", "heat_el_kwh", "ww_th_kwh", "ww_el_kwh"):
            m[kk] = round(m[kk], 1)
        out.append(m)
    return out


def eos_profile(cells, name, zeitraum=""):
    """The measured map as a heat-pump profile in the format of Akkudoktor-EOS (HeatPumpProfile)."""
    if not cells:
        return None
    pid = re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", (name or "heat pump").lower())).strip("_") or "heat_pump"
    co = lambda c: {"outdoor_temperature_c": float(c["out"]), "delivery_temperature_c": float(c["flow"])}
    hours = sum(c["hours"] for c in cells)
    return {
        "profile_id": pid + "_measured",
        "heat_pump_type": "air_to_water",
        "cop_points": [dict(co(c), cop=float(c["cop"])) for c in cells],
        "thermal_max_points": [dict(co(c), thermal_power_w=float(c["th_max_kw"]) * 1000.0) for c in cells],
        "thermal_min_points": [dict(co(c), thermal_power_w=float(min(c["th_min_kw"], c["th_max_kw"])) * 1000.0) for c in cells],
        "cop_includes_defrost": True,
        "provenance": {
            "source": ("HoxPi field measurement (https://github.com/newstedaut/HoxPi), %s, %.0f h of operation%s"
                       % (name or "heat pump", hours, (", " + zeitraum) if zeitraum else "")),
            "quality": "measured",
            "electric_power_basis": "unspecified",
            "assumptions": [
                "Values are 5-minute means of the controller's own heat and power readings, grouped in 5 K fields.",
                "COP is energy-weighted over all operation in a field, including defrosting and part load.",
                "thermal_max_points and thermal_min_points are the range observed in the field (95th / 10th percentile), not the rated limits of the unit.",
                "delivery_temperature_c is the flow temperature of the heat generator.",
            ],
        },
    }


def _analyse(days):
    rows = fetch_all(days)
    if not rows:
        return {"ok": False, "fehler": "keine_daten"}
    dl = daily(rows)
    tot = {k: round(sum(d[k] for d in dl), 1) for k in ("heat_th_kwh", "heat_el_kwh", "ww_th_kwh", "ww_el_kwh")}
    tot["heat_cop"] = round(tot["heat_th_kwh"] / tot["heat_el_kwh"], 2) if tot["heat_el_kwh"] > 0 else None
    tot["ww_cop"] = round(tot["ww_th_kwh"] / tot["ww_el_kwh"], 2) if tot["ww_el_kwh"] > 0 else None
    el = tot["heat_el_kwh"] + tot["ww_el_kwh"]
    tot["ww_anteil_strom_pct"] = round(100.0 * tot["ww_el_kwh"] / el) if el > 0 else None
    fmt = lambda ts: time.strftime("%Y-%m-%d", time.localtime(ts))
    return {"ok": True, "zeitraum_tage": days, "von": fmt(rows[0]["ts"]), "bis": fmt(rows[-1]["ts"]),
            "tage": len(dl), "haus": house_line(dl), "kennfeld": perf_map(rows), "monate": monthly(dl),
            "summe": tot, "stand": time.strftime("%Y-%m-%d %H:%M")}


def auswertung_api(q):
    """(status, body, content_type, extra_headers). ?days=30|90|365, ?eos=1&name=... = profile download."""
    try:
        days = max(7, min(400, int((q.get("days") or ["90"])[0])))
    except (TypeError, ValueError):
        days = 90
    hit = _cache.get(days)
    if hit and time.time() - hit[0] < CACHE_S:
        res = hit[1]
    else:
        try:
            res = _analyse(days)
        except Exception as e:                           # Prometheus aus, Zeitueberschreitung ...: Seite bleibt bedienbar
            res = {"ok": False, "fehler": (str(e) or type(e).__name__)[:160]}
        if res.get("ok"):
            _cache[days] = (time.time(), res)
    js = "application/json; charset=utf-8"
    if (q.get("eos") or [""])[0] == "1":
        name = ((q.get("name") or [""])[0] or "Hoval heat pump").strip()[:60]
        prof = eos_profile(res.get("kennfeld") or [], name, "%s..%s" % (res.get("von", ""), res.get("bis", ""))) if res.get("ok") else None
        if not prof:
            return 404, json.dumps({"error": "no measured map yet"}).encode(), js, {}
        return (200, json.dumps(prof, indent=1, ensure_ascii=False).encode("utf-8"), js,
                {"Content-Disposition": 'attachment; filename="%s.json"' % prof["profile_id"]})
    return 200, json.dumps(res, ensure_ascii=False).encode("utf-8"), js, {"Cache-Control": "no-store"}


def auswertung_page(lang="de"):
    en = (lang == "en")
    T = lambda de, en_: en_ if en else de
    txt = json.dumps({
        "load": T("Rechne … (beim ersten Aufruf bis zu einer Minute)", "Calculating … (up to a minute on first call)"),
        "err": T("Auswertung nicht möglich: ", "Analysis not possible: "),
        "keine_daten": T("Die Verlaufsdatenbank hat für diesen Zeitraum noch keine Werte.", "The history database has no values for this period yet."),
        "zu_wenig_tage": T("Noch zu wenig Heiztage (mindestens 10 vollständige Tage mit höchstens 8 °C im Mittel).", "Not enough heating days yet (at least 10 complete days with a mean of 8 °C or less)."),
        "zu_wenig_spanne": T("Die Außentemperatur hat sich noch zu wenig geändert (mindestens 5 K Unterschied zwischen den Tagen).", "The outdoor temperature has not varied enough yet (at least 5 K between days)."),
        "kein_zusammenhang": T("Kein Zusammenhang zwischen Außentemperatur und Wärme erkennbar.", "No relation between outdoor temperature and heat visible."),
        "wk": T("Wärmeverlust des Hauses", "Heat loss of the house"), "lim": T("Heizgrenze", "Heating limit"),
        "load15": T("Heizlast bei −15 °C", "Heating load at −15 °C"), "load10": T("Heizlast bei −10 °C", "Heating load at −10 °C"),
        "coph": T("Arbeitszahl Heizen", "COP heating"), "copw": T("Arbeitszahl Warmwasser", "COP hot water"),
        "wwa": T("Warmwasser-Anteil am Strom", "Hot-water share of electricity"),
        "tage": T("Tage", "days"), "guete": T("Güte r", "fit r"), "zeit": T("Zeitraum", "Period"),
        "x": T("Außentemperatur Tagesmittel °C", "Outdoor temperature daily mean °C"), "y": T("Heizwärme kW (Tagesmittel)", "Heating kW (daily mean)"),
        "nomap": T("Noch kein Feld mit mindestens 3 Betriebsstunden.", "No field with at least 3 hours of operation yet."),
        "vl": T("Vorlauf", "Flow"), "aus": T("außen", "outdoor"),
        "mon": T("Monat", "Month"), "heiz": T("Heizen", "Heating"), "ww": T("Warmwasser", "Hot water"),
        "strom": T("Strom kWh", "Electricity kWh"), "waerme": T("Wärme kWh", "Heat kWh"), "az": T("AZ", "COP"),
        "stand": T("Stand: ", "As of: "),
    }, ensure_ascii=False)
    return f"""<h1>&#128202; {T("Auswertung", "Analysis")}</h1>
<p style="color:#6c7787;margin:.2rem 0 1.2rem">{T("Was Haus und Wärmepumpe wirklich tun – gerechnet aus den eigenen Messwerten dieses HoxPi.",
   "What house and heat pump really do – calculated from this HoxPi's own readings.")}</p>
<div style="display:flex;gap:.5rem;margin-bottom:1rem;flex-wrap:wrap">
  <button onclick="aload(30)" id="a30" class="rbtn">30 {T("Tage", "days")}</button>
  <button onclick="aload(90)" id="a90" class="rbtn act">90 {T("Tage", "days")}</button>
  <button onclick="aload(365)" id="a365" class="rbtn">1 {T("Jahr", "year")}</button>
</div>
<style>
.rbtn{{padding:.4rem 1.1rem;border:2px solid #dde2ec;border-radius:8px;background:#fff;cursor:pointer;font-weight:600;font-size:.92rem;color:#555}}
.rbtn.act{{border-color:#e2001a;background:#e2001a;color:#fff}}
.abox{{background:#fff;border-radius:12px;box-shadow:0 1px 4px #0001;padding:1rem 1.2rem 1.2rem;margin-bottom:1rem;overflow-x:auto}}
.abox h3{{margin:0 0 .6rem;font-size:1rem;color:#1c2531}}
.abox svg text{{font-family:system-ui,sans-serif;font-size:11px;fill:#6c7787}}
.amap td,.amap th{{text-align:center;padding:.35rem .5rem;white-space:nowrap}}
.amap td small{{display:block;color:#5a6675;font-size:.68rem;font-weight:400}}
.amon td,.amon th{{text-align:right}}.amon td:first-child,.amon th:first-child{{text-align:left}}
</style>
<div id="astat" class="note">…</div>
<div id="abody" style="display:none">
 <div class="cards" id="acards"></div>
 <div class="abox" style="margin-top:1rem"><h3>{T("Haus-Kennlinie", "House line")}</h3><div id="aline"></div>
  <p style="font-size:.85rem;color:#6c7787;margin:.5rem 0 0">{T("Ein Punkt je Tag. Die Gerade zeigt, wie viel Wärme das Haus je Grad Außentemperatur braucht. Gerechnet wird mit Tagen bis 8 °C Tagesmittel. Die Heizlast bei −10/−15 °C ist eine Verlängerung der Geraden; „±“ zeigt, wie sicher sie ist, und wird nach jeder kalten Woche kleiner. Wärme aus Holzofen und Sonne fehlt in der Messung – das Haus braucht also eher etwas mehr als hier steht.",
   "One dot per day. The line shows how much heat the house needs per degree of outdoor temperature. Days with a mean of up to 8 °C are used. The load at −10/−15 °C extends the line; the ± value shows how certain it is and shrinks with every cold week. Heat from a wood stove or the sun is not measured – the house needs rather a little more than shown.")}</p></div>
 <div class="abox"><h3>{T("Gemessenes Kennfeld der Wärmepumpe", "Measured map of the heat pump")}</h3><div id="amap"></div>
  <p style="font-size:.85rem;color:#6c7787;margin:.5rem 0 0">{T("Je Feld: Arbeitszahl (groß), darunter Wärmeleistung von–bis in kW und Betriebsstunden. Sinkt die Arbeitszahl im selben Feld von Jahr zu Jahr, lohnt ein Blick auf die Anlage.",
   "Per field: COP (large), below it heat output from–to in kW and hours of operation. If the COP in the same field drops from year to year, the system deserves a look.")}</p></div>
 <div class="abox"><h3>{T("Heizen und Warmwasser je Monat", "Heating and hot water per month")}</h3><div id="amon"></div></div>
 <div class="abox"><h3>{T("Kennfeld für Akkudoktor-EOS", "Map for Akkudoktor-EOS")}</h3>
  <p style="margin:.2rem 0 .7rem">{T("Die Idee, das Kennfeld einer Wärmepumpe aus Messdaten zu bilden und einer vorausschauenden Planung zu geben, stammt aus dem Projekt",
   "The idea of deriving a heat pump's map from measurements and handing it to a predictive planner comes from the project")}
   <a href="{EOS_URL}" target="_blank" rel="noopener">Akkudoktor-EOS</a> {T("von Dr. Andreas Schmitz. Danke dafür! Die Datei hat das Format der EOS-Wärmepumpenprofile.",
   "by Dr. Andreas Schmitz. Thank you! The file has the format of the EOS heat-pump profiles.")}</p>
  <label style="font-size:.9rem">{T("Gerät", "Unit")}: <input id="aname" value="Hoval heat pump" maxlength="60" style="padding:.35rem .5rem;border:1px solid #dde2ec;border-radius:6px;width:17rem;max-width:100%"></label>
  <a id="aeos" class="rbtn" style="display:inline-block;text-decoration:none;margin-left:.4rem" href="/api/auswertung?days=90&eos=1">{T("Profil herunterladen", "Download profile")}</a>
 </div>
 <div id="afoot" style="color:#aaa;font-size:.85rem"></div>
</div>
<script>
var AT={txt}, acur=90;
function aeoslink(){{
  var n=document.getElementById('aname').value; try{{localStorage.setItem('hoxpi_wp_name',n);}}catch(e){{}}
  document.getElementById('aeos').href='/api/auswertung?days='+acur+'&eos=1&name='+encodeURIComponent(n);
}}
function acard(n,v){{return '<div class="card"><div class="n">'+n+'</div><div class="v">'+v+'</div></div>';}}
function anum(v,d,u){{return (v==null)?'–':v.toFixed(d).replace('.',',')+(u||'');}}
function aline(h){{
  var el=document.getElementById('aline');
  if(!h.punkte||!h.punkte.length){{el.innerHTML='<span style="color:#888">'+(AT[h.grund]||'')+'</span>';return;}}
  var W=Math.max(320,Math.min(900,el.getBoundingClientRect().width||600)),H=260,L=46,R=12,Tp=10,B=38,iW=W-L-R,iH=H-Tp-B;
  var xs=h.punkte.map(function(p){{return p[0];}}),ys=h.punkte.map(function(p){{return p[1];}});
  var x0=Math.floor(Math.min.apply(null,xs))-1,x1=Math.ceil(Math.max.apply(null,xs))+1,y1=Math.max(1,Math.ceil(Math.max.apply(null,ys)*1.15));
  function px(x){{return L+(x-x0)/(x1-x0)*iW;}} function py(y){{return Tp+iH-y/y1*iH;}}
  var s='';
  for(var i=0;i<=4;i++){{var yv=y1*i/4;s+='<line x1="'+L+'" x2="'+(L+iW)+'" y1="'+py(yv)+'" y2="'+py(yv)+'" stroke="#eee"/><text x="'+(L-5)+'" y="'+(py(yv)+4)+'" text-anchor="end">'+yv.toFixed(1)+'</text>';}}
  for(var j=0;j<=5;j++){{var xv=x0+(x1-x0)*j/5;s+='<text x="'+px(xv)+'" y="'+(H-20)+'" text-anchor="middle">'+xv.toFixed(0)+'</text>';}}
  s+='<text x="'+(L+iW/2)+'" y="'+(H-4)+'" text-anchor="middle">'+AT.x+'</text>';
  s+='<text transform="translate(11,'+(Tp+iH/2)+') rotate(-90)" text-anchor="middle">'+AT.y+'</text>';
  h.punkte.forEach(function(p){{s+='<circle cx="'+px(p[0]).toFixed(1)+'" cy="'+py(p[1]).toFixed(1)+'" r="3.2" fill="#e2001a" fill-opacity=".55"/>';}});
  if(h.ok){{var f=function(x){{return Math.max(0,h.w_per_k*(h.limit_c-x)/1000);}};
    s+='<line x1="'+px(x0)+'" y1="'+py(Math.min(y1,f(x0)))+'" x2="'+px(Math.min(x1,h.limit_c))+'" y2="'+py(f(Math.min(x1,h.limit_c)))+'" stroke="#1c2531" stroke-width="2"/>';}}
  el.innerHTML='<svg width="'+W+'" height="'+H+'" viewBox="0 0 '+W+' '+H+'" style="margin:0;max-width:100%">'+s+'</svg>'+(h.ok?'':'<div style="color:#8a5a1e;font-size:.88rem">'+(AT[h.grund]||'')+'</div>');
}}
function amap(c){{
  var el=document.getElementById('amap');
  if(!c.length){{el.innerHTML='<span style="color:#888">'+AT.nomap+'</span>';return;}}
  var os=[],fs=[],m={{}};
  c.forEach(function(x){{if(os.indexOf(x.out)<0)os.push(x.out);if(fs.indexOf(x.flow)<0)fs.push(x.flow);m[x.out+'_'+x.flow]=x;}});
  os.sort(function(a,b){{return a-b;}});fs.sort(function(a,b){{return a-b;}});
  var s='<table class="amap"><tr><th>'+AT.vl+' \\\\ '+AT.aus+'</th>'+os.map(function(o){{return '<th>'+o+' °C</th>';}}).join('')+'</tr>';
  fs.forEach(function(f){{s+='<tr><th>'+f+' °C</th>'+os.map(function(o){{var x=m[o+'_'+f];if(!x)return '<td style="color:#ccc">·</td>';
    var g=Math.max(0,Math.min(1,(x.cop-2)/3.5)),col='hsl('+Math.round(g*120)+',70%,88%)';
    return '<td style="background:'+col+'"><b>'+anum(x.cop,1)+'</b><small>'+anum(x.th_min_kw,0)+'–'+anum(x.th_max_kw,0)+' kW · '+anum(x.hours,0)+' h</small></td>';}}).join('')+'</tr>';}});
  el.innerHTML=s+'</table>';
}}
function amon(ms){{
  var s='<table class="amon"><tr><th>'+AT.mon+'</th><th>'+AT.tage+'</th><th>'+AT.aus+' °C</th><th>'+AT.heiz+' '+AT.strom+'</th><th>'+AT.waerme+'</th><th>'+AT.az+'</th><th>'+AT.ww+' '+AT.strom+'</th><th>'+AT.waerme+'</th><th>'+AT.az+'</th></tr>';
  ms.forEach(function(m){{s+='<tr><td>'+m.monat+'</td><td>'+m.tage+'</td><td>'+anum(m.out,1)+'</td><td>'+anum(m.heat_el_kwh,0)+'</td><td>'+anum(m.heat_th_kwh,0)+'</td><td>'+anum(m.heat_cop,1)+'</td><td>'+anum(m.ww_el_kwh,0)+'</td><td>'+anum(m.ww_th_kwh,0)+'</td><td>'+anum(m.ww_cop,1)+'</td></tr>';}});
  document.getElementById('amon').innerHTML=s+'</table>';
}}
function aload(d){{
  acur=d;[30,90,365].forEach(function(x){{document.getElementById('a'+x).classList.toggle('act',x===d);}});aeoslink();
  var st=document.getElementById('astat'),bd=document.getElementById('abody');st.style.display='';st.className='note';st.textContent=AT.load;
  fetch('/api/auswertung?days='+d).then(function(r){{return r.json();}}).then(function(a){{
    if(!a.ok){{st.className='note warn';st.textContent=AT.err+(AT[a.fehler]||a.fehler||'');bd.style.display='none';return;}}
    st.style.display='none';bd.style.display='';
    var h=a.haus,s=a.summe,c='';
    var ld=function(t){{return h.ok?anum(h.load_kw[t],1)+' ± '+anum(h.load_pm_kw[t],1,' kW'):'–';}};
    c+=acard(AT.wk,h.ok?anum(h.w_per_k,0,' W/K'):'–')+acard(AT.load15,ld('-15'))+acard(AT.load10,ld('-10'));
    c+=acard(AT.lim,h.ok?anum(h.limit_c,0,' °C'):'–')+acard(AT.coph,anum(s.heat_cop,1))+acard(AT.copw,anum(s.ww_cop,1))+acard(AT.wwa,s.ww_anteil_strom_pct==null?'–':s.ww_anteil_strom_pct+' %');
    document.getElementById('acards').innerHTML=c;aline(h);amap(a.kennfeld);amon(a.monate);
    document.getElementById('afoot').textContent=AT.zeit+': '+a.von+' – '+a.bis+' · '+a.tage+' '+AT.tage+(h.ok?' · '+AT.guete+' = '+anum(h.r,2):'')+' · '+AT.stand+a.stand;
  }}).catch(function(e){{st.className='note warn';st.textContent=AT.err+e;}});
}}
try{{var sn=localStorage.getItem('hoxpi_wp_name');if(sn)document.getElementById('aname').value=sn;}}catch(e){{}}
document.getElementById('aname').addEventListener('input',aeoslink);
aload(90);
</script>"""
