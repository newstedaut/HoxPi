#!/usr/bin/env python3
# Hoval-Pi Dashboard v4 - Hoval-Branding (hell, rot), Bereiche klar getrennt
import http.server, socketserver, html, json, datetime, time as _time, threading, os

import os as _os, sys as _sys
_here = _os.path.dirname(_os.path.abspath(__file__))
_sys.path[:0] = [_here, _os.path.join(_here, "..", "common")]
import hoxpi_paths
P = hoxpi_paths.load()          # every HoxPi path in one place (common/hoxpi_paths.py, Issue #6)
HOXPI_HOME = P.HOME

try:
    from verlauf_module import verlauf_page, verlauf_api_handler as _vah
except ImportError:
    verlauf_page = lambda *a: "<p>verlauf_module.py fehlt</p>"
    _vah = lambda q: (503, b'{"error":"module missing"}', "application/json")
try:
    from verlauf_module import auswertung_page, auswertung_api
except ImportError:                     # verlauf_module.py missing or older than 1.5
    auswertung_page = lambda *a: "<p>verlauf_module.py fehlt oder ist zu alt</p>"
    auswertung_api = lambda q: (503, b'{"ok":false,"fehler":"module missing"}', "application/json", {})
from urllib.parse import urlparse, parse_qs
try:
    from display_module import display_page, display_api, display_set_api
except ImportError:
    display_page = lambda *a: "<p>display_module.py fehlt (gehoert neben hoval_status.py)</p>"
    display_api = lambda *a: {"ok": False, "fehler": "display_module.py fehlt"}
    display_set_api = lambda *a: {"ok": False, "fehler": "display_module.py fehlt"}

REG_PATH = P.REGISTERS
MODBUS_HOST, MODBUS_PORT = "127.0.0.1", 502
HOVAL_RED = "#e2001a"

# ---------- Sprache (DE/EN) ----------
_ctx = threading.local()
def L(de, en=None):
    """Gibt je nach aktueller Sprache DE oder EN zurück. Ohne EN -> Fallback DE."""
    if getattr(_ctx, "lang", "de") == "en" and en is not None:
        return en
    return de
def curlang():
    return getattr(_ctx, "lang", "de")

# ---------- Status-Texte ----------
ST_HC  = {0:"Aus",1:"Heizen normal",2:"Heizen Komfort",3:"Heizen Eco",4:"Frostschutz",
          5:"Zwangsabnahme",6:"Zwangsreduktion",7:"Ferien",8:"Party",9:"Kühlen normal",
          12:"Störung",13:"Handbetrieb",22:"Kühlen extern",23:"Heizen extern",26:"SmartGrid"}
ST_DHW = {0:"Aus",1:"Laden normal",2:"Laden Komfort",3:"Zwangsdrosselung",4:"Zwangsladung",5:"Störung",6:"Zapfung",
          8:"Laden reduziert",12:"SmartGrid",13:"SmartGrid Zwang"}
ST_HP  = {0:"Aus",1:"Heizen",2:"Aktiv-Kühlen",3:"Sperre",4:"WW-Laden",5:"Frostschutz",
          6:"WEZ-Temp zu tief",7:"VL zu hoch",8:"Abtauen",9:"Passiv-Kühlen",
          11:"Hochdruck-Störung",12:"Niederdruck-Störung",16:"Wiedereinschaltsperre",17:"Verriegelung (Störung aktiv)",
          18:"Vorlaufzeit",19:"Nachlaufzeit",51:"Startvorbereitung",55:"Inverter-Störung",98:"Startphase (W:61)"}
ST_HC_EN  = {0:"Off",1:"Heating normal",2:"Heating comfort",3:"Heating eco",4:"Frost protection",
          5:"Forced offtake",6:"Forced reduction",7:"Holiday",8:"Party",9:"Cooling normal",
          12:"Fault",13:"Manual mode",22:"Cooling external",23:"Heating external",26:"SmartGrid"}
ST_DHW_EN = {0:"Off",1:"Charging normal",2:"Charging comfort",3:"Forced reduction",4:"Forced charging",5:"Fault",6:"Tapping",
          8:"Charging reduced",12:"SmartGrid",13:"SmartGrid forced"}
ST_HP_EN  = {0:"Off",1:"Heating",2:"Active cooling",3:"Blocked",4:"DHW charging",5:"Frost protection",
          6:"Generator temp. too low",7:"Flow too high",8:"Defrosting",9:"Passive cooling",
          11:"High-pressure fault",12:"Low-pressure fault",16:"Restart lock-out",17:"Lock-out (fault active)",
          18:"Pre-run time",19:"Post-run time",51:"Start preparation",55:"Inverter fault",98:"Start phase (W:61)"}
ENUM_EN = {
 1478:{0:"Standby",1:"Week 1",2:"Week 2",4:"Constant",5:"Eco mode",7:"Manual heating",8:"Manual cooling"},
 1496:{0:"Standby",1:"Week 1",2:"Week 2",4:"Constant",6:"Eco mode"},
 23622:{0:"Standby",1:"Week 1",2:"Week 2",4:"Constant mode",5:"Eco mode"},
 23631:{0:"Off / standby",1:"Normal operation",2:"VOC mode",3:"Humidity mode",4:"Frost protection",
        5:"CoolVet (cooling)",6:"Fault",7:"Summer humidity",8:"Switch-off stop"},
}
# ---------- Wartezustand „Kühlen angefordert, Kältekreisregler wartet auf Kreis-Temperatur" (Backlog #15b, korr. 06.09.2026) ----------
# Befund Firmware-RE 06.09.2026 ([interne Notiz] §22, Kühlregel des pCO, HV001 = 1):
# Der Kältekreisregler klemmt jeden Kühl-Sollwert auf HV022 = 18,0 °C und gibt den Verdichter frei, wenn sein RÜCKLAUF
# (Fühler 34 = pCO-DB 0102 = Register 1535, Fallback 31894/31895) ununterbrochen HKA60 = 15 min lang ≥ Soll + HV014 = 19,0 °C
# liegt UND der Vorlauf (1525 „WEZ-Temperatur") ≥ 18,0 °C ist. AUS bei Vorlauf < Soll − HV013 = 14,0 °C → deshalb die
# 5-min-Kurzläufe. 15/15 Warte-Starts 03.–05.09.2026 passen (kuehlstart_rl_check_20260906.txt); die frühere Marke
# „Vorlauf ≥ 19,5" war nur die Folge (VL ≈ RL im Stillstand). Der 15-min-Timer wird hier aus Prometheus
# (hoval_ruecklauf_c/hoval_vorlauf_c, 30-s-Raster) nachgerechnet — ohne Prometheus nur die Momentanbedingung.
KUEHL_START_RL = 19.0     # Soll 18,0 (HV022-Klemme) + HV014 1,0
KUEHL_START_VL_MIN = 18.0 # Vorlauf-Mindestbedingung
KUEHL_TIMER_MIN = 15      # HKA60
KUEHL_START_MIN_VL = KUEHL_START_RL  # Kompatibilität (alte Marke)
_KW_PROM = {"t": 0.0, "seit": None}
def _kuehl_timer_min():
    """Minuten, seit hoval_ruecklauf_c ≥ 19,0 ∧ hoval_vorlauf_c ≥ 18,0 ununterbrochen gilt (Prometheus, 30 s), gecacht 20 s;
    None = Prometheus nicht erreichbar / keine Daten. Berechnung: jüngste Stichprobe rückwärts bis zur ersten Verletzung."""
    now = _time.time()
    if now - _KW_PROM["t"] < 20: return _KW_PROM["seit"]
    seit = None
    try:
        import urllib.request as _ur
        end = int(now); start = end - 4 * 3600
        ser = {}
        for m in ("hoval_ruecklauf_c", "hoval_vorlauf_c"):
            with _ur.urlopen(f"http://127.0.0.1:9090/api/v1/query_range?query={m}&start={start}&end={end}&step=30", timeout=4) as r:
                res = json.loads(r.read()).get("data", {}).get("result", [])
            ser[m] = [(float(t), float(v)) for t, v in (res[0]["values"] if res else [])]
        rl, vl = ser["hoval_ruecklauf_c"], ser["hoval_vorlauf_c"]
        if rl and len(rl) == len(vl) and now - rl[-1][0] < 120:
            first = None
            for (t, r), (_, v) in zip(reversed(rl), reversed(vl)):
                if r >= KUEHL_START_RL and v >= KUEHL_START_VL_MIN: first = t
                else: break
            seit = (now - first) / 60.0 if first is not None else 0.0
    except Exception:
        seit = None
    _KW_PROM["t"], _KW_PROM["seit"] = now, seit
    return seit
def kuehl_wartet(vals):
    """-> dict(vl, rl=float °C, erreicht=bool, seit=min|None), wenn HK1 1501 = 22 (Kühlen extern) + UKA-Ventil 19870 = 1 +
    WEZ-Status 1539 = 0 (Anforderung steht, Verdichter aus); erreicht = Rücklauf ≥ 19,0 ∧ Vorlauf ≥ 18,0 (pCO-Timer läuft);
    seit = Minuten, seit die Bedingung ununterbrochen gilt (Prometheus); sonst None."""
    try:
        if vals.get(1539) != 0 or vals.get(1501) != 22 or vals.get(19870) != 1: return None
        _pel = vals.get(25611)  # F1 04.09.: 1539 antwortet nach Netz-Ein nicht (0) -> Verdichter laeuft, wenn Pel >= 0,5 kW
        if _pel is not None and _pel not in (0xFFFF, 0x8000) and _pel >= 50: return None
        vl = vals.get(1525)
        if vl is None or vl in (0xFFFF, 0x8000): return None
        vl = (vl - 65536 if vl > 32767 else vl) / 10.0
        rl = vals.get(1535)  # rl_fallback() ist vorher gelaufen
        rl = None if rl in (None, 0, 0xFFFF, 0x8000) else (rl - 65536 if rl > 32767 else rl) / 10.0
        erreicht = rl is not None and rl >= KUEHL_START_RL and vl >= KUEHL_START_VL_MIN
        return {"vl": vl, "rl": rl, "erreicht": erreicht, "seit": _kuehl_timer_min() if erreicht else None}
    except Exception:
        return None
def _f1(x): return f"{x:.1f}".replace(".", ",")
def kuehl_wartet_txt(kw):
    vl, rl, seit = kw["vl"], kw["rl"], kw.get("seit")
    rl_de = _f1(rl) if rl is not None else "—"; rl_en = f"{rl:.1f}" if rl is not None else "—"
    if kw["erreicht"]:
        if seit is None:
            zt_de, zt_en = "", ""
        elif seit >= KUEHL_TIMER_MIN:
            zt_de = f" seit {seit:.0f} min – die Freigabe ist fällig (Timer {KUEHL_TIMER_MIN} min abgelaufen, Verdichter ≈ 30 s nach der Freigabe)"
            zt_en = f" for {seit:.0f} min – release is due (timer {KUEHL_TIMER_MIN} min elapsed, compressor ≈ 30 s after release)"
        else:
            zt_de = f" seit {seit:.0f}/{KUEHL_TIMER_MIN} min – Freigabe in ≈ {KUEHL_TIMER_MIN - seit:.0f} min"
            zt_en = f" for {seit:.0f}/{KUEHL_TIMER_MIN} min – release in ≈ {KUEHL_TIMER_MIN - seit:.0f} min"
        return L(f"Kühlen angefordert – Rücklauf {rl_de} °C ≥ {_f1(KUEHL_START_RL)} °C und Vorlauf {_f1(vl)} °C ≥ {_f1(KUEHL_START_VL_MIN)} °C"
                 f"{zt_de}. Der Kältekreisregler gibt den Verdichter frei, sobald diese Bedingung {KUEHL_TIMER_MIN} min ununterbrochen gilt.",
                 f"Cooling requested – return {rl_en} °C ≥ {KUEHL_START_RL:.1f} °C and flow {vl:.1f} °C ≥ {KUEHL_START_VL_MIN:.1f} °C"
                 f"{zt_en}. The refrigeration controller releases the compressor once this condition has held for {KUEHL_TIMER_MIN} min without interruption.")
    return L(f"Kühlen angefordert – der Kältekreisregler wartet, bis sein Rücklauf ≥ {_f1(KUEHL_START_RL)} °C (jetzt {rl_de} °C) und "
             f"der Vorlauf ≥ {_f1(KUEHL_START_VL_MIN)} °C (jetzt {_f1(vl)} °C) sind, und startet {KUEHL_TIMER_MIN} min später. "
             "Kein Fehler: mit kaltem Wasserkreis startet der Verdichter nicht; nach einem 5-min-Kühl-Kurzlauf (Stopp bei Vorlauf < 14 °C) "
             "dauert es oft 30 min bis 3 h, bis der Fußboden das Wasser wieder erwärmt hat.",
             f"Cooling requested – the refrigeration controller waits until its return is ≥ {KUEHL_START_RL:.1f} °C (now {rl_en} °C) and "
             f"the flow ≥ {KUEHL_START_VL_MIN:.1f} °C (now {vl:.1f} °C), then starts {KUEHL_TIMER_MIN} min later. Not a fault: the "
             "compressor does not start with a cold water circuit; after a 5-min short cooling run (stop at flow < 14 °C) this often "
             "takes 30 min to 3 h until the floor has warmed the water again.")
def kuehl_wartet_status(kw):
    """Zusatz für den Betriebsstatus 1539 (= 0 „Aus")."""
    if kw["erreicht"]:
        s = kw.get("seit")
        if s is not None:
            return L(f" – Freigabe-Timer {min(s, KUEHL_TIMER_MIN):.0f}/{KUEHL_TIMER_MIN} min", f" – release timer {min(s, KUEHL_TIMER_MIN):.0f}/{KUEHL_TIMER_MIN} min")
        return L(" – Startfreigabe folgt", " – start release pending")
    return L(" – wartet auf Kreis-Temperatur", " – waiting for circuit temperature")

# ---------- Rücklauf-Fallback (Backlog R6, 04.09.2026) ----------
# 1535 (60-254-29 = Rücklauf des Kältekreisreglers) antwortet nach Netz-Ein der WP per CAN nicht (Freigabe dp 21 = 0),
# die Bridge liefert 0. Ersatz: WP-Rücklauf 60-7-258 (S32, High 31894 / Low 31895) — im WW-Eichlauf 03.09. 1:1 mit 1535.
RL_FALLBACK_HI, RL_FALLBACK_LO = 31894, 31895
def rl_fallback(vals):
    """Ersetzt vals[1535] = 0/None durch den 16-bit-Rohwert des WP-Rücklaufs; -> True, wenn ersetzt."""
    try:
        if vals.get(1535) not in (None, 0): return False
        hi, lo = vals.get(RL_FALLBACK_HI), vals.get(RL_FALLBACK_LO)
        if hi is None or lo is None: return False
        v = (hi << 16) | lo
        if v in (0xFFFFFFFF, 0x80000000): return False
        if v > 0x7FFFFFFF: v -= 0x100000000
        if not -500 <= v <= 1500: return False   # -50,0 … 150,0 °C
        vals[1535] = v & 0xFFFF
        return True
    except Exception:
        return False

# ---------- Kältekreis fg=60/fn=7 (Backlog R7, 04.09.2026) ----------
# Hinweis zur Schreibweise "pCO xxxx": das ist nur der Name des Adressraums im Kälteregler
# (vierstellige Seiten-/Offset-Notation). Der Kälteregler der UltraSource B ist KEIN CAREL pCO,
# sondern ein HAICO 31.4-S auf NXP LPC1788; nur das EEV-Modul ist ein CAREL EVD mini.
# 31903 Lufteintritt / 31905 Sauggas / 31907 Heißgas (0,1 °C), 31913 Überhitzung (0,01 K), 31915 Niederdruck rel. (0,01 bar);
# gegen die pCO-DB (RS485) geeicht. Zustandsabhängig: antwortet der Regler nicht, liefert die Bridge für alle fünf 0.
# R7b (04.09. 16:xx): + 31917 Hochdruck rel. (0,01 bar, pCO 0207, sicher) + 31921 Verdichter-Istdrehzahl (0,1 %, wahrscheinlich)
KK_REGS = (31903, 31905, 31907, 31913, 31915, 31917, 31921)
def kk_stumm(vals):
    """True, wenn die fn=7-Kältekreispunkte nicht antworten (alle fünf 0/0x8000/0xFFFF/None)."""
    try:
        return all(vals.get(r) in (None, 0, 0x8000, 0xFFFF) for r in KK_REGS)
    except Exception:
        return True

def st_txt(table_de, table_en, raw):
    """Statustext in der aktuellen Sprache; unbekannter Code -> 'Code n'."""
    t = table_en if curlang() == "en" else table_de
    return t.get(raw, f"Code {raw}")
def enum_txt(reg, raw):
    t = (ENUM_EN.get(reg) if curlang() == "en" else None) or ENUM.get(reg, {})
    return t.get(raw, f"Code {raw}")

# ---------- Hoval-Fehlercode (Register 1534) ----------
# U8, 255 = kein Fehler; sonst gepackt: code + 1 = Klasse·64 + Nummer, Klasse 1 = W(arnung), 2 = B(lockierung),
# 3 = E (Verriegelung). Eichung: RS485-Ereignisspeicher ↔ ERR.LOG ↔ Volllogger (HoxPi-Doku/RS485_Feldkarte.md, 02./03.09.2026).
# Die Bedeutungen stammen aus eigener Analyse (Drücke/Temperaturen im Ereignismoment), NICHT aus einer Hoval-Liste.
FEHLER_KLASSE = {0:("Info","Info"),1:("Warnung","Warning"),2:("Blockierung","Blocking"),3:("Verriegelung","Lock-out")}
FEHLER_TXT = {
 "B:02":("Niederdruck im Kältekreis","Refrigerant low pressure"),
 "E:02":("Niederdruck, verriegelt","Low pressure, locked out"),
 "W:58":("Zusatzheizung (E-Stab) läuft als Ersatz nach Verriegelung","Electric backup heater running after lock-out"),
 "W:61":("Sonderzustand in der Verdichter-Startphase","Special state during compressor start-up"),
 "B:63":("Blockierung bei Service-/Parametereingriff (Muster: vor E:31)","Blocking on service/parameter action (pattern: precedes E:31)"),
 "E:31":("Verriegelung nach Eingriff/Reset (Muster: nach B:63)","Lock-out after service action/reset (pattern: follows B:63)"),
 "W:43":("bei Netz-Ein/Neustart beobachtet","seen at power-on/restart"),
 "B:44":("bei Netz-Ein/Neustart beobachtet","seen at power-on/restart"),
 "B:01":("in der Anlaufphase beobachtet (Status 51)","seen during start-up (status 51)"),
}
def fehlercode_split(raw):
    """-> ('B:02', klasse_idx, nr) oder None bei 255/ungültig."""
    if raw is None or raw in (0xFF, 0xFFFF): return None
    c = int(raw) + 1
    k, nr = (c >> 6) & 3, c & 63
    return f"{'IWBE'[k]}:{nr:02d}", k, nr
def fehlercode_txt(raw):
    """-> (Text, ist_stoerung) in der aktuellen Sprache."""
    sp = fehlercode_split(raw)
    if raw is not None and int(raw) == 0:  # Bridge-0 = FA-Datenpunkt (noch) nicht beantwortet, z. B. nach Netz-Ein
        return L("kein Wert – Kältekreisregler meldet (noch) nicht, z. B. nach Netz-Ein", "no value – refrigeration controller not reporting (yet), e.g. after power-on"), False
    if sp is None: return L("keine Störung", "no fault"), False
    code, k, _ = sp
    en = curlang() == "en"
    kl = FEHLER_KLASSE.get(k, ("", ""))[1 if en else 0]
    m = FEHLER_TXT.get(code)
    m = (m[1] if en else m[0]) if m else ""
    return f"{code} {kl}" + (f" – {m}" if m else "") + f" (Code {int(raw)})", True

# Enum-Texte (Register-spezifisch, aus offizieller Hoval-Tabelle, dt.)
ENUM = {
 1478:{0:"Standby",1:"Woche 1",2:"Woche 2",4:"Konstant",5:"Sparbetrieb",7:"Hand Heizen",8:"Hand Kühlen"},
 1496:{0:"Standby",1:"Woche 1",2:"Woche 2",4:"Konstant",6:"Sparbetrieb"},
 23622:{0:"Standby",1:"Woche 1",2:"Woche 2",4:"Konstantbetrieb",5:"Sparbetrieb"},
 23631:{0:"Aus / Standby",1:"Normalbetrieb",2:"VOC-Modus",3:"Feuchte-Modus",4:"Frostschutz",
        5:"CoolVet (Kühlen)",6:"Fehler",7:"Sommerfeuchte",8:"Ausschaltstop"},
}

# ---------- Bereiche (2-stufig: Bereich -> Untergruppen -> Werte) ----------
# Wert: (reg, Name, Einheit/Status, Nachkomma, signed)  |  Hinweis: (None, Text, "note", 0, False)
DOMAINS = [
 ("Wärmepumpe", "🔥", [
   (None, [
     (1477,"Außentemperatur","°C",1,True),
     (1539,"Betriebsstatus","ST_HP",0,False),
     (1534,"Fehlercode","ERRCODE",0,False),
     (1540,"Störungsflag","FAULTFLAG",0,False),
     (18726,"Modulation Verdichter","%",0,False),
     (25611,"Elektrische Leistung","kW",2,True),
     (25612,"Heizleistung","kW",0,True),
     (27467,"Effizienz (Arbeitszahl)","",1,False),
     (18738,"Wasserdruck","bar",1,True),
     (18742,"Rücklauf Wärmeerzeuger","°C",1,True),
     (1525,"WEZ-Temperatur","°C",1,True),
     (18767,"Leistungs-Sollwert","PWRSET",1,True),
     (18768,"Anforderung an Wärmeerzeuger","REQ",0,False),
   ]),
   ("Kältekreis", [
     (31903,"Lufteintritt Verdampfer","°C",1,True),
     (31905,"Sauggas-Temperatur","°C",1,True),
     (31907,"Heißgas / Verdichter-Temperatur","°C",1,True),
     (31913,"Überhitzung","K",2,True),
     (31915,"Niederdruck (relativ)","bar",2,True),
     (31917,"Hochdruck (relativ)","bar",2,True),
     (31921,"Verdichter-Istdrehzahl","%",1,False),
   ]),
 ]),
 ("Heizung & Kühlung", "🌡️", [
   (None, [
     (1478,"Betriebsart","ENUM",0,False),
     (1501,"Status Heizkreis","ST_HC",0,False),
     (1510,"Raumtemperatur Ist","°C",1,True),
     (1493,"Raum-Sollwert","°C",1,True),
     (1513,"Vorlauf-Temperatur","°C",1,True),
     (1535,"Rücklauf-Temperatur","°C",1,True),
     (1520,"Sollwert Heizkreis","°C",1,True),
     (1524,"Sollwert Kühlmodus","°C",1,True),
     (19658,"Mischer HK1","%",0,True),
     (19659,"Mischer HK2","%",0,True),
   ]),
 ]),
 ("Warmwasser", "🚿", [
   (None, [
     (1496,"Betriebsart","ENUM",0,False),
     (1500,"Warmwasser Ist","°C",1,True),
     (27483,"Warmwasser Ist (Fühler 2)","°C",1,True),
     (1499,"Warmwasser Sollwert","°C",1,True),
     (1497,"Normal-Temperatur","°C",1,True),
     (1498,"Eco-Temperatur","°C",0,False),
     (1504,"Status Warmwasser","ST_DHW",0,False),
   ]),
 ]),
 ("Wohnraumlüftung", "💨", [
   ("Betrieb & Stufen", [
     (23622,"Betriebswahl","",0,False),
     (23625,"Lüftung aktuell (Ist)","%",0,False),
     (23623,"Normalstufe (Soll)","%",0,False),
     (23624,"Eco-Stufe (Soll)","%",0,False),
     (23626,"Feuchte-Sollwert","%",0,False),
     (23631,"Status Regelung","",0,False),
   ]),
   ("🌳 Außenluft — Frischluft von draußen (rein)", [
     (23632,"Außenluft-Temperatur","°C",1,True),
     (23629,"VOC Außenluft","%",0,False),
   ]),
   ("➡️ Zuluft — in die Räume", [
     (None,"Zuluft-Temperatur und -Feuchte stellt Hoval nicht über Modbus bereit (die HomeVent regelt das intern über die Wärmerückgewinnung).","note",0,False),
   ]),
   ("🏠 Abluft — Raumluft aus den Räumen (raus)", [
     (23633,"Abluft-Temperatur","°C",1,True),
     (23627,"Feuchte Abluft","%",0,False),
     (23628,"VOC Abluft","%",0,False),
     (28940,"CO₂ Abluft","%",0,False),
   ]),
   ("🌬️ Fortluft — Ausstoß nach draußen", [
     (23634,"Lüfter (Abluft → Fortluft)","%",0,False),
   ]),
 ]),
]

# Kurzbeschreibungen je Datenpunkt (Register -> Text). Für nicht gelistete Register
# wird automatisch ein Text aus den Metadaten erzeugt -> jeder Wert hat einen Tooltip.
DESC = {
 31903:"Kältekreis: Lufttemperatur am Eintritt des Verdampfers (Außeneinheit). Datenpunkt 60-7-262, gegen den Verdichterregler (pCO 0106) geeicht.",
 31905:"Kältekreis: Sauggas-Temperatur vor dem Verdichter. Datenpunkt 60-7-263 (pCO 0107). Sauggas − Überhitzung = Verdampfungstemperatur.",
 31907:"Kältekreis: Heißgas-/Verdichter-Temperatur nach dem Verdichter. Datenpunkt 60-7-264 (pCO 0108).",
 31913:"Kältekreis: Überhitzung des Sauggases in Kelvin (Sauggas − Verdampfungstemperatur aus dem Niederdruck). Datenpunkt 60-7-514 (pCO 0202), Auflösung 0,01 K.",
 31915:"Kältekreis: Niederdruck (relativ) auf der Saugseite in bar. Datenpunkt 60-7-518 (pCO 0206), Auflösung 0,01 bar. Sehr niedrig beim Kaltstart → Störung B:02.",
 31917:"Kältekreis: Hochdruck (relativ) auf der Druckseite in bar. Datenpunkt 60-7-519 (pCO 0207), Auflösung 0,01 bar. Im Stillstand ≈ Niederdruck + 0,1 bar; Warmwasserladung 32–35 bar, Kühlen ≈ 22 bar.",
 31921:"Kältekreis: Ist-Drehzahl des Verdichters in % (Datenpunkt 60-7-1282). Entspricht der Modulation der Außeneinheit; 0 im Stillstand. Zuordnung wahrscheinlich (gegen RS485 dp 30 geeicht).",
 1477:"Aktuelle Außentemperatur (Fühler der Wärmepumpe). Basis für die witterungsgeführte Heizkurve.",
 1539:"WEZ-Status des Wärmeerzeugers (Heizen, Kühlen, Warmwasser, Wiedereinschaltsperre, Startvorbereitung, Verriegelung).",
 1534:"Hoval-Fehlercode (255 = keine Störung). Klartext W/B/E:Nr = Warnung/Blockierung/Verriegelung; Bedeutungen aus eigener Auswertung des Fehlerspeichers, nicht aus einer Hoval-Liste.",
 1540:"Störungsflag: 0 = keine Blockierung/Verriegelung, 8 = Blockierung oder Verriegelung aktiv (Warnungen setzen es nicht).",
 18726:"Aktuelle Verdichterleistung in Prozent. 0 % = aus, 100 % = Volllast.",
 25611:"Momentan aufgenommene elektrische Leistung (Stromverbrauch der Wärmepumpe).",
 25612:"Momentan abgegebene Wärmeleistung an Heizung bzw. Warmwasser.",
 27467:"Arbeitszahl (COP): abgegebene Wärme geteilt durch eingesetzten Strom. Höher = effizienter.",
 18738:"Wasserdruck im Heizkreis. Normal ca. 1–2 bar. Zu niedrig → Wasser nachfüllen.",
 18742:"Temperatur des zur Wärmepumpe zurückfließenden Heizwassers.",
 1525:"Temperatur am Wärmeerzeuger selbst (interner Vorlauf der Wärmepumpe).",
 18767:"Leistung, die die Regelung gerade vom Wärmeerzeuger anfordert (aktiver Kanal: Heizen, Kühlen oder Warmwasser). Steigt kurz vor einem Verdichterstart an — Frühindikator, aber kein Startkriterium: die Startwerte streuen stark. „keine Anforderung“ = −100 %, „—“ = Regler meldet ungültig (−127).",
 18768:"Zeigt, ob überhaupt eine Anforderung an den Wärmeerzeuger ansteht (ja/nein). Begleitwert zum Leistungs-Sollwert.",
 1478:"Gewählte Betriebsart des Heizkreises (Automatik, Komfort, Eco, Aus …).",
 1501:"Aktueller Zustand des Heizkreises (Heizen, Kühlen, Aus …).",
 1510:"Aktuell gemessene Raumtemperatur des Heizkreises.",
 1493:"Aktuell gültiger Soll-Wert der Raumtemperatur (ergibt sich aus der Betriebsart).",
 1513:"Vorlauf: Temperatur des warmen Wassers, das in die Fußbodenheizung fließt.",
 1535:"Rücklauf: Temperatur des aus der Fußbodenheizung zurückkommenden Wassers.",
 1520:"Soll-Vorlauftemperatur des Heizkreises (aus der Heizkurve berechnet).",
 1524:"Soll-Vorlauftemperatur im Kühlbetrieb (träge Fußbodenkühlung).",
 19658:"Mischventil-Stellung Heizkreis 1 (Hoval: Mischer HC1) — mischt Vor- und Rücklauf auf die Soll-Vorlauftemperatur. Welcher Stock/Raum das ist, ordnest du selbst zu (Datei labels.json).",
 19659:"Mischventil-Stellung Heizkreis 2 (Hoval: Mischer HC2) — mischt Vor- und Rücklauf auf die Soll-Vorlauftemperatur.",
 1496:"Gewählte Betriebsart der Warmwasserbereitung (Automatik, Normal, Eco, Aus).",
 1500:"Aktuelle Temperatur im Warmwasserspeicher (oberer Fühler).",
 27483:"Warmwassertemperatur am zweiten/unteren Speicherfühler.",
 1499:"Aktuell gültige Soll-Warmwassertemperatur.",
 1497:"Solltemperatur Warmwasser im Normalbetrieb. Über Loxone einstellbar (schreibbar).",
 1498:"Solltemperatur Warmwasser im Eco-/Sparbetrieb.",
 1504:"Aktueller Zustand der Warmwasserbereitung (Laden, bereit, Aus …).",
 23622:"Gewählte Betriebsart der Wohnraumlüftung.",
 23625:"Aktuelle Lüfterleistung in Prozent.",
 23623:"Soll-Lüfterstufe im Normalbetrieb.",
 23624:"Soll-Lüfterstufe im Eco-/Sparbetrieb.",
 23626:"Soll-Luftfeuchte – darüber erhöht die Lüftung ggf. die Stufe.",
 23631:"Aktueller Regelzustand der Lüftung.",
 23632:"Temperatur der angesaugten Frischluft von draußen.",
 23629:"Luftqualität (flüchtige organische Stoffe, VOC) der Außenluft.",
 23633:"Temperatur der aus den Räumen abgesaugten Luft.",
 23627:"Luftfeuchte der Raumabluft – Basis für die Feuchteregelung.",
 23628:"Luftqualität der Raumabluft (Geruch/Schadstoffe, VOC).",
 28940:"CO₂-Gehalt der Raumluft – Indikator für verbrauchte Luft.",
 23634:"Leistung des Fortluftventilators (Ausstoß der verbrauchten Luft nach draußen).",
}

# Übersetzung der Bezeichnungen (Bereiche, Unterüberschriften, Wertnamen) für die Werte-Seite
DESC_EN = {
 31903:"Refrigerant circuit: air temperature at the evaporator inlet (outdoor unit). Data point 60-7-262, calibrated against the compressor controller (pCO 0106).",
 31905:"Refrigerant circuit: suction-gas temperature before the compressor. Data point 60-7-263 (pCO 0107). Suction gas − superheat = evaporating temperature.",
 31907:"Refrigerant circuit: hot-gas / compressor temperature after the compressor. Data point 60-7-264 (pCO 0108).",
 31913:"Refrigerant circuit: suction-gas superheat in kelvin (suction gas − evaporating temperature from the low pressure). Data point 60-7-514 (pCO 0202), resolution 0.01 K.",
 31915:"Refrigerant circuit: low pressure (relative) on the suction side in bar. Data point 60-7-518 (pCO 0206), resolution 0.01 bar. Very low at cold start → fault B:02.",
 31917:"Refrigerant circuit: high pressure (relative) on the discharge side in bar. Data point 60-7-519 (pCO 0207), resolution 0.01 bar. Standstill ≈ low pressure + 0.1 bar; DHW charging 32–35 bar, cooling ≈ 22 bar.",
 31921:"Refrigerant circuit: actual compressor speed in % (data point 60-7-1282). Equals the outdoor unit modulation; 0 at standstill. Assignment probable (calibrated against RS485 dp 30).",
 1477:"Current outdoor temperature (heat-pump sensor). Basis for the weather-compensated heating curve.",
 1539:"Heat-generator status (heating, cooling, hot water, restart lock-out, start preparation, lock-out).",
 1534:"Hoval fault code (255 = no fault). Plain text W/B/E:no = warning/blocking/lock-out; meanings from our own analysis of the fault memory, not from a Hoval list.",
 1540:"Fault flag: 0 = no blocking/lock-out, 8 = blocking or lock-out active (warnings do not set it).",
 18726:"Current compressor output in percent. 0 % = off, 100 % = full load.",
 25611:"Electrical power currently drawn (power consumption of the heat pump).",
 25612:"Thermal output currently delivered to heating or hot water.",
 27467:"Coefficient of performance (COP): heat delivered divided by electricity used. Higher = more efficient.",
 18738:"Water pressure in the heating circuit. Normal approx. 1–2 bar. Too low → top up water.",
 18742:"Temperature of the heating water returning to the heat pump.",
 1525:"Temperature at the heat generator itself (internal flow of the heat pump).",
 18767:"Output the controller currently requests from the heat generator (active channel: heating, cooling or hot water). Rises shortly before a compressor start — early indicator, not a start criterion. −100 = no demand.",
 18768:"Shows whether any demand is pending at the heat generator (yes/no). Companion value to the output setpoint.",
 1478:"Selected operating mode of the heating circuit (automatic, comfort, eco, off …).",
 1501:"Current state of the heating circuit (heating, cooling, off …).",
 1510:"Currently measured room temperature of the heating circuit.",
 1493:"Currently valid room-temperature setpoint (results from the operating mode).",
 1513:"Flow: temperature of the warm water going into the underfloor heating.",
 1535:"Return: temperature of the water coming back from the underfloor heating.",
 1520:"Flow-temperature setpoint of the heating circuit (calculated from the heating curve).",
 1524:"Flow-temperature setpoint in cooling mode (slow underfloor cooling).",
 19658:"Mixing-valve position heating circuit 1 (Hoval: mixer HC1) — blends flow and return to the flow setpoint. Which floor/room this is, you assign yourself (file labels.json).",
 19659:"Mixing-valve position heating circuit 2 (Hoval: mixer HC2) — blends flow and return to the flow setpoint.",
 1496:"Selected operating mode of domestic hot water (automatic, normal, eco, off).",
 1500:"Current temperature in the hot-water tank (upper sensor).",
 27483:"Hot-water temperature at the second/lower tank sensor.",
 1499:"Currently valid hot-water setpoint.",
 1497:"Hot-water setpoint in normal mode. Adjustable via Loxone (writable).",
 1498:"Hot-water setpoint in eco/saving mode.",
 1504:"Current state of hot-water preparation (charging, ready, off …).",
 23622:"Selected operating mode of the ventilation unit.",
 23625:"Current ventilation modulation in percent (air-volume setpoint from operating mode and settings).",
 23623:"Fan-stage setpoint in normal mode.",
 23624:"Fan-stage setpoint in eco/saving mode.",
 23626:"Humidity setpoint – above it the ventilation may raise the stage.",
 23631:"Current control state of the ventilation.",
 23632:"Temperature of the fresh air drawn in from outside.",
 23629:"Air quality (volatile organic compounds, VOC) of the outdoor air.",
 23633:"Temperature of the air extracted from the rooms.",
 23627:"Humidity of the extract air – basis for humidity control.",
 23628:"Air quality of the extract air (odours/pollutants, VOC).",
 28940:"CO₂ content of the room air – indicator of stale air.",
 23634:"Output of the exhaust-air fan (actual air volume; discharges the used air to the outside).",
}
KEEPALIVE_LABEL_EN = {
    "Eingang Ext. Konstantanforderung Heizen → AUS": "Input ext. constant demand heating → OFF",
    "Eingang Ext. Konstantanforderung Kühlen → AUS": "Input ext. constant demand cooling → OFF",
    "Eingang Umschaltung Heizen/Kühlen → AUS": "Input heating/cooling changeover → OFF",
    "Regelstrategie 3 (Konstant) — redundant, schreibt auch Loxone": "Control strategy 3 (constant) — redundant, Loxone writes it too",
}
FEATURE_JS_EN = [
    ("'Eingang '+dp+' abschalten?\\n\\nDieser Eingang hält die bus-getriebene Steuerung. Abschalten nur für Tests – sonst kann Heizen/Kühlen ausfallen.'",
     "'Turn off input '+dp+'?\\n\\nThis input keeps the bus-driven control. Turn off only for tests – otherwise heating/cooling may fail.'"),
    ("'Keepalive wirklich abschalten?\\n\\nOhne Keepalive driften die bus-getriebenen Einstellungen evtl. weg – die relais-freie Heiz-/Kühlsteuerung kann ausfallen. Nur für Tests!'",
     "'Really turn off keepalive?\\n\\nWithout keepalive the bus-driven settings may drift – relay-free heating/cooling control can fail. Tests only!'"),
    ("'Dem Projekt helfen und Schwarmwissen einschalten?\\n\\nDein HoxPi sendet dann anonym, welche Datenpunkte antworten, und die Nummern der Störungen der letzten 90 Tage an öffentliche Nostr-Relays. Keine Messwerte, keine Adresse. Jederzeit hier abschaltbar.'",
     "'Help the project and turn on swarm knowledge?\\n\\nYour HoxPi will then anonymously send which datapoints answer and the numbers of the faults of the last 90 days to public Nostr relays. No measured values, no address. Can be turned off here at any time.'"),
    ("'\u2713 gespeichert'", "'\u2713 saved'"),
    ("'Fehler: '", "'Error: '"),
]
TR_LABEL = {
 "Wärmepumpe":"Heat pump","Heizung & Kühlung":"Heating & Cooling","Warmwasser":"Hot water","Wohnraumlüftung":"Ventilation",
 "Betrieb & Stufen":"Operation & levels",
 "🌳 Außenluft — Frischluft von draußen (rein)":"🌳 Outdoor air — fresh air from outside (in)",
 "➡️ Zuluft — in die Räume":"➡️ Supply air — into the rooms",
 "🏠 Abluft — Raumluft aus den Räumen (raus)":"🏠 Extract air — room air from the rooms (out)",
 "🌬️ Fortluft — Ausstoß nach draußen":"🌬️ Exhaust air — expelled outside",
 "Außentemperatur":"Outdoor temperature","Betriebsstatus":"Operating status","Fehlercode":"Fault code","Störungsflag":"Fault flag","Modulation Verdichter":"Compressor modulation",
 "Elektrische Leistung":"Electrical power","Heizleistung":"Heating power","Effizienz (Arbeitszahl)":"Efficiency (COP)",
 "Wasserdruck":"Water pressure","Rücklauf Wärmeerzeuger":"Return (heat generator)","WEZ-Temperatur":"Heat generator temp.",
 "Kältekreis":"Refrigerant circuit","Lufteintritt Verdampfer":"Evaporator air inlet","Sauggas-Temperatur":"Suction-gas temperature",
 "Heißgas / Verdichter-Temperatur":"Hot-gas / compressor temperature","Überhitzung":"Superheat","Niederdruck (relativ)":"Low pressure (relative)",
 "Hochdruck (relativ)":"High pressure (relative)","Verdichter-Istdrehzahl":"Compressor actual speed",
 "Leistungs-Sollwert":"Output setpoint","Anforderung an Wärmeerzeuger":"Demand on heat generator",
 "Betriebsart":"Operating mode","Status Heizkreis":"Heating circuit status","Raumtemperatur Ist":"Room temperature (actual)",
 "Raum-Sollwert":"Room setpoint","Vorlauf-Temperatur":"Flow temperature","Rücklauf-Temperatur":"Return temperature",
 "Sollwert Heizkreis":"Heating circuit setpoint","Sollwert Kühlmodus":"Cooling setpoint",
 "Mischer HK1":"Mixer HC1","Mischer HK2":"Mixer HC2",
 "Warmwasser Ist":"Hot water (actual)","Warmwasser Ist (Fühler 2)":"Hot water (sensor 2)","Warmwasser Sollwert":"Hot water setpoint",
 "Normal-Temperatur":"Normal temperature","Eco-Temperatur":"Eco temperature","Status Warmwasser":"Hot water status",
 "Betriebswahl":"Operation selection","Lüftung aktuell (Ist)":"Ventilation actual","Normalstufe (Soll)":"Normal level (set)",
 "Eco-Stufe (Soll)":"Eco level (set)","Feuchte-Sollwert":"Humidity setpoint","Status Regelung":"Control status",
 "Außenluft-Temperatur":"Outdoor air temperature","VOC Außenluft":"VOC outdoor air","Abluft-Temperatur":"Extract air temperature",
 "Feuchte Abluft":"Extract air humidity","VOC Abluft":"VOC extract air","CO₂ Abluft":"CO₂ extract air",
 "Lüfter (Abluft → Fortluft)":"Fan (extract → exhaust)",
 "Zuluft-Temperatur und -Feuchte stellt Hoval nicht über Modbus bereit (die HomeVent regelt das intern über die Wärmerückgewinnung).":
   "Hoval does not expose supply-air temperature and humidity over Modbus (the HomeVent regulates this internally via heat recovery).",
}
def tl(s):
    return L(s, TR_LABEL.get(s))

def desc(reg, name="", unit="", writable=None):
    en = curlang() == "en"
    d = (DESC_EN.get(reg) if en else None) or DESC.get(reg)
    if d: return d
    parts = []
    if name: parts.append(f"{name}.")
    parts.append(f"Hoval data point, Modbus register {reg}" if en else f"Hoval-Datenpunkt, Modbus-Register {reg}")
    if unit: parts.append(("Unit: " if en else "Einheit: ") + str(unit))
    if writable in (True, 1, "Yes", "yes", "Y", "y", "true", "True", "WAHR"):
        parts.append("writable via Loxone" if en else "über Loxone schreibbar")
    return " · ".join(parts)

def regmap():
    try: return {r["reg"]: r for r in json.load(open(REG_PATH, encoding="utf-8"))}
    except Exception: return {}

WHITELIST_PATH = P.WHITELIST
def load_whitelist():
    try:
        return set(int(x) for x in json.load(open(WHITELIST_PATH, encoding="utf-8")).get("allowed", []))
    except Exception:
        return set()
def save_whitelist(s):
    import tempfile, os as _os
    data = {"allowed": sorted(int(x) for x in s),
            "hinweis": "Schreib-Whitelist der HoxPi-Bridge. Wird ueber das Dashboard (Seite Register) verwaltet. Aenderungen wirken ohne Neustart.",
            "geaendert": datetime.datetime.now().isoformat(timespec="seconds")}
    fd, tmp = tempfile.mkstemp(dir=_os.path.dirname(WHITELIST_PATH))
    with _os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    _os.chmod(tmp, 0o644)  # welt-lesbar: MQTT-Dienst (User admin) muss die Liste lesen koennen
    _os.replace(tmp, WHITELIST_PATH)

REG_TEXTS_PATH = P.REG_TEXTS
_rtc = {"v": None}
def reg_texts():
    if _rtc["v"] is None:
        try: _rtc["v"] = json.load(open(REG_TEXTS_PATH, encoding="utf-8"))
        except Exception: _rtc["v"] = {}
    return _rtc["v"]
def rt_name(reg, fallback=""):
    t = reg_texts().get(str(reg), {})
    n = (t.get("ne") if curlang() == "en" else t.get("nd")) or t.get("nd")
    return n or fallback
def rt_desc(reg):
    t = reg_texts().get(str(reg), {})
    if curlang() == "en":
        return t.get("ed") or t.get("dd") or ""
    return t.get("dd") or ""

def net_info():
    import subprocess
    try:
        con = subprocess.run(["nmcli","-t","-f","NAME,DEVICE","con","show","--active"],
                             capture_output=True, text=True, timeout=6).stdout
        name = next((l.rsplit(":",1)[0] for l in con.splitlines() if l.endswith(":eth0")), None)
        if not name: return None
        g = subprocess.run(["nmcli","-g","ipv4.method,ipv4.addresses,ipv4.gateway,ipv4.dns","con","show",name],
                           capture_output=True, text=True, timeout=6).stdout.splitlines()
        cur = subprocess.run(["ip","-4","-br","addr","show","eth0"], capture_output=True, text=True, timeout=6).stdout.split()
        return {"con": name, "method": (g[0] if len(g) > 0 else ""), "addr": (g[1] if len(g) > 1 else ""),
                "gw": (g[2] if len(g) > 2 else ""), "dns": (g[3] if len(g) > 3 else ""),
                "live": (cur[2] if len(cur) > 2 else "?")}
    except Exception:
        return None

def _tmpfile(target):
    """Eindeutige tmp-Datei im Zielordner (mkstemp, O_EXCL): kein Symlink-Trick, keine Kollision."""
    import tempfile as _tf
    fd, tmp = _tf.mkstemp(prefix=".hoxpi-", suffix=".tmp", dir=os.path.dirname(target) or ".")
    os.close(fd)
    # mkstemp legt mit 600 an. Rechte und Besitzer des Ziels uebernehmen, sonst koennen die
    # Cronjobs des Dienstbenutzers (Keepalive, Sollzustand, Waechter) die Datei nach dem
    # ersten Speichern im Dashboard nicht mehr lesen.
    try:
        st = os.stat(target)
        os.chmod(tmp, st.st_mode & 0o777)
        try: os.chown(tmp, st.st_uid, st.st_gid)
        except OSError: pass
    except OSError:
        os.chmod(tmp, 0o664)
    return tmp

# ---------- 2FA (TOTP) für Schreibaktionen ----------
AUTH_PATH = P.AUTH
SESSIONS = {}          # token -> ablauf (unix)
_auth_pending = {}     # setup-cookie -> secret (je Browser eigenes Setup-Geheimnis, 22.11.2026)
_auth_tries = {}       # client-ip -> [timestamps fehlgeschlagener Versuche] (Rate-Limit je Client)
_auth_lock = threading.Lock()
_totp_last = {"step": None}   # zuletzt verbrauchter TOTP-Zeitschritt (kein Wiederverwenden)
MAX_BODY = 65536

# ---------- Schutz gegen CSRF / DNS-Rebinding (22.11.2026) ----------
# Eine fremde Webseite im Browser eines LAN-PCs kann sonst POSTs an das Dashboard
# schicken (text/plain braucht keinen Preflight) oder es per DNS-Rebinding auslesen.
# Erlaubt sind Host-Namen: IP-Adressen, localhost, der Rechnername (+ .local) und
# die Namen in HOXPI_ALLOWED_HOSTS (kommagetrennt, z. B. fuer einen Reverse-Proxy).
def _host_only(hostport):
    h = (hostport or "").strip().lower().rstrip(".")
    if h.startswith("["):
        return h[1:].split("]", 1)[0]
    if h.count(":") == 1:
        h = h.split(":", 1)[0]
    return h

def host_ok(hostport):
    import ipaddress, socket as _so
    h = _host_only(hostport)
    if not h:
        return False
    try:
        ipaddress.ip_address(h)
        return True
    except ValueError:
        pass
    names = {"localhost"}
    try:
        hn = _so.gethostname().lower()
        names |= {hn, hn + ".local"}
    except Exception:
        pass
    names |= {x.strip().lower() for x in os.environ.get("HOXPI_ALLOWED_HOSTS", "").split(",") if x.strip()}
    return h in names

def auth_secret():
    try:
        return json.load(open(AUTH_PATH, encoding="utf-8")).get("secret")
    except Exception:
        return None

def auth_enabled():
    return auth_secret() is not None

def _totp(secret_b32, t=None, step=30, digits=6):
    import hmac, hashlib, struct, base64
    key = base64.b32decode(secret_b32)
    counter = int((_time.time() if t is None else t) // step)
    h = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    o = h[19] & 0xF
    code = (struct.unpack(">I", h[o:o + 4])[0] & 0x7FFFFFFF) % (10 ** digits)
    return str(code).zfill(digits)

def totp_ok(secret, code, consume=True):
    import hmac as _hm
    code = (code or "").strip().replace(" ", "")
    if not (len(code) == 6 and code.isdigit()):
        return False
    now = _time.time()
    for d in (-1, 0, 1):
        step = int((now + d * 30) // 30)
        if _hm.compare_digest(_totp(secret, now + d * 30), code):
            if consume:
                if _totp_last["step"] is not None and step <= _totp_last["step"]:
                    return False          # Code schon verbraucht (Replay)
                _totp_last["step"] = step
            return True
    return False

def auth_try(ip, check_only=False):
    """Rate-Limit je Client: max. 8 Fehlversuche / 5 min. Gibt False zurueck, wenn gesperrt."""
    now = _time.time()
    with _auth_lock:
        lst = [t for t in _auth_tries.get(ip, []) if now - t < 300]
        _auth_tries[ip] = lst
        return len(lst) < 8

def auth_fail(ip):
    with _auth_lock:
        _auth_tries.setdefault(ip, []).append(_time.time())

def new_session():
    import secrets as _secrets
    tok = _secrets.token_hex(16)
    SESSIONS[tok] = _time.time() + 30 * 86400
    return tok

def gen_secret():
    import secrets as _secrets, base64
    return base64.b32encode(_secrets.token_bytes(20)).decode()

def qr_svg(uri):
    try:
        import qrcode, qrcode.image.svg, io
        img = qrcode.make(uri, image_factory=qrcode.image.svg.SvgPathImage, box_size=5)
        b = io.BytesIO(); img.save(b)
        s = b.getvalue().decode()
        s = s[s.find("<svg"):]
        import re as _re
        s = _re.sub(r'width="[^"]*"', 'width="230"', s, count=1)
        s = _re.sub(r'height="[^"]*"', 'height="230"', s, count=1)
        return s
    except Exception:
        return ""

# ---------- 1-Klick-Setup fuer Claude Desktop ----------
def claude_setup_ps1(host):
    return """$ErrorActionPreference = 'Stop'
Write-Host '=== HoxPi -> Claude Desktop Einrichtung ==='
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
  Write-Host 'Node.js fehlt! Die Download-Seite wird geoeffnet - installieren, dann Setup erneut ausfuehren.'
  Start-Process 'https://nodejs.org/'
  exit 1
}
Write-Host 'Beende Claude (falls offen) ...'
Get-Process claude -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 5
# Ziel-Configs: klassisch + Microsoft-Store (MSIX-virtualisiert), beide bedienen
$targets = @()
$classic = Join-Path $env:APPDATA 'Claude'
if (Test-Path $classic) { $targets += (Join-Path $classic 'claude_desktop_config.json') }
$pkg = Get-ChildItem (Join-Path $env:LOCALAPPDATA 'Packages') -Directory -Filter 'Claude_*' -ErrorAction SilentlyContinue | Select-Object -First 1
if ($pkg) {
  $vdir = Join-Path $pkg.FullName 'LocalCache\\Roaming\\Claude'
  New-Item -ItemType Directory -Force -Path $vdir | Out-Null
  $targets += (Join-Path $vdir 'claude_desktop_config.json')
}
if ($targets.Count -eq 0) { $targets = @(Join-Path $classic 'claude_desktop_config.json') }
foreach ($p in $targets) {
  Write-Host ('Konfiguration: ' + $p)
  if (Test-Path $p) { $cfg = Get-Content $p -Raw | ConvertFrom-Json; Copy-Item $p ($p + '.bak') -Force }
  else { $cfg = [PSCustomObject]@{} }
  if (-not $cfg.PSObject.Properties['mcpServers']) {
    $cfg | Add-Member -MemberType NoteProperty -Name mcpServers -Value ([PSCustomObject]@{})
  }
  $hox = [PSCustomObject]@{ command = 'npx'; args = @('-y','mcp-remote','http://HOSTIP:8808/mcp','--allow-http') }
  if ($cfg.mcpServers.PSObject.Properties['hoxpi']) { $cfg.mcpServers.hoxpi = $hox }
  else { $cfg.mcpServers | Add-Member -MemberType NoteProperty -Name hoxpi -Value $hox }
  $json = $cfg | ConvertTo-Json -Depth 10
  $enc = New-Object System.Text.UTF8Encoding($false)
  try { [System.IO.File]::WriteAllText($p, $json, $enc) }
  catch { Start-Sleep 3; [System.IO.File]::WriteAllText($p, $json, $enc) }
}
Write-Host 'HoxPi eingetragen. Claude wird gestartet...'
$gestartet = $false
if ($pkg) {
  $app = Get-StartApps | Where-Object { $_.AppID -like ($pkg.Name + '*') } | Select-Object -First 1
  if ($app) { Start-Process ('shell:AppsFolder\\' + $app.AppID); $gestartet = $true }
}
if (-not $gestartet) {
  $exe = Join-Path $env:LOCALAPPDATA 'AnthropicClaude\\claude.exe'
  if (Test-Path $exe) { Start-Process $exe; $gestartet = $true }
}
if (-not $gestartet) { Write-Host 'Bitte Claude manuell starten.' }
Write-Host 'FERTIG! In Claude einfach fragen: Wie geht es meiner Heizung?'
""".replace("HOSTIP", host)

def claude_setup_bat(host):
    lines = ["@echo off",
             "echo === HoxPi: Claude Desktop wird eingerichtet ===",
             "powershell -NoProfile -ExecutionPolicy Bypass -Command \"Invoke-RestMethod http://HOSTIP/hoxpi-claude-setup.ps1 | Invoke-Expression\"".replace("HOSTIP", host),
             "echo.",
             "pause"]
    return "\r\n".join(lines) + "\r\n"

def claude_setup_sh(host):
    return """#!/bin/bash
# HoxPi -> Claude Desktop (macOS). Ausfuehren: bash hoxpi-claude-setup.sh
command -v node >/dev/null || { echo "Node.js fehlt: https://nodejs.org"; exit 1; }
osascript -e 'quit app "Claude"' 2>/dev/null; sleep 2
python3 - << 'EOF'
import json, os, shutil
p = os.path.expanduser('~/Library/Application Support/Claude/claude_desktop_config.json')
cfg = {}
if os.path.exists(p):
    shutil.copy(p, p + '.bak')
    cfg = json.load(open(p))
cfg.setdefault('mcpServers', {})['hoxpi'] = {
    "command": "npx", "args": ["-y", "mcp-remote", "http://HOSTIP:8808/mcp", "--allow-http"]}
json.dump(cfg, open(p, 'w'), indent=2)
print('HoxPi eingetragen.')
EOF
open -a Claude 2>/dev/null || echo "Bitte Claude manuell starten."
echo "FERTIG! In Claude einfach fragen: Wie geht es meiner Heizung?"
""".replace("HOSTIP", host)

# Eigene Zuordnung pro Anlage: labels.json = {"19659":"Untergeschoss", ...}
BRIDGE_STATE_PATH = P.BRIDGE_STATE
def bridge_state():
    """R8b: Zustandsbericht der Bridge (alle 15 s); {} wenn fehlt/aelter als 3 min."""
    try:
        if _time.time() - os.path.getmtime(BRIDGE_STATE_PATH) > 180: return {}
        with open(BRIDGE_STATE_PATH, encoding="utf-8") as f: st = json.load(f)
        return st if isinstance(st, dict) else {}
    except Exception:
        return {}
def cache_stale_note():
    """Banner-Text, solange Werte noch aus dem Warm-Cache stammen (nach Bridge-Neustart)."""
    st = bridge_state()
    n = int(st.get("stale") or 0)
    if n <= 0: return ""
    age = int(st.get("cache_age_s") or 0) // 60
    up = int(_time.time() - float(st.get("start") or _time.time())) // 60
    return L(f"Warm-Cache: {n} von {st.get('cache_loaded', '?')} Werten stammen noch vom Stand vor dem Brücken-Neustart (Sicherung {age} min alt, Brücke läuft seit {up} min) – der Regler hat sie noch nicht neu geliefert. Diese Register bleiben bis dahin schreibgesperrt.",
             f"Warm cache: {n} of {st.get('cache_loaded', '?')} values still come from before the bridge restart (snapshot {age} min old, bridge up for {up} min) – the controller has not re-sent them yet. Those registers stay write-protected until then.")
LABELS_PATH = P.LABELS
_lblc = {"t": 0, "v": {}}
def get_labels():
    now = _time.time()
    if now - _lblc["t"] < 15: return _lblc["v"]
    try: v = {str(k): val for k, val in json.load(open(LABELS_PATH, encoding="utf-8")).items()}
    except Exception: v = {}
    _lblc["t"] = now; _lblc["v"] = v; return v

def read_modbus(regs):
    out = {r: None for r in regs}
    try:
        from pymodbus.client import ModbusTcpClient
        c = ModbusTcpClient(MODBUS_HOST, port=MODBUS_PORT, timeout=3)
        if not c.connect(): return out, False
        for reg in regs:
            rr = c.read_holding_registers(reg, count=1, slave=1)
            if not rr.isError(): out[reg] = rr.registers[0]
        c.close(); return out, True
    except Exception:
        return out, False

_allcache = {"t": 0, "v": {}}
def read_all(regs):
    now = _time.time()
    if now - _allcache["t"] < 8 and _allcache["v"]: return _allcache["v"]
    vals = {}
    try:
        from pymodbus.client import ModbusTcpClient
        c = ModbusTcpClient(MODBUS_HOST, port=MODBUS_PORT, timeout=4)
        if c.connect():
            for reg in regs:
                rr = c.read_holding_registers(reg, count=1, slave=1)
                if not rr.isError(): vals[reg] = rr.registers[0]
            c.close()
    except Exception: pass
    if vals: _allcache["t"] = now; _allcache["v"] = vals
    return vals

def _missing_word(raw, reg, signed):
    # AF1 and HomeVent intake use signed tenths. 0xffff means -0.1 °C here.
    return raw == 0x8000 or (raw == 0xFFFF and not (signed and reg in (1477, 23632)))

def fmt(raw, unit, dec, signed, reg=None):
    if raw is None: return "—", "muted"
    if unit == "ST_HC":  return st_txt(ST_HC, ST_HC_EN, raw), ("bad" if raw == 12 else "ok")
    if unit == "ST_DHW": return st_txt(ST_DHW, ST_DHW_EN, raw), ("bad" if raw == 5 else "ok")
    if unit == "ST_HP":  return st_txt(ST_HP, ST_HP_EN, raw), ("bad" if raw in (11, 12, 17, 55) else "ok")
    if unit == "ERRCODE":
        txt, bad = fehlercode_txt(raw)
        return txt, ("bad" if bad else "ok")
    if unit == "FAULTFLAG":
        if raw in (0xFF, 0xFFFF): return "—", "muted"
        return (L("Blockierung/Verriegelung aktiv", "blocking/lock-out active"), "bad") if raw else (L("keine", "none"), "ok")
    if unit == "PWRSET":
        # reg 18767: S16/10. -127,0 = Ungueltig-Marker, -100,0 = gueltig "fordert nichts an"
        v = (raw - 65536 if raw > 32767 else raw) / 10.0
        if v <= -120: return "—", "muted"
        if v <= -99.5: return L("keine Anforderung", "no demand"), "muted"
        return f"{v:.1f}".replace(".", ",") + " %", "val"
    if unit == "REQ":
        # reg 18768: U8, 0 = keine Anforderung, >0 = Anforderung aktiv
        if raw == 0xFF: return "—", "muted"
        return (L("ja", "yes"), "ok") if raw else (L("nein", "no"), "muted")
    if _missing_word(raw, reg, signed): return "—", "muted"
    if (not signed) and dec == 0 and raw == 0xFF: return "—", "muted"
    v = raw - 65536 if (signed and raw > 32767) else raw
    if dec: v = v / (10 ** dec)
    if v in (3276.7, -3276.8, 6553.5): return "—", "muted"
    s = f"{v:.{dec}f}".replace(".", ",") if dec else f"{v}"
    return f"{s} {unit}".strip(), "val"

def decode_reg(r, raw):
    if raw is None: return "—", True
    t = (r.get("type") or "").upper(); dec = r.get("decimal") or 0
    if t in ("U32", "S32"): return "—", True
    if _missing_word(raw, r.get("reg"), t == "S16"): return "—", True
    if t in ("U8", "S8"): raw &= 0xFF
    if t == "U8" and dec == 0 and raw == 0xFF: return "—", True
    v = raw
    if t == "S16" and raw > 32767: v = raw - 65536
    elif t == "S8" and raw > 127: v = raw - 256
    if dec: v = v / (10 ** dec)
    if v in (3276.7, -3276.8, 6553.5): return "—", True
    s = (f"{v:.{dec}f}".replace(".", ",") if dec else f"{v}")
    return f"{s} {r.get('unit') or ''}".strip(), False

HA_UNITS = {"°C","%","bar","kW","kWh","Wh","W","V","A","Hz","h","min","l/h","m³/h","rpm","ppm","K","%RH"}

def ha_yaml(host="192.0.2.50"):
    m = regmap()
    L = ["# HoxPi -> Home Assistant (Modbus TCP) - automatisch erzeugt",
         "# Einbau: Datei nach  <config>/packages/hoxpi.yaml  kopieren.",
         "# In configuration.yaml muss stehen:",
         "#   homeassistant:",
         "#     packages: !include_dir_named packages",
         "# Danach Home Assistant neu starten - alle Sensoren erscheinen automatisch.",
         "modbus:",
         "  - name: hoxpi",
         "    type: tcp",
         f"    host: {host}",
         "    port: 502",
         "    delay: 2",
         "    message_wait_milliseconds: 30",
         "    timeout: 5",
         "    sensors:"]
    for reg in sorted(m):
        r = m[reg]
        t = (r.get("type") or "").upper()
        if t in ("U32", "S32", ""):  # nur sauber unterstuetzte 16-bit-Register
            continue
        dec = int(r.get("decimal") or 0)
        dtype = "int16" if t in ("S8", "S16") else "uint16"
        scale = {0:"1",1:"0.1",2:"0.01",3:"0.001"}.get(dec, str(10 ** (-dec)))
        name = (r.get("name") or f"Register {reg}").replace('"', "'").strip()
        unit = (r.get("unit") or "").strip()
        L += [f'      - name: "HoxPi {name}"',
              f"        unique_id: hoxpi_{reg}",
              f"        slave: 1",
              f"        address: {reg}",
              f"        input_type: holding",
              f"        data_type: {dtype}",
              f"        scale: {scale}",
              f"        precision: {dec}"]
        if unit in HA_UNITS:
            L.append(f'        unit_of_measurement: "{unit}"')
        L.append(f"        scan_interval: 30")
    return "\n".join(L) + "\n"

CSS = f"""
*{{box-sizing:border-box}}
body{{font-family:'Segoe UI',system-ui,sans-serif;margin:0;background:#eceff3;color:#222b36}}
header{{background:#fff;border-bottom:3px solid {HOVAL_RED};padding:.7rem 1.3rem;
 display:flex;align-items:center;gap:1.3rem;flex-wrap:wrap;position:sticky;top:0;z-index:9;
 box-shadow:0 1px 6px rgba(0,0,0,.06)}}
.logo{{display:inline-flex;flex-direction:column;line-height:1.05}}
.logo .word{{font-weight:800;font-size:1.28rem;color:#1c2531;letter-spacing:.3px}}
.logo .xg{{color:#69b41e}}
.logo .bar{{display:flex;gap:3px;margin-top:4px}}
.logo .bar i{{height:4px;width:19px;border-radius:2px}}
.logo .bar i:nth-child(1){{background:#e2001a}}
.logo .bar i:nth-child(2){{background:#c2185b}}
.logo .bar i:nth-child(3){{background:#69b41e}}
.brand{{color:#6c7787;font-weight:500;font-size:.9rem}}
nav{{display:flex;gap:.3rem;flex-wrap:wrap}}
nav a{{color:#5a6675;text-decoration:none;padding:.4rem .8rem;border-radius:7px;font-size:.93rem;font-weight:500}}
nav a:hover{{background:#f3f4f7;color:{HOVAL_RED}}}
nav a.act{{background:{HOVAL_RED};color:#fff}}
main{{max-width:1040px;margin:0 auto;padding:1.3rem}}
h1{{font-size:1.5rem;margin:.3rem 0 1.1rem;color:#1c2531}}
.domain{{background:#fff;border-radius:15px;box-shadow:0 2px 10px rgba(20,30,50,.07);
 margin:1.3rem 0;border:1px solid #e6e9ef}}
.dh{{display:flex;align-items:center;gap:.7rem;padding:.9rem 1.2rem;border-radius:15px 15px 0 0;
 background:linear-gradient(90deg,{HOVAL_RED},#ff4d34);color:#fff}}
.dh .ic{{font-size:1.5rem;filter:saturate(0) brightness(5)}}
.dh h2{{margin:0;font-size:1.2rem;font-weight:700}}
.dbody{{padding:1rem 1.2rem 1.2rem}}
.sub{{font-size:.9rem;color:#8893a2;font-weight:700;text-transform:uppercase;letter-spacing:.4px;
 margin:1.1rem 0 .5rem;border-left:3px solid #c2185b;padding-left:.5rem}}
.cards{{display:grid;grid-template-columns:repeat(auto-fill,minmax(215px,1fr));gap:.6rem}}
.card{{background:#f7f9fc;border:1px solid #e6ebf1;border-radius:11px;padding:.65rem .85rem;position:relative;cursor:help}}
.tt{{position:absolute;left:0;top:calc(100% + 6px);z-index:50;display:none;width:235px;
 background:#1c2531;color:#fff;font-size:.78rem;font-weight:400;line-height:1.45;
 padding:.5rem .65rem;border-radius:8px;box-shadow:0 8px 24px rgba(20,30,50,.28);
 text-transform:none;letter-spacing:normal;white-space:normal}}
.tt::before{{content:"";position:absolute;left:18px;top:-5px;width:9px;height:9px;
 background:#1c2531;transform:rotate(45deg)}}
.card:hover .tt{{display:block}}
.card .n{{font-size:.8rem;color:#6c7787}}
.card .v{{font-size:1.32rem;font-weight:650;margin-top:.15rem;color:#1c2531}}
.val{{color:#1c2531}}.ok{{color:#0a8f4f}}.bad{{color:#d6202f}}.muted{{color:#aab2bd}}
.note-card{{grid-column:1/-1;background:#fff7e6;border:1px solid #f0d9a8;border-radius:11px;
 padding:.7rem .9rem;color:#8a6d2e;font-size:.9rem}}
table{{border-collapse:collapse;width:100%;font-size:.9rem;margin-top:.4rem;background:#fff;border-radius:10px;overflow:hidden}}
th,td{{border-bottom:1px solid #eceff3;padding:.45rem .6rem;text-align:left}}
th{{color:#7a8694;font-weight:600;background:#f7f9fc}}
td code{{color:#c2185b;font-weight:600}}
.pill{{display:inline-block;background:#f3f4f7;border:1px solid #e1e5ec;border-radius:6px;padding:.1rem .5rem;font-size:.8rem;color:#5a6675}}
.note{{background:#eef6ff;border:1px solid #cfe2f7;border-radius:11px;padding:.8rem 1.1rem;color:#2b5378;font-size:.92rem}}
.note.warn{{background:#fff3e6;border-color:#f3cf9e;color:#8a5a1e}}
.note.ok{{background:#eafaf1;border-color:#bce7cd;color:#1c6b3f}}
.grid3{{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:.7rem;margin:.7rem 0}}
p{{line-height:1.6;color:#3a4554}} ul{{line-height:1.7;color:#3a4554}}
h2.sec{{font-size:1.15rem;color:{HOVAL_RED};margin:1.6rem 0 .5rem}}
footer{{color:#9aa3af;font-size:.8rem;text-align:center;padding:1.6rem}}
svg{{width:100%;max-width:920px;display:block;margin:.4rem auto}}
.ze{{display:inline-block;background:#eef2ff;color:#3a4ea8;border:1px solid #d4ddf7;border-radius:5px;
 padding:.02rem .35rem;font-size:.72rem;margin-left:.35rem;vertical-align:middle}}
.langsw{{display:flex;gap:.4rem;align-items:center;margin-left:auto}}
.langsw a{{display:inline-flex;border:2px solid transparent;border-radius:5px;overflow:hidden;
 opacity:.5;line-height:0;box-shadow:0 1px 3px rgba(0,0,0,.18)}}
.langsw a.on{{opacity:1;border-color:#1c2531}}
.langsw svg{{display:block;margin:0;width:34px;height:22px}}
"""

FLAG_DE = ('<svg viewBox="0 0 36 24" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
 '<rect x="0" y="0" width="18" height="8" fill="#000"/><rect x="0" y="8" width="18" height="8" fill="#dd0000"/>'
 '<rect x="0" y="16" width="18" height="8" fill="#ffce00"/>'
 '<rect x="18" y="0" width="18" height="8" fill="#ed2939"/><rect x="18" y="8" width="18" height="8" fill="#fff"/>'
 '<rect x="18" y="16" width="18" height="8" fill="#ed2939"/></svg>')
FLAG_EN = ('<svg viewBox="0 0 36 24" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
 '<rect x="0" y="0" width="18" height="24" fill="#012169"/>'
 '<path d="M0,0 L18,24 M18,0 L0,24" stroke="#fff" stroke-width="4"/>'
 '<path d="M0,0 L18,24 M18,0 L0,24" stroke="#c8102e" stroke-width="1.6"/>'
 '<rect x="6.5" y="0" width="5" height="24" fill="#fff"/><rect x="0" y="9.5" width="18" height="5" fill="#fff"/>'
 '<rect x="7.7" y="0" width="2.6" height="24" fill="#c8102e"/><rect x="0" y="10.7" width="18" height="2.6" fill="#c8102e"/>'
 '<rect x="18" y="0" width="18" height="24" fill="#fff"/>'
 '<rect x="18" y="0" width="18" height="4" fill="#b22234"/><rect x="18" y="8" width="18" height="4" fill="#b22234"/>'
 '<rect x="18" y="16" width="18" height="4" fill="#b22234"/>'
 '<rect x="18" y="0" width="9" height="11" fill="#3c3b6e"/>'
 '<circle cx="20" cy="2.3" r="0.7" fill="#fff"/><circle cx="23" cy="2.3" r="0.7" fill="#fff"/><circle cx="25.8" cy="2.3" r="0.7" fill="#fff"/>'
 '<circle cx="21.5" cy="5" r="0.7" fill="#fff"/><circle cx="24.3" cy="5" r="0.7" fill="#fff"/>'
 '<circle cx="20" cy="7.7" r="0.7" fill="#fff"/><circle cx="23" cy="7.7" r="0.7" fill="#fff"/><circle cx="25.8" cy="7.7" r="0.7" fill="#fff"/></svg>')

PIPHOST_JS = ('<script>/*piphost-rewrite*/(function(){var h=location.hostname;''if(!h||h==="192.0.2.50")return;''document.querySelectorAll("main code, main .v, main pre").forEach(function(el){''if(el.textContent.indexOf("192.0.2.50")>=0)''el.textContent=el.textContent.replace(/192\\.0\\.2\\.50/g,h);});})();</script>')

UPDATE_F = P.UPDATE_F

def update_info():
    """Ergebnis von tools/hoxpi_update_check.py (leer, wenn abgeschaltet oder nie gelaufen)."""
    try:
        with open(UPDATE_F, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}

SCHWARM_F = P.SCHWARM_F

def schwarm_info():
    """Ergebnis von tools/hoxpi_schwarm.py (leer, wenn abgeschaltet oder nie gelaufen)."""
    try:
        with open(SCHWARM_F, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}

def schwarm_panel():
    """Hinweise aus dem Schwarm. Alles aus der Datei wird als fremder Text behandelt (escaped, Zahlen geprueft)."""
    g = schwarm_info().get("swarm")
    if not isinstance(g, dict):
        return ""
    def items(lst, text):
        out = []
        for it in (lst if isinstance(lst, list) else [])[:40]:
            if not isinstance(it, dict): continue
            reg = it.get("reg"); n = it.get("ok") if it.get("ok") else it.get("never")
            if not isinstance(n, int): continue
            label = (f"{reg} {rt_name(reg)}" if isinstance(reg, int) else str(it.get("dp", ""))[:24])
            out.append("<li><code>" + html.escape(label) + "</code> – " + html.escape(text % n) + "</li>")
        return out
    a = items(g.get("only_me_dead"), L("antwortet bei %d baugleichen Anlagen, bei dir nicht (Fühler nicht verbaut oder nicht angeschlossen?)",
                                       "answers on %d systems of the same build but not on yours (sensor not fitted or not connected?)"))
    b = items(g.get("dead_everywhere"), L("antwortet bei keiner von %d Anlagen (bei dir also kein Fehler)",
                                          "answers on none of %d systems (so not a fault on yours)"))
    fl = []
    mine = set(x for x in g.get("my_faults", []) if isinstance(x, int)) if isinstance(g.get("my_faults"), list) else set()
    for c, n in list(g.get("faults", {}).items())[:15] if isinstance(g.get("faults"), dict) else []:
        if not (str(c).isdigit() and isinstance(n, int)): continue
        k = int(c) + 1
        fl.append("<li><code>%s:%02d</code> (Code %d) – %s%s</li>" % ("IWBE"[(k >> 6) & 3], k & 63, int(c),
                  html.escape(L("bei %d von %d Anlagen in den letzten 90 Tagen", "on %d of %d systems in the last 90 days") % (n, g.get("fault_peers", 0) if isinstance(g.get("fault_peers"), int) else 0)),
                  (" · <b>" + L("auch bei dir","also on yours") + "</b>") if int(c) in mine else ""))
    if not (a or b or fl):
        return ('<div class="note" style="margin:.2rem 0 .8rem">' + L("Noch keine Hinweise. Eine Aussage braucht mindestens 3 baugleiche Anlagen im Schwarm.",
                "No hints yet. A statement needs at least 3 systems of the same build in the swarm.") + '</div>')
    def block(title, lst):
        return ('<details style="margin:.3rem 0"><summary style="cursor:pointer;font-weight:600">' + html.escape(title) + f' ({len(lst)})</summary>'
                '<ul style="line-height:1.7;font-size:.88rem">' + "".join(lst) + '</ul></details>') if lst else ""
    return ('<div style="padding:.2rem 0 .8rem;border-bottom:1px solid #eceff3">'
            + block(L("Nur bei dir ohne Antwort","Silent only on yours"), a)
            + block(L("Überall ohne Antwort","Silent everywhere"), b)
            + block(L("Häufige Störungen im Schwarm","Common faults in the swarm"), fl) + '</div>')

def update_banner():
    u = update_info()
    if not u.get("update_available"):
        return ""
    v = html.escape(str(u.get("latest", "")))
    url = str(u.get("url", ""))
    if not url.startswith("https://github.com/newstedaut/HoxPi/"):
        url = "https://github.com/newstedaut/HoxPi/releases/latest"
    return ('<div class="note" style="margin:.6rem auto;max-width:1100px">\U0001F514 '
            + L(f"HoxPi {v} ist verfügbar (installiert: {html.escape(str(u.get('installed') or '?'))}).",
                f"HoxPi {v} is available (installed: {html.escape(str(u.get('installed') or '?'))}).")
            + f' <a href="{html.escape(url)}" target="_blank" rel="noopener">' + L("Was ist neu?", "What's new?") + '</a></div>')

def bridge_live():
    """True while the bridge has written its state file within the last 3 minutes."""
    return bool(bridge_state())

def installed_version():
    try:
        with open(P.VERSION_F, encoding="utf-8") as f: return f.read(32).strip()
    except OSError:
        return ""

AUTOUPDATE_PY = "/usr/local/lib/hoxpi/hoxpi_autoupdate.py" if P.LEGACY else os.path.join(P.CODE, "hoxpi_autoupdate.py")
SCHWARM_PY = os.path.join(P.HOME if P.LEGACY else P.CODE, "hoxpi_schwarm.py")

ROOM_PAGE = r"""<!doctype html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>HoxPi · Wohnraum</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#081621;color:#f6fafb;font-family:system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{width:min(100%,1500px);margin:auto;padding:3vw;display:flex;flex-direction:column;gap:2.4vh;min-height:100vh;min-height:100svh}
header,footer,.row{display:flex;align-items:center;justify-content:space-between;gap:12px}
a,button{color:inherit;text-decoration:none;background:none;border:0;font:inherit;min-height:44px;display:inline-flex;align-items:center;gap:10px;cursor:pointer}
a{font-size:clamp(19px,2.4vw,36px);font-weight:650;letter-spacing:-.04em}
svg{display:block}[hidden]{display:none}button{padding:8px 12px;border-radius:12px;background:#ffffff0b}
header time{font-weight:550;font-size:clamp(20px,2.6vw,42px)}
.hero{border-radius:24px;position:relative;overflow:hidden;background:linear-gradient(125deg,#18364d,#355675);isolation:isolate;flex:1;display:flex;flex-direction:column;align-items:start;justify-content:center;min-height:205px;padding:3vw 4vw}
.land{position:absolute;inset:0;width:100%;height:100%;z-index:-2}
.hero:after{content:'';position:absolute;inset:0;background:linear-gradient(95deg,#102a40 0%,#102a40ee 20%,#102a4000 76%);z-index:-1}
h1,p{margin:0}h1{font-size:clamp(17px,2.3vw,34px);font-weight:500;max-width:85%;overflow-wrap:anywhere}
#main{font-size:clamp(70px,min(13vw,20vh),186px);line-height:1.15;letter-spacing:-.06em;font-weight:450}
small{font-size:.46em;letter-spacing:0;font-weight:400;vertical-align:top;display:inline-block;margin:.26em 0 0 .23em}
#mode{font-size:clamp(15px,1.9vw,30px);color:#abf2df}
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:1.2vw}
article{background:#102634;border:1px solid #203644;border-radius:18px;padding:1.8vw}
.label{display:flex;align-items:center;gap:.55em;color:#c5d6e0;font-size:clamp(14px,1.65vw,26px)}
.label svg{width:1.35em;height:1.35em;stroke:var(--tone);stroke-width:1.65;fill:none;stroke-linecap:round;stroke-linejoin:round}
.value{font-size:clamp(31px,4.2vw,68px);letter-spacing:-.045em;margin-top:.18em;font-weight:500}
footer{color:#b4cad6;font-size:clamp(14px,1.5vw,24px)}
#status:before{content:'';display:inline-block;width:.65em;height:.65em;border-radius:100%;background:#79e7c6;margin-right:.65em}
#status.warn:before{background:#ffc487}
@media(max-width:650px){.cards{grid-template-columns:1fr 1fr;gap:10px}main{padding:16px;gap:14px}article{padding:15px}.hero{padding:22px;justify-content:flex-start}.land{inset:auto 0 0;height:auto;aspect-ratio:1.55}.hero:after{background:linear-gradient(#17344c 0%,#17344c max(28%,100% - 51vw),transparent 80%)}footer{flex-wrap:wrap;gap:5px}}
@media(max-height:550px) and (min-width:651px){main{padding:12px 20px;gap:10px}.hero{padding:12px 26px;min-height:155px}article{padding:12px 16px}}
</style></head>
<body><main>
<header><a href="/" aria-label="HoxPi Start"><svg width="35" height="32" viewBox="0 0 36 32" fill="none" stroke="#83e9d2" stroke-width="3" stroke-linejoin="round"><path d="M3 27V14L18 3l15 11v13H22V16h-8v11Z"/></svg>HoxPi</a>
<div class="row"><time id="clock"></time><button id="full" aria-label="Vollbild"><svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6"/></svg></button></div></header>
<section class="hero">
<svg class="land" aria-hidden="true" viewBox="0 0 1000 340" preserveAspectRatio="xMaxYMid slice">
<defs>
<linearGradient id="sky" x2="0" y2="1"><stop stop-color="#1b3958"/><stop offset=".46" stop-color="#5a839e"/><stop offset=".77" stop-color="#eab697"/></linearGradient>
<radialGradient id="glow"><stop stop-color="#ffe4c1" stop-opacity=".5"/><stop offset="1" stop-color="#ffdeb4" stop-opacity="0"/></radialGradient>
<path id="pine" d="M0 0l-4 12h2l-5 10h3l-6 12h20L4 22h3L2 12h2Z"/>
</defs>
<path fill="url(#sky)" d="M0 0H1000V340H0Z"/>
<circle cx="822" cy="104" r="118" fill="url(#glow)"/><circle cx="822" cy="104" r="31" fill="#ffefd7"/>
<g fill="#e1f3ff" opacity=".8"><circle cx="621" cy="66" r="1.5"/><circle cx="905" cy="80" r="1.2"/><circle cx="720" cy="95" r="1"/><circle cx="550" cy="105" r="1"/><circle cx="774" cy="44" r="1.4"/><circle cx="946" cy="112" r="1.6"/></g>
<path fill="#68809a" d="M0 340L490 136 615 214 719 160 756 175 794 154 858 187 990 105 1000 115V340H210Z"/>
<path fill="#365777" d="M0 340L515 171 544 182 660 83 700 139 719 144 764 191 831 233 947 146 1000 177V340Z"/>
<path fill="#9bb6cb" d="M660 83L616 174 626 177 570 247 698 184 709 207 691 145Z"/>
<path fill="#ffe5ce" d="M660 83L700 139 719 144 764 191 701 156 683 132 683 149 664 115 645 135Z"/>
<path fill="#d2dfeb" d="M660 83L573 157 611 140 622 143 633 124 643 126Z"/>
<path fill="#203f5c" d="M310 340L570 194 587 211 608 203 736 270 911 186 945 198 1000 155V340Z"/>
<path fill="#152e45" d="M360 340L584 247 722 289 800 257 896 247 1000 197V340Z"/>
<path fill="#0c2133" d="M500 340Q790 327 1000 249V340Z"/>
<g id="trees" fill="#0c2133"></g>
</svg>
<h1 id="label">Raumtemperatur</h1><div id="main">–</div><p id="mode"></p></section>
<div class="cards" id="cards"></div>
<footer><span id="status" class="warn" role="status">Verbinde …</span><span id="detail"></span></footer>
</main><script>
'use strict';
const byId=id=>document.getElementById(id);
const en=new URLSearchParams(location.search).get('lang')==='en';
const tr=(de,english)=>en?english:de;
document.documentElement.lang=tr('de','en');
document.title='HoxPi · '+tr('Wohnraum','Room');
const fields=[
 ['aussen',tr('Außen','Outside'),'#9dcef8','M12 2v20M3.3 7l17.4 10M3.3 17L20.7 7M9 4l3 3 3-3M9 20l3-3 3 3M4 10l4-1-1-4M17 19l-1-4 4-1M4 14l4 1-1 4M17 5l-1 4 4 1'],
 ['ww_ist',tr('Warmwasser','Hot water'),'#f7bc84','M12 2C10 6 5 10 5 15a7 7 0 0 0 14 0c0-5-5-9-7-13ZM8 15q0 3 3 3'],
 ['vl_ist',tr('Vorlauf','Flow'),'#ff9983','M5 4v16M10 4v16M15 4v16M20 4v16M2 8h20M2 16h20'],
 ['kwl_mod',tr('Lüftung','Ventilation'),'#81e3cd','M2 8h12a3 3 0 1 0-3-3M2 12h17a3 3 0 1 1-3 3M2 16h7a3 3 0 1 1-3 3']
];
byId('cards').innerHTML=fields.map(([id,label,color,path])=>
 '<article><div class="label"><svg viewBox="0 0 24 24" style="--tone:'+color+'"><path d="'+path+'"/></svg>'+label+'</div><div class="value" id="'+id+'">–</div></article>').join('');
for(let i=0;i<93;i++){
 const x=520+i*5.4, scale=.23+((i*73)%29)/32+(x-520)/1300;
 const tree=document.createElementNS('http://www.w3.org/2000/svg','use');
 tree.setAttribute('href','#pine');
 tree.setAttribute('transform','translate('+x+' '+(345-.00037*(x-500)**2-32*scale)+') scale('+scale+')');
 byId('trees').append(tree);
}
const fmt=(n,d=1)=>n.toFixed(d).replace('.',tr(',','.'));
const live=item=>item && item.alt===false && Number.isFinite(item.age) && item.age>=0 && Number.isFinite(item.v);
function reading(id,item,percent=false){
 const el=byId(id);
 el.textContent=live(item)?fmt(item.v,percent?0:1):'–';
 if(live(item)){
  const unit=document.createElement('small');
  unit.textContent=percent?'%':'°C';el.append(unit);
 }
}
function render(data){
 const h=data?.home||{};
 const room=live(h.raum_ist)||!live(h.aussen);
 byId('label').textContent=room?tr('Raumtemperatur','Room temperature'):tr('Außentemperatur','Outdoor temperature');
 reading('main',room?h.raum_ist:h.aussen);
 for(const [id] of fields)reading(id,h[id],id==='kwl_mod');
 const first=document.querySelector('.label');
 first.lastChild.textContent=room?fields[0][1]:tr('Luftfeuchte','Humidity');
 first.querySelector('path').setAttribute('d',room?fields[0][3]:fields[1][3]);
 if(!room)reading('aussen',h.feuchte,true);
 byId('mode').textContent=[h.mode_text,live(h.raum_soll)?tr('Raumziel ','Room target ')+fmt(h.raum_soll.v)+' °C':''].filter(Boolean).join('   ·   ');
 byId('detail').textContent=room&&live(h.feuchte)?tr('Luftfeuchte ','Humidity ')+fmt(h.feuchte.v,0)+' %':'';
 const items=[h.raum_ist,...fields.map(([id])=>h[id])];
 if(live(h.feuchte))items.push(h.feuchte);
 if(live(h.raum_soll))items.push(h.raum_soll);
 const fresh=items.filter(live);
 const status=byId('status');
 status.className=fresh.length===items.length?'':'warn';
 status.textContent=!data?tr('Keine Verbindung','Disconnected'):!fresh.length?tr('Keine aktuellen Werte','No recent data'):
   (fresh.length<items.length?tr('Werte fehlen','Partial data'):tr('Ältester Wert','Oldest reading'))+' · '+Math.max(...fresh.map(i=>i.age))+' s';
}
const clock=()=>byId('clock').textContent=new Date().toLocaleTimeString('de-AT',{hour:'2-digit',minute:'2-digit'});
clock();setInterval(clock,10000);
const full=byId('full');
document.querySelector('header a').ariaLabel=tr('HoxPi Start','HoxPi home');
full.ariaLabel=tr('Vollbild','Full screen');
full.hidden=!document.fullscreenEnabled;
full.onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}catch{full.style.display='none'}};
async function poll(){
 const controller=new AbortController();
 const timeout=setTimeout(()=>controller.abort(),8000);
 try{
  const response=await fetch('/api/display',{cache:'no-store',signal:controller.signal});
  if(!response.ok)throw Error();
  const data=await response.json();
  if(!data.ok||!data.home)throw Error();
  render(data);
 }catch{render(null)}
 finally{clearTimeout(timeout);setTimeout(poll,15000)}
}
poll();
</script></body></html>"""


def page(title, active, body, refresh=False, path="/"):
    if "@@" in body:
        body = (body.replace("@@BRIDGE_STATUS@@", L("läuft &amp; liest live", "running &amp; reading live") if bridge_live()
                             else L("<b>liefert gerade keine Daten</b> (Dienst hoval-bridge prüfen)", "<b>no data at the moment</b> (check the hoval-bridge service)"))
                    .replace("@@NREG@@", str(len(regmap()) or "")))
    rf = '<meta http-equiv=refresh content=10>' if refresh else ''
    lg = curlang()
    nav = "".join(f'<a class="{ "act" if active==k else "" }" href="{u}">{t}</a>'
                  for k,u,t in [("home","/",L("Start","Home")),("werte","/werte","Live"),("display","/display","Display"),
                                ("room","/wohnraum?lang="+lg,L("Wohnraum","Room")),
                                ("alle","/alle",L("Alle Werte","All values")),
                                ("register","/register",L("Register","Registers")),
                                ("integration","/integration","Integration"),
                                ("assistent","/assistent",L("Assistent","Wizard")),
                                ("sicherheit","/sicherheit",L("Sicherheit","Security")),("verlauf","/verlauf",L("Verlauf","History")),
                                ("auswertung","/auswertung",L("Auswertung","Analysis")),
                                ])
    sw = (f'<div class="langsw">'
          f'<a class="{"on" if lg=="de" else ""}" href="{path}?lang=de" title="Deutsch">{FLAG_DE}</a>'
          f'<a class="{"on" if lg=="en" else ""}" href="{path}?lang=en" title="English">{FLAG_EN}</a></div>')
    return f"""<!doctype html><html lang={lg}><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">{rf}
<title>HoxPi · {title}</title><style>{CSS}</style></head><body>
<header><span class="logo"><svg height="44" viewBox="0 0 150 54" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="HoxPi"><polyline points="44,22 70,7 96,22" fill="none" stroke="#41bdf5" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/><text text-anchor="end" x="95" y="44" font-size="21" font-weight="700" font-family="system-ui,-apple-system,Segoe UI,Roboto,sans-serif"><tspan fill="#e2001a">H</tspan><tspan fill="#1c2531">o</tspan><tspan fill="#69b41e">x</tspan><tspan fill="#c2185b">P</tspan></text><rect x="97.2" y="33" width="2.5" height="10.5" rx="1.25" fill="#c2185b"/><path d="M98.7,25 C98.2,22 99.4,19.5 101.6,18.6 C100.2,20.6 99.8,22.8 98.7,25 z" fill="#4ea51f"/><line x1="98.8" y1="24.6" x2="101.4" y2="18.9" stroke="#2f6e12" stroke-width="0.4"/><circle cx="98.45" cy="25.7" r="1.2" fill="#e8463f"/><circle cx="100.45" cy="26.85" r="1.2" fill="#d8201c"/><circle cx="96.45" cy="26.85" r="1.2" fill="#d8201c"/><circle cx="98.45" cy="28.0" r="1.2" fill="#d8201c"/><circle cx="100.45" cy="29.15" r="1.2" fill="#b81818"/><circle cx="96.45" cy="29.15" r="1.2" fill="#b81818"/><circle cx="98.45" cy="30.3" r="1.1" fill="#a01414"/><circle cx="98.0" cy="25.4" r="0.4" fill="#ffd9d4"/><circle cx="98.0" cy="27.6" r="0.4" fill="#ffd9d4"/><rect x="44" y="48" width="18" height="3.5" rx="1.75" fill="#e2001a"/><rect x="64" y="48" width="18" height="3.5" rx="1.75" fill="#c2185b"/><rect x="84" y="48" width="18" height="3.5" rx="1.75" fill="#69b41e"/></svg></span><span class="brand">{L("für","for")} Hoval® TopTronic® E</span><nav>{nav}</nav>{sw}</header>{update_banner()}
<main>{body}</main>{PIPHOST_JS}
<footer>{("HoxPi " + installed_version() + " · ") if installed_version() else ""}{L("offenes Gateway für Hoval® TopTronic® E · unabhängiges Open-Source-Projekt, nicht mit der Hoval AG verbunden","open gateway for Hoval® TopTronic® E · independent open-source project, not affiliated with Hoval AG")} · <a href="https://buymeacoffee.com/quantumglitch" target="_blank" style="color:#8a94a5">☕ {L("Projekt unterstützen","Support the project")}</a> · <a href="https://www.paypal.com/donate/?hosted_button_id=HWBBHDSVD3MCC" target="_blank" style="color:#8a94a5">PayPal</a> · {datetime.datetime.now():%d.%m.%Y %H:%M}</footer>
</body></html>"""

def schema():
    return f"""
<svg viewBox="0 0 920 210" xmlns="http://www.w3.org/2000/svg">
 <defs><marker id="ar" markerWidth="9" markerHeight="9" refX="7" refY="3" orient="auto">
   <path d="M0,0 L7,3 L0,6 Z" fill="{HOVAL_RED}"/></marker></defs>
 <style>.bx{{fill:#fff;stroke:#e0a6ac;stroke-width:1.5}} .ti{{fill:#1c2531;font:600 14px Segoe UI,sans-serif}}
  .su{{fill:#6c7787;font:11px Segoe UI,sans-serif}} .lb{{fill:{HOVAL_RED};font:600 11px Segoe UI,sans-serif}}
  line{{stroke:{HOVAL_RED};stroke-width:2;marker-end:url(#ar)}}</style>
 <rect class="bx" x="12" y="55" width="150" height="100" rx="11" stroke="#e2001a" stroke-width="2"/>
 <text class="ti" x="30" y="92">{L("Wärmepumpe","Heat pump")}</text><text class="su" x="30" y="112">{L("+ Wohnraum-","+ ventil-")}</text>
 <text class="su" x="30" y="128">{L("lüftung","ation")}</text><text class="su" x="30" y="146">(TopTronic E)</text>
 <line x1="162" y1="105" x2="240" y2="105"/><text class="lb" x="170" y="96">CAN 50k</text>
 <rect class="bx" x="243" y="62" width="132" height="86" rx="11"/>
 <text class="ti" x="258" y="98">USB-CAN</text><text class="su" x="258" y="118">SH-C30G</text>
 <line x1="375" y1="105" x2="425" y2="105"/>
 <rect class="bx" x="428" y="52" width="178" height="106" rx="11" stroke="#c2185b" stroke-width="2"/>
 <text class="ti" x="445" y="86">Raspberry Pi</text><text class="su" x="445" y="106">{L("HoxPi-Brücke","HoxPi bridge")}</text>
 <text class="su" x="445" y="124">{L("CAN → Register","CAN → registers")}</text>
 <line x1="606" y1="105" x2="660" y2="105" style="marker-end:none"/><text class="lb" x="600" y="98">Modbus :502</text>
 <line x1="660" y1="105" x2="690" y2="74"/>
 <line x1="660" y1="105" x2="690" y2="160"/>
 <rect class="bx" x="693" y="44" width="170" height="60" rx="11" stroke="#69b41e" stroke-width="2"/>
 <text class="ti" x="710" y="72">Loxone</text><text class="su" x="710" y="90">Miniserver</text>
 <rect class="bx" x="693" y="130" width="170" height="60" rx="11" stroke="#41bdf5" stroke-width="2"/>
 <text class="ti" x="710" y="158">Home Assistant</text><text class="su" x="710" y="176">{L("Modbus-Integration","Modbus integration")}</text>
</svg>"""


# ---------- Discovery: neu entdeckte Datenpunkte ----------
DISCOVERY_FOUND = P.DISCOVERY_FOUND

def _katalog_index():
    """(fg,fn,dp) -> Registerzeile aus registers.json (nur unit_id 1, wie der Scanner)."""
    try:
        d = json.load(open(REG_PATH, encoding="utf-8"))
    except Exception:
        return {}
    rows = d["registers"] if isinstance(d, dict) and "registers" in d else d
    idx = {}
    for r in rows:
        try:
            if int(r.get("unit_id", 1)) != 1:
                continue
            idx[(int(r["fg"]), int(r["fn"]), int(r["dp"]))] = r
        except Exception:
            pass
    return idx

def _disc_val(hexstr):
    """Rohwert des Scanners ('0000397e') lesbar machen: hex, dezimal, /10."""
    try:
        h = (hexstr or "").strip()
        n = int(h, 16)
    except Exception:
        return html.escape(str(hexstr)), ""
    nbytes = max(1, len(h) // 2)
    raw = bytes.fromhex(h) if len(h) % 2 == 0 else b""
    # Textdatenpunkt? (z. B. 1-0-505 liefert ASCII "Konstant")
    if len(raw) >= 3 and all(0x20 <= b <= 0x7E for b in raw):
        return '"' + html.escape(raw.decode("ascii")) + '"', L("Text", "text")
    # Sentinels des Reglers: nicht belegt / ungültig
    if (nbytes == 1 and n == 0xFF) or (nbytes == 2 and n in (0xFFFF, 0x8000)):
        return "0x" + h.upper(), "—"
    if nbytes > 4:
        return "0x" + h.upper(), ""
    sv = n
    if nbytes == 2 and n > 0x7FFF: sv = n - 0x10000
    elif nbytes == 1 and n > 0x7F:  sv = n - 0x100
    elif nbytes == 4 and n > 0x7FFFFFFF: sv = n - 0x100000000
    hint = f"{sv}" + (f" · /10 = {sv/10.0:.1f}".replace(".", ",") if abs(sv) >= 10 else "")
    return "0x" + h.upper(), hint

def discovery_card():
    """Karte mit den Funden des Register-Scanners; trennt NEU von KATALOG."""
    try:
        found = json.load(open(DISCOVERY_FOUND, encoding="utf-8"))
    except Exception:
        return ""
    if not isinstance(found, dict) or not found:
        return ""
    idx = _katalog_index()
    neu, bekannt = [], 0
    for key, val in found.items():
        try:
            fg, fn, dp = (int(x) for x in key.split("-"))
        except Exception:
            continue
        if (fg, fn, dp) in idx:
            bekannt += 1
        else:
            neu.append((fg, fn, dp, val))
    neu.sort()
    ts = ""
    try:
        ts = datetime.datetime.fromtimestamp(os.path.getmtime(DISCOVERY_FOUND)).strftime("%d.%m.%Y %H:%M")
    except Exception:
        pass
    head = (f'<div class="domain"><div class="dh" style="background:#5b6770;'
            f'background-image:linear-gradient(90deg,rgba(255,255,255,.15),rgba(255,255,255,0))">'
            f'<span class="ic">🔎</span><h2>{html.escape(L("Neu entdeckte Datenpunkte","Newly discovered data points"))} · '
            f'{len(neu)} {html.escape(L("unbenannt","unnamed"))}</h2></div><div class="dbody">')
    p = (L("Der Register-Scanner probiert laufend Adressen durch, die nicht im Hoval-Katalog stehen. "
           "Antwortet der Regler, landet der Datenpunkt hier. <b>Unbenannt</b> heißt: der Regler liefert einen Wert, "
           "aber es gibt keine offizielle Bezeichnung dafür — was er bedeutet, muss durch Beobachtung bewiesen werden.",
           "The register scanner continuously probes addresses that are not in the Hoval catalogue. If the controller "
           "answers, the data point shows up here. <b>Unnamed</b> means: the controller returns a value, but there is no "
           "official label — its meaning has to be proven by observation."))
    out = [head, f'<p style="margin:.2rem 0 .8rem">{p}</p>']
    if neu:
        out.append(f'<table><tr><th>fg-fn-dp</th><th>{L("Rohwert","Raw value")}</th>'
                   f'<th>{L("dezimal","decimal")}</th></tr>')
        for fg, fn, dp, val in neu:
            hx, hint = _disc_val(val)
            out.append(f'<tr><td><code>{fg}-{fn}-{dp}</code></td><td class="val">{hx}</td>'
                       f'<td class="muted">{html.escape(hint)}</td></tr>')  # hx bereits escaped
        out.append("</table>")
    else:
        out.append(f'<div class="note ok">{L("Aktuell kein unbenannter Datenpunkt — alle Funde stehen bereits im Katalog.","Currently no unnamed data point — all finds are already in the catalogue.")}</div>')
    out.append(f'<div class="note" style="margin-top:.8rem">{len(found)} {L("Funde gesamt","finds in total")} · '
               f'{bekannt} {L("davon im Katalog (unten als benannte Werte gelistet)","of them in the catalogue (listed below as named values)")}'
               + (f' · {L("Stand","as of")} {ts}' if ts else "") + '</div>')
    out.append("</div></div>")
    return "".join(out)

# Keepalive darf NUR diese Datenpunkte schreiben (fg=1 fn=0), mit festen Wertebereichen.
# 30046/30057/30066 = Eingangs-Zuordnungen (0 = AUS, sonst Klemmen-Code wie am Bedienteil, Assistent 0..31);
# 3032 = Regelstrategie HK1 (0..4). Alles andere bleibt dem Keepalive verboten.
KEEPALIVE_ALLOWED = {"30046": (0, 31), "30057": (0, 31), "30066": (0, 31), "3032": (0, 4)}

def check_keepalive_dps(kd):
    if not isinstance(kd, dict) or len(kd) > len(KEEPALIVE_ALLOWED):
        return None, "keepalive_dps ungueltig"
    out = {}
    for dp, cfg in kd.items():
        dp = str(dp)
        if dp not in KEEPALIVE_ALLOWED or not isinstance(cfg, dict):
            return None, "keepalive_dps: Datenpunkt " + dp[:12] + " nicht erlaubt"
        lo, hi = KEEPALIVE_ALLOWED[dp]
        try:
            v = int(cfg.get("value", 0))
        except (TypeError, ValueError):
            return None, "keepalive_dps " + dp + ": Wert ungueltig"
        if not lo <= v <= hi:
            return None, "keepalive_dps " + dp + ": erlaubt " + str(lo) + "-" + str(hi)
        out[dp] = {"enabled": bool(cfg.get("enabled", True)), "value": v,
                   "label": str(cfg.get("label", ""))[:80]}
    return out, None

class H(http.server.BaseHTTPRequestHandler):
    timeout = 30   # s; haengende/halb offene Verbindungen binden keinen Thread ewig
    def log_message(self,*a): pass
    def do_GET(self):
        pr = urlparse(self.path); p = pr.path; q = parse_qs(pr.query)
        setcookie = False
        if "lang" in q:
            lang = "en" if q["lang"][0] == "en" else "de"; setcookie = True
        elif "lang=en" in self.headers.get("Cookie", ""):
            lang = "en"
        else:
            lang = "de"
        _ctx.lang = lang
        if p in ("/hoxpi-claude-setup.bat", "/hoxpi-claude-setup.ps1", "/hoxpi-claude-setup.sh"):
            host = _host_only(self.headers.get("Host"))
            import re as _re
            if not host_ok(self.headers.get("Host")) or not _re.fullmatch(r"[A-Za-z0-9.\-]+", host or ""):
                host = self.server.server_address[0] if self.server.server_address[0] not in ("", "0.0.0.0") else "192.0.2.50"
            if p.endswith(".bat"):
                data = claude_setup_bat(host).encode("utf-8")
            elif p.endswith(".sh"):
                data = claude_setup_sh(host).encode("utf-8")
            else:
                data = claude_setup_ps1(host).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            if not p.endswith(".ps1"):
                self.send_header("Content-Disposition", 'attachment; filename="' + p.strip("/") + '"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers(); self.wfile.write(data); return
        if p == "/api/auth/check":
            # check endpoint for a reverse proxy in front of HoxPi (e.g. Caddy forward_auth):
            # 204 = logged in (or login disabled), otherwise redirect to the login page
            if (not auth_enabled()) or self.session_ok():
                self.send_response(204); self.end_headers(); return
            self.send_response(302); self.send_header("Location", "/sicherheit"); self.end_headers(); return
        if p == "/hoxpi-ha.yaml":
            data = ha_yaml().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type","application/x-yaml; charset=utf-8")
            self.send_header("Content-Disposition",'attachment; filename="hoxpi.yaml"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers(); self.wfile.write(data); return
        if p == "/api/features":
            # Bestehende Konfiguration fuer den Assistenten (Rueckwaerts-Import). Nur Schalter/Labels, nichts Geheimes.
            import os as _os
            try:
                with open(self.FEATURES_F, encoding="utf-8") as f: cur = json.load(f)
                if not isinstance(cur, dict): cur = {}
                try: cur["_stand"] = datetime.datetime.fromtimestamp(_os.path.getmtime(self.FEATURES_F)).strftime("%d.%m.%Y %H:%M")
                except Exception: pass
            except Exception: cur = {}
            data = json.dumps(cur, ensure_ascii=False).encode("utf-8")
            self.send_response(200); self.send_header("Content-Type","application/json; charset=utf-8")
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data); return
        if p == "/assistent":
            import os as _os
            for _ap in (P.ASSISTENT_HTML, "/opt/hoxpi/hoxpi_assistent.html", os.path.join(_here, "..", "assistant", "hoxpi_assistent.html")):
                if _os.path.exists(_ap):
                    data = open(_ap, encoding="utf-8").read().encode("utf-8")
                    self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data); return
            self.send_response(404); self.send_header("Content-Type","text/plain; charset=utf-8"); self.end_headers()
            self.wfile.write("hoxpi_assistent.html nicht gefunden (gehört nach /opt/hoxpi/)".encode()); return
        if p == "/wohnraum":
            data = ROOM_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers(); self.wfile.write(data); return
        if p == "/api/display":
            data = json.dumps(display_api(q), ensure_ascii=False).encode("utf-8")
            self.send_response(200); self.send_header("Content-Type","application/json; charset=utf-8")
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data); return
        if p == "/api/auswertung":
            st, bd, ct, extra = auswertung_api(q)
            self.send_response(st); self.send_header("Content-Type", ct)
            for hk, hv in extra.items(): self.send_header(hk, hv)
            self.send_header("Content-Length", str(len(bd))); self.end_headers(); self.wfile.write(bd); return
        if p == "/api/verlauf_data":
            st, body, ct = _vah(q)
            bd = body if isinstance(body, bytes) else body.encode()
            self.send_response(st)
            self.send_header("Content-Type", ct)
            self.send_header("Content-Length", str(len(bd)))
            self.end_headers(); self.wfile.write(bd); return
        if p == "/werte":    body, rf, act = self.werte(), True, "werte"
        elif p == "/alle":   body, rf, act = self.alle(), True, "alle"
        elif p == "/register": body, rf, act = self.register(), False, "register"
        elif p in ("/integration","/loxone","/homeassistant","/anleitung"): body, rf, act = self.integration() + self.stats_section() + self.mcp_section() + self.netz_section() + self.anleitung().replace('<h1>', '<h2 class="sec" style="font-size:1.35rem;margin-top:2.2rem">', 1).replace('</h1>', '</h2>', 1), False, "integration"
        elif p == "/sicherheit": body, rf, act = self.sicherheit(), False, "sicherheit"
        elif p == "/verlauf": body, rf, act = verlauf_page(curlang()), False, "verlauf"
        elif p == "/auswertung": body, rf, act = auswertung_page(curlang()), False, "auswertung"
        elif p == "/display": body, rf, act = display_page(curlang()), False, "display"
        else:                body, rf, act = self.home(), False, "home"
        out = page(act.title(), act, body, rf, path=p).encode("utf-8")
        self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8")
        if setcookie: self.send_header("Set-Cookie", f"lang={lang}; Path=/; Max-Age=31536000")
        if getattr(self, "_extra_cookie", None): self.send_header("Set-Cookie", self._extra_cookie)
        self.end_headers(); self.wfile.write(out)

    def do_POST(self):
        pr = urlparse(self.path)
        origin = self.headers.get("Origin")
        if not host_ok(self.headers.get("Host")) or (
                origin is not None and _host_only(urlparse(origin).netloc) != _host_only(self.headers.get("Host"))):
            self.json_out({"ok": False, "fehler": "Anfrage von fremder Seite abgewiesen (Host/Origin)"}, 403)
            return
        if pr.path == "/api/auth/setup":
            self.api_auth_setup(); return
        if pr.path == "/api/auth/login":
            self.api_auth_login(); return
        if pr.path == "/api/auth/off":
            self.api_auth_off(); return
        if auth_enabled() and not self.session_ok():
            self.json_out({"ok": False, "fehler": "Nicht angemeldet - bitte auf der Seite 'Sicherheit' den 2FA-Code eingeben / Not signed in - enter your 2FA code on the 'Security' page"}, 401)
            return
        if pr.path == "/api/display/set":
            try:
                cl = min(int(self.headers.get("Content-Length", 0) or 0), 4096)
            except ValueError:
                cl = 0
            raw = self.rfile.read(cl) if cl > 0 else b"{}"
            self.json_out(display_set_api(raw)); return
        if pr.path == "/api/features/apply":
            self.api_features_apply(); return
        if pr.path == "/api/watch/config":
            self.api_watch_config(); return
        if pr.path == "/api/stats":
            self.api_stats(); return
        if pr.path == "/api/network":
            self.api_network(); return
        if pr.path == "/api/feature":
            self.api_feature(); return
        if pr.path != "/api/whitelist":
            self.send_response(404); self.end_headers(); return
        try:
            body = self._read_json()
            reg = int(body["reg"]); allow = bool(body["allow"])
            r = regmap().get(reg)
            if not r or str(r.get("writable")).lower() != "yes":
                out = {"ok": False, "fehler": "Register laut Hoval-Katalog nicht beschreibbar"}
            else:
                wl = load_whitelist()
                (wl.add(reg) if allow else wl.discard(reg))
                save_whitelist(wl)
                out = {"ok": True, "reg": reg, "allow": allow, "anzahl": len(wl)}
        except Exception as e:
            out = {"ok": False, "fehler": str(e)}
        data = json.dumps(out).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

    def register(self):
        m = regmap(); wl = load_whitelist()
        vals = read_all(sorted(m.keys()))
        secs = [(L("W\u00e4rmepumpe (WEZ, UnitId 1)","Heat pump (WEZ, UnitId 1)"), 1),
                (L("Wohnrauml\u00fcftung (HV, UnitId 520)","Ventilation (HV, UnitId 520)"), 520),
                (L("Puffermodul (PS, UnitId 143)","Buffer module (PS, UnitId 143)"), 143)]
        out = ['<h1>' + L("Register & Schreibfreigaben","Registers & write permissions") + '</h1>']
        out.append('<div class="note warn"><b>' + L("So funktioniert es:","How it works:") + '</b> ' +
          L("Haken = Loxone/Home Assistant darf dieses Register schreiben (Whitelist). Die Bridge pr\u00fcft zus\u00e4tzlich immer Wertebereich, Rate-Limit und Kalt-Cache-Schutz. \u00c4nderungen wirken sofort \u2013 ohne Neustart. \U0001F512 = laut Hoval-Katalog grunds\u00e4tzlich nur lesbar.",
            "Checked = Loxone/Home Assistant may write this register (whitelist). The bridge always enforces value range, rate limit and cold-cache protection on top. Changes take effect immediately \u2013 no restart. \U0001F512 = read-only per Hoval catalog.") + '</div>')
        out.append('<p>' + L("Suche:","Search:") + ' <input oninput="flt(this.value)" placeholder="Register / Name" style="padding:.4rem .6rem;border:1px solid #dbe1ea;border-radius:8px;width:270px"> ' +
                   '&middot; <label><input type="checkbox" onchange="fltw(this.checked)"> ' + L("nur schreibbare","writable only") + '</label> ' +
                   '&middot; ' + L("freigegeben:","allowed:") + ' <b id="wlcount">' + str(len(wl)) + '</b></p>')
        for title, uid in secs:
            regs = sorted(r for r in m if m[r]["unit_id"] == uid)
            if not regs: continue
            out.append('<div class="domain"><div class="dh"><span class="ic">\U0001F4CB</span><h2>' + html.escape(title) + ' &middot; ' + str(len(regs)) + '</h2></div><div class="dbody">')
            if uid == 143:
                out.append('<div class="note warn">' + L("PS-Service-Register (teils Hardware-Ausg\u00e4nge!) \u2013 nur freigeben, wenn du genau wei\u00dft, was du tust. PS-Modul aktuell abgesteckt.",
                                                          "PS service registers (some are hardware outputs!) \u2013 only allow if you know exactly what you are doing. PS module currently unplugged.") + '</div>')
            out.append('<table><tr><th>Reg</th><th>' + L("Bezeichnung","Name") + '</th><th>' + L("Typ","Type") + '</th><th>' + L("Einheit","Unit") + '</th><th>' + L("Wert (roh)","Value (raw)") + '</th><th>' + L("Katalog","Catalog") + '</th><th>' + L("Schreiben erlaubt","Write allowed") + '</th></tr>')
            for reg in regs:
                r = m[reg]
                wr = str(r.get("writable")).lower() == "yes"
                raw = vals.get(reg)
                rawtxt = "&mdash;" if raw is None else str(raw)
                if wr:
                    cell = '<input type="checkbox" onchange="tgl(this,' + str(reg) + ')"' + (' checked' if reg in wl else '') + '>'
                    kat = '<span class="pill" style="background:#eafaf1;border-color:#bce7cd;color:#1c6b3f">' + L("schreibbar","writable") + '</span>'
                else:
                    cell = '\U0001F512'
                    kat = '<span class="pill">' + L("nur lesen","read-only") + '</span>'
                out.append('<tr class="rr" data-w="' + ('1' if wr else '0') + '"><td><code>' + str(reg) + '</code></td><td title="' + html.escape(rt_desc(reg) or desc(reg, r.get("name") or "", str(r.get("unit") or ""), r.get("writable"))) + '" style="cursor:help">' + html.escape(rt_name(reg, r.get("name") or "")) + '</td><td>' + html.escape(r.get("type") or "") + '</td><td>' + html.escape(str(r.get("unit") or "")) + '</td><td>' + rawtxt + '</td><td>' + kat + '</td><td>' + cell + '</td></tr>')
            out.append('</table></div></div>')
        out.append("""<script>
var only=false;
function flt(v){v=(v||"").toLowerCase();window._q=v;document.querySelectorAll("tr.rr").forEach(function(tr){var ok=tr.textContent.toLowerCase().indexOf(v)>=0&&(!only||tr.dataset.w=="1");tr.style.display=ok?"":"none";});}
function fltw(c){only=c;flt(window._q||"");}
function sortTables(){
 document.querySelectorAll("table th").forEach(function(th){
  th.style.cursor="pointer"; th.title="Klicken zum Sortieren / click to sort";
  th.addEventListener("click",function(){
   var table=th.closest("table");
   var idx=Array.prototype.indexOf.call(th.parentNode.children,th);
   var rows=Array.prototype.slice.call(table.querySelectorAll("tr.rr"));
   var asc=th.dataset.asc!=="1";
   table.querySelectorAll("th").forEach(function(h){delete h.dataset.asc;h.textContent=h.textContent.replace(/ [\u25B2\u25BC]$/,"");});
   th.dataset.asc=asc?"1":"0";
   th.textContent=th.textContent+(asc?" \u25B2":" \u25BC");
   rows.sort(function(a,b){
    var x=a.children[idx].textContent.trim(),y=b.children[idx].textContent.trim();
    var nx=parseFloat(x.replace(",",".")),ny=parseFloat(y.replace(",","."));
    var c=(!isNaN(nx)&&!isNaN(ny))?nx-ny:x.localeCompare(y,"de");
    return asc?c:-c;
   });
   rows.forEach(function(r){table.appendChild(r);});
  });
 });
}
sortTables();
function tgl(cb,reg){
 var allow=cb.checked;
 if(allow&&!confirm("Register "+reg+" wirklich zum Schreiben freigeben?")){cb.checked=false;return;}
 fetch("/api/whitelist",{method:"POST",body:JSON.stringify({reg:reg,allow:allow})}).then(function(r){return r.json();}).then(function(j){
  if(!j.ok){alert("Fehler: "+j.fehler);cb.checked=!allow;}
  else{document.getElementById("wlcount").textContent=j.anzahl;}
 }).catch(function(e){alert("Fehler: "+e);cb.checked=!allow;});
}
</script>""")
        return "".join(out)

    def integration(self):
        return f"""<h1>{L("Integration \u2013 Loxone & Home Assistant","Integration \u2013 Loxone & Home Assistant")}</h1>
<p>{L("HoxPi verh\u00e4lt sich nach au\u00dfen wie ein <b>originaler Hoval-Modbus-TCP-Gateway</b>. Beide Systeme verbinden sich einfach per Modbus-TCP \u2013 nichts muss \u201egepusht\u201c werden, die Register liegen einfach bereit.","HoxPi behaves like an <b>original Hoval Modbus-TCP gateway</b>. Both systems simply connect via Modbus-TCP \u2013 nothing has to be pushed, the registers are just there.")}</p>
<div class="grid3">
 <div class="card"><div class="n">{L("IP-Adresse","IP address")}</div><div class="v" style="font-size:1.05rem">192.0.2.50</div></div>
 <div class="card"><div class="n">Port</div><div class="v" style="font-size:1.05rem">502</div></div>
 <div class="card"><div class="n">{L("Lesen / Schreiben","Read / write")}</div><div class="v" style="font-size:1.05rem">FC 3 / FC 6</div></div>
</div>

<div class="domain"><div class="dh" style="background:#69b41e;background-image:linear-gradient(90deg,rgba(255,255,255,.15),rgba(255,255,255,0))"><span class="ic">\U0001F7E9</span><h2>Loxone</h2></div><div class="dbody">
<p>{L("In <b>Loxone Config</b> ein <b>Modbus-TCP-Ger\u00e4t</b> anlegen (IP/Port oben), dann die fertigen Hoval-<b>Templates</b> aus der Loxone Library laden \u2013 sie erwarten genau diesen Gateway und passen 1:1. Werte sind <b>Rohwerte</b> (z.\u2009B. \u00b0C \u00d710), die Templates skalieren selbst.","Create a <b>Modbus TCP device</b> in <b>Loxone Config</b> (IP/port above), then load the ready-made Hoval <b>templates</b> from the Loxone Library \u2013 they expect exactly this gateway and fit 1:1. Values are <b>raw</b> (e.g. \u00b0C \u00d710); the templates scale themselves.")}</p>
<table><tr><th>{L("Anlagenteil","System part")}</th><th>Template</th><th>{L("wann","when")}</th></tr>
<tr><td>{L("W\u00e4rmepumpe (Heizen, K\u00fchlen, WW)","Heat pump (heating, cooling, DHW)")}</td>
<td><a href="https://library.loxone.com/detail/template-hoval-at-769/overview" target="_blank">Hoval Heating &amp; Cooling</a></td>
<td><b>{L("immer","always")}</b></td></tr>
<tr><td>{L("Wohnrauml\u00fcftung (HomeVent)","Ventilation (HomeVent)")}</td>
<td><a href="https://library.loxone.com/detail/hoval-template-884/overview" target="_blank">Hoval Ventilation</a></td>
<td>{L("wenn L\u00fcftung in Loxone soll","if ventilation should be in Loxone")}</td></tr>
<tr><td>{L("Energiemanagement / SG-Ready","Energy management / SG-Ready")}</td>
<td><a href="https://library.loxone.com/detail/hoval-energy-management-1845/overview" target="_blank">Hoval Energy Management</a></td>
<td>{L("f\u00fcr PV-\u00dcberschuss-Steuerung","for PV surplus control")}</td></tr></table>
<div class="note" style="margin-top:.8rem">{L("Schreiben (Sollwerte, SG-Offsets) funktioniert nur f\u00fcr Register, die auf der Seite <b>Register</b> freigegeben sind (Haken).","Writing (setpoints, SG offsets) only works for registers allowed on the <b>Registers</b> page (checkbox).")}</div>
</div></div>

<div class="domain"><div class="dh" style="background:#41bdf5;background-image:linear-gradient(90deg,rgba(255,255,255,.18),rgba(255,255,255,0))"><span class="ic">\U0001F3E0</span><h2>Home Assistant</h2></div><div class="dbody">
<p><b>{L("Empfohlen: MQTT-Auto-Discovery.","Recommended: MQTT auto-discovery.")}</b> {L("HoxPi ver\u00f6ffentlicht alle Werte <b>und die Steuerung</b> selbst per MQTT. Ist in Home Assistant die <b>MQTT-Integration</b> mit demselben Broker verbunden, erscheinen <b>alle Entit\u00e4ten automatisch</b> unter dem Ger\u00e4t \u201eHoxPi W\u00e4rmepumpe\u201c \u2013 inkl. Reglern und einem St\u00f6rungs-Sensor. Nichts abtippen. Ein-/ausschaltbar auf der Seite <b>Sicherheit</b> (Funktionen).","HoxPi publishes all values <b>and controls</b> via MQTT itself. With the <b>MQTT integration</b> connected to the same broker, <b>all entities appear automatically</b> under the \u201eHoxPi W\u00e4rmepumpe\u201c device \u2013 including controls and a fault sensor. Toggle on the <b>Security</b> page (Functions).")}</p>
<p style="margin-top:.9rem"><b>{L("Alternativ: Modbus-YAML","Alternative: Modbus YAML")}</b> {L("(nur lesend, ohne MQTT) \u2013 fertige Konfiguration herunterladen, alle Sensoren erscheinen automatisch, bereits skaliert (\u00b0C, %, kW \u2026).","(read-only, without MQTT) \u2013 download the ready-made configuration, all sensors appear automatically, already scaled (\u00b0C, %, kW \u2026).")}</p>
<div style="text-align:center;margin:1rem 0">
 <a href="/hoxpi-ha.yaml" download style="display:inline-block;background:#41bdf5;color:#08334a;font-weight:700;padding:.7rem 1.4rem;border-radius:11px;text-decoration:none">\u2B07 hoxpi.yaml</a></div>
<ol style="line-height:1.8;color:#3a4554">
<li>{L("Datei nach <code>&lt;config&gt;/packages/hoxpi.yaml</code> kopieren (Ordner ggf. anlegen).","Copy the file to <code>&lt;config&gt;/packages/hoxpi.yaml</code> (create the folder if needed).")}</li>
<li>{L("In <code>configuration.yaml</code> einmalig:","Once in <code>configuration.yaml</code>:")}<pre style="background:#f3f4f7;border:1px solid #e1e5ec;border-radius:8px;padding:.6rem .8rem;font-size:.85rem">homeassistant:
  packages: !include_dir_named packages</pre></li>
<li>{L("Home Assistant neu starten \u2013 alle Werte als <code>sensor.hoxpi_*</code>.","Restart Home Assistant \u2013 all values as <code>sensor.hoxpi_*</code>.")}</li>
</ol>
<div class="note warn">{L("Andere Pi-IP? Dann in der Datei den <code>host:</code> anpassen.","Different Pi IP? Adjust <code>host:</code> in the file.")}</div>
</div></div>

<div class="note ok" style="margin-top:1rem">{L("Alle @@NREG@@ Register mit deutscher Bezeichnung, Beschreibung und Live-Wert findest du auf der Seite <b>Register</b>.","All 555 registers with name, description and live value are on the <b>Registers</b> page.")}</div>"""

    def api_network(self):
        import subprocess, re as _re, threading as _th
        try:
            body = self._read_json()
            ni = net_info()
            if not ni: raise ValueError("eth0-Verbindung nicht gefunden")
            name = ni["con"]
            ip4 = r"^(\d{1,3}\.){3}\d{1,3}$"
            if body.get("mode") == "auto":
                cmd = ["nmcli","con","mod",name,"ipv4.method","auto","ipv4.addresses","","ipv4.gateway","","ipv4.dns",""]
            else:
                ip, pfx, gw, dns = body.get("ip",""), str(body.get("prefix","24")), body.get("gw",""), body.get("dns","")
                if not _re.match(ip4, ip): raise ValueError("IP-Adresse ungueltig")
                if not pfx.isdigit() or not 8 <= int(pfx) <= 30: raise ValueError("Praefix ungültig (8-30)")
                if gw and not _re.match(ip4, gw): raise ValueError("Gateway ungueltig")
                if dns and not all(_re.match(ip4, d.strip()) for d in dns.split(",")): raise ValueError("DNS ungueltig")
                cmd = ["nmcli","con","mod",name,"ipv4.method","manual","ipv4.addresses",f"{ip}/{pfx}"]
                if gw: cmd += ["ipv4.gateway", gw]
                if dns: cmd += ["ipv4.dns", dns]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            if r.returncode != 0: raise ValueError("nmcli: " + (r.stderr or r.stdout).strip()[:200])
            _th.Timer(2.0, lambda: subprocess.run(["nmcli","con","up",name], capture_output=True, timeout=30)).start()
            out = {"ok": True, "hinweis": "Gespeichert - wird in 2 s angewendet. Bei neuer IP: Dashboard unter der neuen Adresse oeffnen!"}
        except Exception as e:
            out = {"ok": False, "fehler": str(e)}
        data = json.dumps(out).encode()
        self.send_response(200); self.send_header("Content-Type","application/json")
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

    def netz_section(self):
        ni = net_info()
        if not ni: return ""
        auto = "auto" in (ni.get("method") or "")
        addr = (ni.get("addr") or "").split(",")[0]
        ip, pfx = (addr.split("/") + ["24"])[:2] if addr else ("", "24")
        live = ni.get("live") or ""
        return ('<div class="domain"><div class="dh" style="background:#1c2531;background-image:linear-gradient(90deg,rgba(255,255,255,.12),rgba(255,255,255,0))"><span class="ic">\U0001F310</span><h2>'
          + L("Netzwerk / IP-Adresse","Network / IP address") + '</h2></div><div class="dbody">'
          + '<p>' + L("Aktuell: <b>","Currently: <b>") + html.escape(live) + '</b> (' + (L("automatisch per DHCP","automatic via DHCP") if auto else L("statisch","static")) + ', ' + html.escape(ni["con"]) + ')</p>'
          + '<div class="note warn"><b>' + L("Vorsicht:","Caution:") + '</b> ' + L("Nach dem Speichern wird die Einstellung sofort angewendet. Bei einer neuen IP ist das Dashboard danach nur unter der neuen Adresse erreichbar - und Loxone/Home Assistant müssen angepasst werden! Eine falsche IP kann den Pi unerreichbar machen (dann hilft nur Monitor/Tastatur oder SD-Karte).","The setting is applied immediately after saving. With a new IP the dashboard is only reachable at the new address - and Loxone/Home Assistant must be updated! A wrong IP can make the Pi unreachable.") + '</div>'
          + '<p><label><input type="radio" name="nm" value="auto"' + (' checked' if auto else '') + ' onchange="nmode()"> ' + L("Automatisch (DHCP) - IP kommt vom Router","Automatic (DHCP) - IP from router") + '</label><br>'
          + '<label><input type="radio" name="nm" value="manual"' + ('' if auto else ' checked') + ' onchange="nmode()"> ' + L("Statische IP:","Static IP:") + '</label></p>'
          + '<div id="nstat" style="' + ('display:none' if auto else '') + ';margin:.5rem 0 .8rem 1.4rem">'
          + 'IP <input id="nip" value="' + html.escape(ip or live.split("/")[0]) + '" style="width:130px"> / <input id="npfx" value="' + html.escape(pfx) + '" style="width:44px"> &nbsp; '
          + 'Gateway <input id="ngw" value="' + html.escape(ni.get("gw") or "") + '" style="width:130px"> &nbsp; '
          + 'DNS <input id="ndns" value="' + html.escape(ni.get("dns") or "") + '" style="width:130px"></div>'
          + '<button onclick="nsave()" style="background:#e2001a;color:#fff;border:0;border-radius:8px;padding:.55rem 1.2rem;font-weight:700;cursor:pointer">' + L("Netzwerk speichern & anwenden","Save & apply network") + '</button>'
          + '<span id="nmsg" style="margin-left:.8rem;color:#6c7787"></span>'
          + """<script>
function nmode(){document.getElementById('nstat').style.display=document.querySelector('input[name=nm]:checked').value=='manual'?'':'none';}
function nsave(){
 var mode=document.querySelector('input[name=nm]:checked').value;
 var b={mode:mode};
 if(mode=='manual'){b.ip=document.getElementById('nip').value.trim();b.prefix=document.getElementById('npfx').value.trim();b.gw=document.getElementById('ngw').value.trim();b.dns=document.getElementById('ndns').value.trim();}
 var warn=mode=='manual'?('Statische IP '+b.ip+'/'+b.prefix+' setzen?'):'Auf DHCP (automatisch) umstellen?';
 if(!confirm(warn+'\\nBei neuer IP ist diese Seite danach nur unter der neuen Adresse erreichbar!'))return;
 fetch('/api/network',{method:'POST',body:JSON.stringify(b)}).then(function(r){return r.json();}).then(function(j){
  document.getElementById('nmsg').textContent=j.ok?j.hinweis:('Fehler: '+j.fehler);
 }).catch(function(e){document.getElementById('nmsg').textContent='Antwort offen - ggf. neue IP aufrufen. ('+e+')';});
}
</script>"""
          + '</div></div>')

    STAT_SVCS = ["hoval-exporter", "prometheus", "grafana-server"]

    def api_stats(self):
        import subprocess
        try:
            body = self._read_json()
            on = bool(body.get("on"))
            act = ["enable", "--now"] if on else ["disable", "--now"]
            for s in self.STAT_SVCS:
                subprocess.run(["systemctl"] + act + [s], capture_output=True, timeout=90)
            states = {s: subprocess.run(["systemctl", "is-active", s], capture_output=True, text=True, timeout=10).stdout.strip()
                      for s in self.STAT_SVCS}
            out = {"ok": True, "on": on, "dienste": states}
        except Exception as e:
            out = {"ok": False, "fehler": str(e)}
        data = json.dumps(out).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

    def stats_section(self):
        import subprocess
        st = {}
        for s in self.STAT_SVCS:
            try:
                st[s] = subprocess.run(["systemctl", "is-active", s], capture_output=True, text=True, timeout=5).stdout.strip()
            except Exception:
                st[s] = "?"
        on = all(v == "active" for v in st.values())
        pills = " ".join('<span class="pill">' + s.replace("-server", "") + ": " + ("&#10003;" if v == "active" else "&#10007;") + '</span>'
                         for s, v in st.items())
        return ('<div class="domain"><div class="dh" style="background:#f46800;background-image:linear-gradient(90deg,rgba(255,255,255,.15),rgba(255,255,255,0))"><span class="ic">\U0001F4C8</span><h2>'
          + L("Statistik (Grafana)", "Statistics (Grafana)") + '</h2></div><div class="dbody">'
          + '<p>' + L("Langzeit-Diagramme (Temperaturen, Leistung, COP, Smart Grid, Tagesenergie). Datenkette: Bridge \u2192 Exporter (:9101) \u2192 Prometheus (:9090, 400 Tage) \u2192 Grafana (:3000). Ansehen ohne Login (Viewer); zum Bearbeiten Login admin (Passwort beim ersten Login \u00e4ndern).",
              "Long-term charts (temperatures, power, COP, Smart Grid, daily energy). Chain: bridge \u2192 exporter (:9101) \u2192 Prometheus (:9090, 400 days) \u2192 Grafana (:3000). Viewing without login; editing via admin login.") + '</p>'
          + '<p>' + pills + '</p>'
          + ('<a id="gflink" href="#" target="_blank" style="display:inline-block;background:#f46800;color:#fff;font-weight:700;padding:.6rem 1.3rem;border-radius:10px;text-decoration:none">' + L("Grafana \u00f6ffnen", "Open Grafana") + '</a> ' if on else '')
          + '<button onclick="stoggle(' + ('false' if on else 'true') + ')" style="background:' + ('#6c7787' if on else '#0a8f4f') + ';color:#fff;border:0;border-radius:10px;padding:.6rem 1.3rem;font-weight:700;cursor:pointer;margin-left:.4rem">'
          + (L("Statistik deaktivieren", "Disable statistics") if on else L("Statistik aktivieren", "Enable statistics")) + '</button>'
          + '<span id="smsg" style="margin-left:.8rem;color:#6c7787"></span>'
          + """<script>
var g=document.getElementById('gflink'); if(g) g.href=location.protocol+'//'+location.hostname+':3000/d/hoxpi';
function stoggle(on){
 if(!confirm(on?'Statistik-Dienste (Exporter, Prometheus, Grafana) aktivieren?':'Statistik-Dienste stoppen und deaktivieren? Bereits gesammelte Daten bleiben erhalten.'))return;
 document.getElementById('smsg').textContent='...';
 fetch('/api/stats',{method:'POST',body:JSON.stringify({on:on})}).then(function(r){return r.json();}).then(function(j){
  if(j.ok){location.reload();}else{document.getElementById('smsg').textContent='Fehler: '+j.fehler;}
 }).catch(function(e){document.getElementById('smsg').textContent='Fehler: '+e;});
}
</script>"""
          + '</div></div>')

    # ---------- Feature-Schalter ----------
    FEATURES_F = P.FEATURES
    FEAT_META = [
        ("watch","🚨",("Störungs-Wächter & Takt-Alarm","Fault watch & cycle alarm"),
         ("Meldet Störungen (Fehlercode, Hoch-/Niederdruck, Inverter), Warmwasser-Ausfall und Verdichter-Kurztakten sofort an Home Assistant, Logdatei und optional Webhook.",
           "Reports faults (error code, high/low pressure, inverter), hot-water failure and compressor short-cycling instantly to Home Assistant, a log file and an optional webhook."),False),
        ("mqtt_ha","🏠",("Home Assistant (MQTT)","Home Assistant (MQTT)"),
         ("Stellt alle Werte + Steuerung automatisch in Home Assistant bereit (MQTT-Auto-Discovery). Ausschalten, wenn du kein Home Assistant nutzt.",
           "Publishes all values + controls to Home Assistant automatically (MQTT auto-discovery). Turn off if you don't use Home Assistant."),False),
        ("cop_filter","📈",("COP-Plausibilitätsfilter","COP plausibility filter"),
         ("Verwirft unplausible COP-Ausreißer (Auslese-Artefakte) in Statistik und Home Assistant.",
           "Discards implausible COP outliers (read artifacts) in statistics and Home Assistant."),False),
        ("backup","💾",("Automatisches Backup","Automatic backup"),
         ("Sichert nächtlich alle Skripte & Configs versioniert (die letzten 14 Stände).",
           "Backs up all scripts & configs nightly, versioned (last 14)."),False),
        ("keepalive","⚙️",("Bus-Ansteuerung (Keepalive)","Bus control (keepalive)"),
         ("Vorgabe AUS. Hält Regelstrategie 3 und die bus-getriebene Konstantanforderung (Eingänge 30-046/057/066 = AUS). Nötig für die relais-freie Heiz-/Kühlsteuerung über Loxone.",
           "Off by default. Keeps control strategy 3 and the bus-driven constant demand (inputs 30-046/057/066 = OFF). Required for relay-free heating/cooling control via Loxone."),True),
        # Backlog R5: Sollzustands-Waechter (hoval_sollzustand.py, Cron */5) - stellt die Grund-Betriebsart selbst wieder her
        ("sollzustand","\U0001F6E1",("Sollzustands-Wächter","Setpoint-state guard"),
         ("Vorgabe AUS. Stellt nach Stromausfall oder Wartung die Grund-Betriebsart selbst wieder her – nur die Register, die du selbst in " + P.SOLL_CFG + " einträgst (Beispielwerte der Referenzanlage stehen dort getrennt), Schreiben nur über die Bridge-Whitelist. Pause: Datei " + P.WARTUNG + " anlegen.",
           "Off by default. Restores the basic operating mode by itself after a power cut or service visit – only the registers you enter yourself in " + P.SOLL_CFG + " (reference-system example values are kept separately there), writes only via the bridge whitelist. Pause: create the file " + P.WARTUNG + "."),False),
        ("update_check","\U0001F514",("Update-Hinweis","Update notice"),
         ("Fragt einmal pro Woche bei GitHub, ob es eine neue HoxPi-Version gibt, und zeigt sie hier oben an. Dabei wird nichts über deine Anlage übertragen; GitHub zählt nur den Abruf (daraus entsteht die Zahl aktiver Installationen im README).",
           "Checks GitHub once a week for a new HoxPi version and shows it at the top of this page. Nothing about your system is sent; GitHub only counts the download (this gives the number of active installations in the README)."),False),
        # Selbstupdate (tools/hoxpi_autoupdate.py, root-Cron taeglich) - nur mit ausdruecklichem true
        ("auto_update","\U0001F504",("Automatische Updates","Automatic updates"),
         ("Spielt neue HoxPi-Versionen von selbst ein, wenn sie vom Projekt unterschrieben und einige Tage alt sind (Vorgabe 3). Ersetzt nur Programmdateien, die es hier schon gibt; Einstellungen bleiben unberührt. Läuft danach ein Dienst nicht, wird alles zurückgespielt und die Version nicht noch einmal versucht. Prüfen ohne Ändern: sudo python3 " + AUTOUPDATE_PY + " --check",
           "Installs new HoxPi versions by itself once they are signed by the project and a few days old (default 3). Only replaces program files that already exist here; settings stay untouched. If a service does not run afterwards, everything is rolled back and that version is not tried again. Check without changing: sudo python3 " + AUTOUPDATE_PY + " --check"),False),
        # Schwarmwissen (tools/hoxpi_schwarm.py, Cron taeglich) - nur mit ausdruecklicher Zustimmung, Vorgabe AUS
        ("schwarm","\U0001F41D",("Schwarmwissen (dem Projekt helfen)","Swarm knowledge (help the project)"),
         ("HoxPi-Installationen tauschen anonym Strukturwissen aus: welche Datenpunkte an deiner Anlage antworten und welche nie, dazu die Nummern der Störungen der letzten 90 Tage. Keine Messwerte, keine Zeitpunkte, keine Adresse, keine Seriennummer. Das Paket wird mit einem Zufallsschlüssel unterschrieben und auf öffentlichen Nostr-Relays abgelegt (dezentral, kein HoxPi-Server, kein offener Port; die Relay-Betreiber sehen dabei wie jeder Webserver deine IP-Adresse). Zurück bekommst du Hinweise aus mindestens 3 baugleichen Anlagen. An deiner Anlage wird dadurch nie etwas verstellt. Ausschalten zieht dein Paket zurück. Ansehen, was gesendet wird: python3 " + SCHWARM_PY + " --show",
           "HoxPi installations anonymously exchange structural knowledge: which datapoints answer on your system and which never do, plus the numbers of the faults of the last 90 days. No measured values, no timestamps, no address, no serial number. The packet is signed with a random key and stored on public Nostr relays (decentralised, no HoxPi server, no open port; like any web server, the relay operators see your IP address). In return you get hints from at least 3 systems of the same build. Nothing on your system is ever changed by this. Turning it off withdraws your packet. See what is sent: python3 " + SCHWARM_PY + " --show"),False),
    ]
    WATCH_CONF_F = P.WATCH_CFG
    WATCH_DEFAULTS = {"mqtt": True, "webhook_url": None, "max_starts_per_h": 5, "ww_delta_k": 10, "ww_hours": 4}
    WATCH_LIMITS = {"max_starts_per_h": (1, 30), "ww_delta_k": (2, 30), "ww_hours": (1, 48)}
    def watch_conf(self):
        try:
            with open(self.WATCH_CONF_F, encoding="utf-8") as f: d = json.load(f)
            if not isinstance(d, dict): d = {}
        except Exception: d = {}
        return {**self.WATCH_DEFAULTS, **d}

    def api_watch_config(self):
        # Waechter-Schwellen + Webhook aus dem Dashboard schreiben (2FA-geschuetzt via do_POST-Guard).
        # hoval_watch.py (Cron */2) liest config.json bei jedem Lauf -> wirkt binnen 2 Minuten.
        import os as _o
        try:
            body = self._read_json()
            if not isinstance(body, dict):
                self.json_out({"ok": False, "fehler": "ungültige Daten"}); return
            cur = self.watch_conf()
            for k, (lo, hi) in self.WATCH_LIMITS.items():
                if k in body:
                    try: v = int(body[k])
                    except Exception:
                        self.json_out({"ok": False, "fehler": k + ": keine ganze Zahl"}); return
                    if not lo <= v <= hi:
                        self.json_out({"ok": False, "fehler": k + ": erlaubt " + str(lo) + "-" + str(hi)}); return
                    cur[k] = v
            if "webhook_url" in body:
                u = str(body["webhook_url"] or "").strip()
                if u and not (u.startswith("http://") or u.startswith("https://")) or " " in u:
                    self.json_out({"ok": False, "fehler": "Webhook-URL muss mit http:// oder https:// beginnen"}); return
                cur["webhook_url"] = u or None
            if "mqtt" in body: cur["mqtt"] = bool(body["mqtt"])
            tmp = _tmpfile(self.WATCH_CONF_F)
            with open(tmp, "w", encoding="utf-8") as f: json.dump(cur, f, ensure_ascii=False)
            try:
                st = _o.stat(self.WATCH_CONF_F); _o.chown(tmp, st.st_uid, st.st_gid); _o.chmod(tmp, 0o664)
            except Exception: pass
            _o.replace(tmp, self.WATCH_CONF_F)
            self.json_out({"ok": True, "config": cur})
        except Exception as e:
            self.json_out({"ok": False, "fehler": str(e)}, 500)

    def watch_config_panel(self):
        c = self.watch_conf()
        def num(key, label, unit):
            lo, hi = self.WATCH_LIMITS[key]
            return ('<label style="display:flex;align-items:center;gap:.5rem;padding:.3rem 0">'
                    '<span style="flex:1;color:#5a6675;font-size:.88rem">' + label + '</span>'
                    '<input id="wc_' + key + '" type="number" min="' + str(lo) + '" max="' + str(hi) + '" value="' + str(c.get(key, "")) + '" '
                    'style="width:70px;padding:.3rem .4rem;border:1px solid #dbe1ea;border-radius:7px;text-align:right">'
                    '<span style="color:#8893a2;font-size:.82rem;width:52px">' + unit + '</span></label>')
        wh = html.escape(str(c.get("webhook_url") or ""))
        rows = [
            num("max_starts_per_h", L("Verdichter-Kurztakten ab", "Compressor short-cycling from"), L("Starts/h", "starts/h")),
            num("ww_delta_k", L("Warmwasser gilt als kalt bei Ist &lt; Soll &minus;", "Hot water counts as cold when actual &lt; setpoint &minus;"), "K"),
            num("ww_hours", L("&hellip; und das länger als", "&hellip; for longer than"), L("Stunden", "hours")),
            '<label style="display:flex;align-items:center;gap:.5rem;padding:.3rem 0">'
            '<span style="flex:0 0 auto;color:#5a6675;font-size:.88rem">' + L("Webhook-URL (optional, POST JSON)", "Webhook URL (optional, POST JSON)") + '</span>'
            '<input id="wc_webhook_url" type="url" placeholder="https://..." value="' + wh + '" '
            'style="flex:1;min-width:180px;padding:.3rem .5rem;border:1px solid #dbe1ea;border-radius:7px"></label>',
            '<label style="display:flex;align-items:center;gap:.5rem;padding:.3rem 0;color:#5a6675;font-size:.88rem">'
            '<input id="wc_mqtt" type="checkbox"' + (' checked' if c.get("mqtt") else '') + '> '
            + L("Alarme auch per MQTT an Home Assistant", "Also send alarms via MQTT to Home Assistant") + '</label>',
        ]
        return ('<div style="margin:-.2rem 0 .5rem 1rem;padding:.5rem .8rem;background:#fbf8f3;border:1px solid #efe4d2;border-radius:9px">'
                '<div style="font-size:.8rem;color:#8893a2;font-weight:700;text-transform:uppercase;letter-spacing:.3px;margin-bottom:.3rem">'
                + L("Schwellen &amp; Webhook", "Thresholds &amp; webhook") + '</div>' + "".join(rows)
                + '<div style="display:flex;align-items:center;gap:.7rem;margin-top:.4rem">'
                '<button onclick="wsave()" style="background:#0a8f4f;color:#fff;border:0;border-radius:8px;padding:.4rem .9rem;font-size:.85rem;font-weight:700;cursor:pointer">'
                + L("Speichern", "Save") + '</button><span id="wc_msg" style="color:#d6202f;font-size:.85rem"></span>'
                '<span style="color:#8893a2;font-size:.78rem">' + L("wirkt binnen 2 Min. (Cron)", "takes effect within 2 min (cron)") + '</span></div></div>')

    def api_features_apply(self):
        # Komplette features.json vom Inbetriebnahme-Assistenten uebernehmen (2FA-geschuetzt via do_POST-Guard)
        import os as _o
        try:
            body = self._read_json()
            if not isinstance(body, dict) or not body:
                self.json_out({"ok": False, "fehler": "leere/ungültige Konfiguration"}); return
            allowed = {"watch", "mqtt_ha", "cop_filter", "backup", "keepalive", "keepalive_dps", "assistent", "update_check"}
            a = body.get("assistent")
            if a is not None:
                ok_keys = {"hk", "mode", "persist", "c066", "c066l", "ha", "stand"}
                if not isinstance(a, dict) or any(k not in ok_keys for k in a) or len(json.dumps(a)) > 600:
                    self.json_out({"ok": False, "fehler": "ungültiger Block 'assistent'"}); return
                body["assistent"] = {k: (v if isinstance(v, (int, float, bool)) or v is None else str(v)[:80]) for k, v in a.items()}
            bad = [k for k in body if k not in allowed]
            if bad:
                self.json_out({"ok": False, "fehler": "unbekannte Schlüssel: " + ",".join(bad)}); return
            for k in allowed - {"keepalive_dps", "assistent"}:
                if k in body and not isinstance(body[k], dict):
                    self.json_out({"ok": False, "fehler": "Block '" + k + "' muss ein Objekt sein"}); return
            if "keepalive_dps" in body:
                kd, err = check_keepalive_dps(body["keepalive_dps"])
                if err:
                    self.json_out({"ok": False, "fehler": err}); return
                body["keepalive_dps"] = kd
            try:
                with open(self.FEATURES_F, encoding="utf-8") as f: cur = json.load(f)
            except Exception: cur = {}
            cur.update(body)
            tmp = _tmpfile(self.FEATURES_F)
            with open(tmp, "w", encoding="utf-8") as f: json.dump(cur, f, indent=1, ensure_ascii=False)
            _o.replace(tmp, self.FEATURES_F)
            self.json_out({"ok": True})
        except Exception as e:
            self.json_out({"ok": False, "fehler": str(e)}, 500)

    def api_feature(self):
        import os as _o
        try:
            body = self._read_json()
            key = str(body.get("key","")); on = bool(body.get("on")); conf = bool(body.get("confirm"))
            dp = str(body.get("dp",""))
            if dp:
                # Einzel-Datenpunkt des Keepalive umschalten
                try:
                    with open(self.FEATURES_F, encoding="utf-8") as f: d = json.load(f)
                except Exception: d = {}
                kd = d.setdefault("keepalive_dps", {})
                if dp not in kd:
                    out = {"ok": False, "fehler": "unbekannter Datenpunkt"}
                elif dp != "3032" and not on and not conf:
                    out = {"ok": False, "fehler": "Bestätigung nötig"}
                else:
                    kd[dp]["enabled"] = on
                    tmp = _tmpfile(self.FEATURES_F)
                    with open(tmp, "w", encoding="utf-8") as f: json.dump(d, f, indent=1, ensure_ascii=False)
                    _o.replace(tmp, self.FEATURES_F)
                    out = {"ok": True, "dp": dp, "on": on}
                self.json_out(out); return
            crit = {k:c for k,_i,_t,_d,c in self.FEAT_META}
            if key not in crit:
                out = {"ok": False, "fehler": "unbekanntes Feature"}
            elif crit[key] and not on and not conf:
                out = {"ok": False, "fehler": "Bestätigung nötig"}
            else:
                try:
                    with open(self.FEATURES_F, encoding="utf-8") as f: d = json.load(f)
                except Exception: d = {}
                d.setdefault(key, {})["enabled"] = on
                tmp = _tmpfile(self.FEATURES_F)
                with open(tmp, "w", encoding="utf-8") as f: json.dump(d, f, indent=1)
                _o.replace(tmp, self.FEATURES_F)
                out = {"ok": True, "key": key, "on": on}
        except Exception as e:
            out = {"ok": False, "fehler": str(e)}
        self.json_out(out)

    def feature_section(self):
        import os as _o, subprocess
        try:
            with open(self.FEATURES_F, encoding="utf-8") as f: feats = json.load(f)
        except Exception: feats = {}
        def stat(key):
            try:
                if key == "watch":
                    try: st = json.load(open(P.WATCH_STATE))
                    except Exception: st = {}
                    n = len(st.get("active", []))
                    return (L("aktiver Alarm!","active alarm!") if n else L("keine Alarme","no alarms")), (n>0)
                if key == "sollzustand":
                    if _o.path.exists(P.WARTUNG):
                        return L("WARTUNG-Flag gesetzt – Wächter pausiert","maintenance flag set – guard paused"), True
                    try:
                        with open(P.SOLL_LOG, encoding="utf-8", errors="replace") as f:
                            kor = [l for l in f.read().splitlines() if "KORRIGIERT" in l]
                    except Exception: kor = []
                    if not kor:
                        return L("keine Korrektur nötig","no correction needed"), False
                    last = kor[-1][:16]
                    try:
                        t = datetime.datetime.strptime(last, "%Y-%m-%d %H:%M")
                        recent = (datetime.datetime.now() - t).total_seconds() < 86400
                    except Exception: recent = False
                    return f"{L('letzte Korrektur','last correction')}: {last[5:]} · {len(kor)}", recent
                if key == "mqtt_ha":
                    a = subprocess.run(["systemctl","is-active","hoval-mqtt"],capture_output=True,text=True,timeout=4).stdout.strip()=="active"
                    return (L("Dienst läuft","service running") if a else L("Dienst gestoppt","service stopped")), False
                if key == "auto_update":
                    try:
                        with open(P.AUTOUPDATE_F, encoding="utf-8") as _f: au = json.load(_f)
                    except (OSError, ValueError): au = {}
                    if not isinstance(au, dict) or not au.get("checked"):
                        return L("läuft beim nächsten täglichen Lauf","runs at the next daily run"), False
                    t = datetime.datetime.fromtimestamp(au["checked"]).strftime("%d.%m. %H:%M")
                    stt = str(au.get("state", ""))
                    txt = {"aktuell": L("aktuell","up to date"), "aktualisiert": L("aktualisiert auf","updated to") + " " + str(au.get("installed", ""))[:12],
                           "wartezeit": L("neue Version in Wartezeit","new version in waiting period"),
                           "offline": L("GitHub nicht erreichbar","GitHub not reachable")}.get(stt) or str(au.get("text", stt))[:160]
                    return f"{txt} · {L('geprüft','checked')} {t}", stt in ("zurückgespielt", "paketfehler")
                if key == "schwarm":
                    sw = schwarm_info()
                    if not sw.get("checked"):
                        return L("läuft beim nächsten täglichen Abgleich","runs at the next daily exchange"), False
                    g = sw.get("swarm", {})
                    t = datetime.datetime.fromtimestamp(sw["checked"]).strftime("%d.%m. %H:%M")
                    nh = len(g.get("only_me_dead", [])) + len(g.get("dead_everywhere", []))
                    sent = (L("gesendet an","sent to") + f" {len(sw.get('pub_relays', []))} Relays") if sw.get("pub_ts") else (
                        L("noch nichts gesendet (Bridge muss 6 h laufen)","nothing sent yet (bridge must run 6 h)"))
                    return (f"{g.get('peers', 0)} {L('andere Anlagen','other systems')} · {g.get('peers_similar', 0)} {L('baugleich','same build')} · "
                            f"{nh} {L('Hinweise','hints')} · {sent} · {t}"), False
                if key == "update_check":
                    u = update_info()
                    if u.get("checked"):
                        t = datetime.datetime.fromtimestamp(u["checked"]).strftime("%d.%m. %H:%M")
                        if u.get("update_available"):
                            return f"{L('neue Version','new version')} {u.get('latest')} · {L('geprüft','checked')} {t}", True
                        if u.get("error"):
                            return f"{L('GitHub nicht erreichbar','GitHub not reachable')} · {t}", False
                        return f"{L('aktuell','up to date')} ({u.get('installed') or '?'}) · {L('geprüft','checked')} {t}", False
                    return L("noch nicht geprüft","not checked yet"), False
                if key == "backup":
                    d=P.BACKUP_DIR; fs=[x for x in _o.listdir(d) if x.endswith(".tar.gz")] if _o.path.isdir(d) else []
                    if fs:
                        t=datetime.datetime.fromtimestamp(max(_o.path.getmtime(_o.path.join(d,x)) for x in fs))
                        return f"{L('letztes','last')}: {t:%d.%m. %H:%M} · {len(fs)}", False
                    return L("noch kein Backup","no backup yet"), False
            except Exception: pass
            return "", False
        rows=[]
        for key,icon,title,desc,crit in self.FEAT_META:
            title = L(*title); desc = L(*desc)
            on = bool(feats.get(key, {}).get("enabled", True))
            if key in ("schwarm", "auto_update", "keepalive", "sollzustand"):  # nur ein ausdrueckliches true gilt (Issue #4)
                on = isinstance(feats.get(key), dict) and feats[key].get("enabled") is True
            sline, alarm = stat(key)
            pill_bg = "#fdeaea" if alarm else ("#eafaf1" if on else "#f0f1f4")
            pill_co = "#d6202f" if alarm else ("#0a8f4f" if on else "#8893a2")
            pill_tx = (L("Alarm","alarm") if alarm else (L("an","on") if on else L("aus","off")))
            btn_bg = "#6c7787" if on else "#0a8f4f"
            btn_tx = (L("Ausschalten","Turn off") if on else L("Einschalten","Turn on"))
            crit_note = ('<div class="note warn" style="margin-top:.4rem">⚠️ '
                         + L("Sicherheitsrelevant – hält die bus-getriebene Steuerung. Abschalten nur für Tests, sonst kann Heizen/Kühlen ausfallen.",
                             "Safety-relevant – keeps the bus-driven control. Turn off only for tests, otherwise heating/cooling may fail.")
                         + '</div>') if (crit and on) else ""
            rows.append(
                '<div style="display:flex;align-items:flex-start;gap:1rem;padding:.85rem 0;border-bottom:1px solid #eceff3">'
                '<div style="flex:1"><div style="font-weight:700;color:#1c2531">' + icon + ' ' + html.escape(title)
                + ' <span class="pill" style="background:' + pill_bg + ';color:' + pill_co + ';border-color:' + pill_bg + '">' + pill_tx + '</span></div>'
                '<div style="color:#5a6675;font-size:.9rem;margin-top:.2rem;line-height:1.5">' + html.escape(desc) + '</div>'
                + ('<div style="color:#8893a2;font-size:.82rem;margin-top:.3rem">' + html.escape(sline) + '</div>' if sline else '')
                + crit_note +
                '</div>'
                '<button onclick="ftoggle(\'' + key + '\',' + ('false' if on else 'true') + ',' + ('true' if crit else 'false') + ')" '
                'style="background:' + btn_bg + ';color:#fff;border:0;border-radius:9px;padding:.55rem 1.1rem;font-weight:700;cursor:pointer;min-width:96px">'
                + btn_tx + '</button></div>')
            if key == "watch" and on:
                rows.append(self.watch_config_panel())
            if key == "schwarm" and on:
                rows.append(schwarm_panel())
            if key == "keepalive" and on:
                kd = feats.get("keepalive_dps", {})
                subs = []
                for dpk in ("30046", "30057", "30066", "3032"):
                    cd = kd.get(dpk, {}); don = bool(cd.get("enabled", True))
                    lbl = cd.get("label", "dp" + dpk); crit_dp = dpk != "3032"
                    if curlang() == "en": lbl = KEEPALIVE_LABEL_EN.get(lbl, lbl)
                    subs.append(
                        '<div style="display:flex;align-items:center;gap:.6rem;padding:.35rem 0;border-bottom:1px dashed #eee">'
                        '<code style="color:#c2185b">' + dpk + '</code>'
                        '<span style="flex:1;color:#5a6675;font-size:.85rem">' + html.escape(lbl) + '</span>'
                        '<span class="pill" style="background:' + ("#eafaf1" if don else "#f0f1f4") + ';color:' + ("#0a8f4f" if don else "#8893a2") + '">' + (L("an","on") if don else L("aus","off")) + '</span>'
                        '<button onclick="fdp(\'' + dpk + '\',' + ('false' if don else 'true') + ',' + ('true' if crit_dp else 'false') + ')" '
                        'style="background:' + ("#6c7787" if don else "#0a8f4f") + ';color:#fff;border:0;border-radius:8px;padding:.35rem .8rem;font-size:.82rem;font-weight:700;cursor:pointer;min-width:64px">'
                        + (L("aus","off") if don else L("an","on")) + '</button></div>')
                rows.append(
                    '<div style="margin:-.2rem 0 .5rem 1rem;padding:.5rem .8rem;background:#faf7f9;border:1px solid #f0e3ec;border-radius:9px">'
                    '<div style="font-size:.8rem;color:#8893a2;font-weight:700;text-transform:uppercase;letter-spacing:.3px;margin-bottom:.3rem">'
                    + L("Einzelne Eingänge (Datenpunkte)","Individual inputs (datapoints)") + '</div>' + "".join(subs) + '</div>')
        js = """<script>
function fdp(dp,on,crit){
 if(crit&&!on&&!confirm('Eingang '+dp+' abschalten?\\n\\nDieser Eingang hält die bus-getriebene Steuerung. Abschalten nur für Tests – sonst kann Heizen/Kühlen ausfallen.'))return;
 fetch('/api/feature',{method:'POST',body:JSON.stringify({key:'keepalive',dp:dp,on:on,confirm:true})}).then(function(r){return r.json();}).then(function(j){
  if(j.ok){location.reload();}else{alert('Fehler: '+j.fehler);}
 }).catch(function(e){alert('Fehler: '+e);});
}
function wsave(){
 var b={max_starts_per_h:document.getElementById('wc_max_starts_per_h').value,
        ww_delta_k:document.getElementById('wc_ww_delta_k').value,
        ww_hours:document.getElementById('wc_ww_hours').value,
        webhook_url:document.getElementById('wc_webhook_url').value,
        mqtt:document.getElementById('wc_mqtt').checked};
 document.getElementById('wc_msg').textContent='...';
 fetch('/api/watch/config',{method:'POST',body:JSON.stringify(b)}).then(function(r){return r.json();}).then(function(j){
  if(j.ok){document.getElementById('wc_msg').style.color='#0a8f4f';document.getElementById('wc_msg').textContent='\u2713 gespeichert';}
  else{document.getElementById('wc_msg').style.color='#d6202f';document.getElementById('wc_msg').textContent=j.fehler;}
 }).catch(function(e){document.getElementById('wc_msg').textContent='Fehler: '+e;});
}
function ftoggle(key,on,crit){
 if(key==='schwarm'&&on&&!confirm('Dem Projekt helfen und Schwarmwissen einschalten?\\n\\nDein HoxPi sendet dann anonym, welche Datenpunkte antworten, und die Nummern der Störungen der letzten 90 Tage an öffentliche Nostr-Relays. Keine Messwerte, keine Adresse. Jederzeit hier abschaltbar.'))return;
 if(crit&&!on&&!confirm('Keepalive wirklich abschalten?\\n\\nOhne Keepalive driften die bus-getriebenen Einstellungen evtl. weg – die relais-freie Heiz-/Kühlsteuerung kann ausfallen. Nur für Tests!'))return;
 fetch('/api/feature',{method:'POST',body:JSON.stringify({key:key,on:on,confirm:true})}).then(function(r){return r.json();}).then(function(j){
  if(j.ok){location.reload();}else{alert('Fehler: '+j.fehler);}
 }).catch(function(e){alert('Fehler: '+e);});
}
</script>"""
        if curlang() == "en":
            for _de, _en in FEATURE_JS_EN: js = js.replace(_de, _en)
        return ('<div class="domain"><div class="dh" style="background:#c2185b;background-image:linear-gradient(90deg,rgba(255,255,255,.15),rgba(255,255,255,0))"><span class="ic">🎛️</span><h2>'
                + L("Funktionen ein-/ausschalten","Enable / disable functions") + '</h2></div><div class="dbody">'
                + '<p>' + L("Jede Zusatzfunktion lässt sich hier abschalten. Wirkt sofort (spätestens beim nächsten Prüf-Zyklus des Dienstes).",
                            "Each optional function can be turned off here. Takes effect immediately (at latest on the service's next check cycle).") + '</p>'
                + "".join(rows) + js + '</div></div>')

    def json_out(self, obj, status=200, cookie=None):
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(data)

    def cookie(self, name):
        for part in self.headers.get("Cookie", "").split(";"):
            part = part.strip()
            if part.startswith(name + "="):
                return part.split("=", 1)[1]
        return None

    def session_ok(self):
        for part in self.headers.get("Cookie", "").split(";"):
            part = part.strip()
            if part.startswith("hoxpi_session="):
                tok = part.split("=", 1)[1]
                exp = SESSIONS.get(tok)
                if exp and exp > _time.time():
                    return True
        return False

    def _read_json(self):
        ln = int(self.headers.get("Content-Length", 0) or 0)
        if ln < 0 or ln > MAX_BODY:
            raise ValueError("Anfrage zu gross")
        return json.loads(self.rfile.read(ln) or b"{}") if ln else {}

    def api_auth_setup(self):
        try:
            body = self._read_json()
            if auth_enabled():
                self.json_out({"ok": False, "fehler": "2FA ist schon aktiv"}); return
            sec = _auth_pending.get(self.cookie("hoxpi_setup") or "")
            if not sec:
                self.json_out({"ok": False, "fehler": "Kein Setup gestartet - Seite Sicherheit neu laden"}); return
            ip = self.client_address[0]
            if not auth_try(ip):
                self.json_out({"ok": False, "fehler": "Zu viele Versuche - 5 Minuten warten"}, 429); return
            if not totp_ok(sec, body.get("code", "")):
                auth_fail(ip)
                self.json_out({"ok": False, "fehler": "Code falsch - Uhrzeit am Handy prüfen und neu versuchen"}); return
            import os as _os
            fd = _os.open(AUTH_PATH, _os.O_WRONLY | _os.O_CREAT | _os.O_TRUNC, 0o600)
            with _os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"secret": sec, "aktiviert": datetime.datetime.now().isoformat(timespec="seconds")}, f)
            _auth_pending.clear()   # alle offenen Setups verwerfen
            tok = new_session()
            self.json_out({"ok": True}, cookie=f"hoxpi_session={tok}; Path=/; Max-Age=2592000; HttpOnly; SameSite=Lax")
        except Exception as e:
            self.json_out({"ok": False, "fehler": str(e)})

    def api_auth_login(self):
        try:
            body = self._read_json()
            sec = auth_secret()
            if not sec:
                self.json_out({"ok": False, "fehler": "2FA ist nicht eingerichtet"}); return
            ip = self.client_address[0]
            if not auth_try(ip):
                self.json_out({"ok": False, "fehler": "Zu viele Versuche - 5 Minuten warten"}, 429); return
            if not totp_ok(sec, body.get("code", "")):
                auth_fail(ip)
                self.json_out({"ok": False, "fehler": "Code falsch"}); return
            tok = new_session()
            self.json_out({"ok": True}, cookie=f"hoxpi_session={tok}; Path=/; Max-Age=2592000; HttpOnly; SameSite=Lax")
        except Exception as e:
            self.json_out({"ok": False, "fehler": str(e)})

    def api_auth_off(self):
        try:
            body = self._read_json()
            sec = auth_secret()
            if not sec:
                self.json_out({"ok": False, "fehler": "2FA ist nicht aktiv"}); return
            ip = self.client_address[0]
            if not auth_try(ip):
                self.json_out({"ok": False, "fehler": "Zu viele Versuche - 5 Minuten warten"}, 429); return
            if not (self.session_ok() and totp_ok(sec, body.get("code", ""))):
                auth_fail(ip)
                self.json_out({"ok": False, "fehler": "Angemeldete Sitzung + gueltiger Code noetig"}); return
            import os as _os
            _os.remove(AUTH_PATH)
            SESSIONS.clear()
            self.json_out({"ok": True})
        except Exception as e:
            self.json_out({"ok": False, "fehler": str(e)})

    def sicherheit(self):
        js = """<script>
function apost(url, body, msgid){
 document.getElementById(msgid).textContent='...';
 fetch(url,{method:'POST',body:JSON.stringify(body)}).then(function(r){return r.json();}).then(function(j){
  if(j.ok){location.reload();}else{document.getElementById(msgid).textContent=j.fehler;}
 }).catch(function(e){document.getElementById(msgid).textContent='Fehler: '+e;});
}
</script>"""
        out = ['<h1>' + L("Sicherheit", "Security") + '</h1>']
        if not auth_enabled():
            # Jeder Browser bekommt sein EIGENES Setup-Geheimnis (Cookie hoxpi_setup). Frueher sah
            # jeder Besucher dasselbe Geheimnis und kannte so den spaeteren 2FA-Schluessel.
            import secrets as _sx
            stok = self.cookie("hoxpi_setup")
            if not stok or stok not in _auth_pending:
                stok = _sx.token_hex(16)
                if len(_auth_pending) > 50:
                    _auth_pending.clear()
                _auth_pending[stok] = gen_secret()
                self._extra_cookie = f"hoxpi_setup={stok}; Path=/; Max-Age=3600; HttpOnly; SameSite=Strict"
            sec = _auth_pending[stok]
            uri = "otpauth://totp/HoxPi?secret=" + sec + "&issuer=HoxPi"
            qr = qr_svg(uri)
            out.append('<div class="note warn">' + L(
              "Schreibaktionen (Register-Freigaben, Netzwerk, Statistik-Schalter) sind aktuell <b>ohne Anmeldung</b> möglich - ok im vertrauensvollen Heimnetz, aber besser mit Schutz.",
              "Write actions (register permissions, network, statistics toggle) are currently possible <b>without sign-in</b> - fine in a trusted home network, but better protected.") + '</div>')
            out.append('<div class="domain"><div class="dh"><span class="ic">\U0001F510</span><h2>' + L("Zwei-Faktor-Schutz einrichten (empfohlen)", "Set up two-factor protection (recommended)") + '</h2></div><div class="dbody">')
            out.append('<ol style="line-height:1.9">')
            out.append('<li>' + L("Authenticator-App öffnen (Google Authenticator, Microsoft Authenticator, Aegis, 1Password ...)", "Open an authenticator app (Google Authenticator, Microsoft Authenticator, Aegis, 1Password ...)") + '</li>')
            out.append('<li>' + L("QR-Code scannen", "Scan the QR code") + (' <b>' + L("oder Schlüssel manuell eingeben:", "or enter the key manually:") + '</b>' if not qr else ':') + '</li></ol>')
            if qr:
                out.append('<div style="background:#fff;display:inline-block;padding:10px;border:1px solid #e1e5ec;border-radius:10px">' + qr + '</div>')
            out.append('<p><code style="font-size:1.05rem;letter-spacing:1px">' + html.escape(sec) + '</code></p>')
            out.append('<p>3. ' + L("Den 6-stelligen Code aus der App eingeben:", "Enter the 6-digit code from the app:") + ' <input id="scode" inputmode="numeric" maxlength="6" style="width:90px;padding:.4rem;font-size:1.1rem;letter-spacing:2px"> '
                       '<button onclick="apost(\'/api/auth/setup\',{code:document.getElementById(\'scode\').value},\'smsg\')" style="background:#0a8f4f;color:#fff;border:0;border-radius:8px;padding:.55rem 1.2rem;font-weight:700;cursor:pointer">' + L("Aktivieren", "Enable") + '</button> <span id="smsg" style="color:#d6202f"></span></p>')
            out.append('<div class="note">' + L("Danach verlangen alle Schreibaktionen einmalig den Code; die Anmeldung hält 30 Tage pro Browser (Cookie). Lesen bleibt frei.", "Afterwards all write actions require the code once; the sign-in lasts 30 days per browser (cookie). Reading stays open.") + '</div>')
            out.append('</div></div>')
        else:
            logged = self.session_ok()
            out.append('<div class="note ok">' + L("2FA ist <b>aktiv</b>. Schreibaktionen erfordern eine Anmeldung.", "2FA is <b>enabled</b>. Write actions require sign-in.") + '</div>')
            if logged:
                out.append('<p>' + L("Du bist auf diesem Gerät <b>angemeldet</b> (30 Tage).", "You are <b>signed in</b> on this device (30 days).") + '</p>')
            else:
                out.append('<div class="domain"><div class="dh"><span class="ic">\U0001F511</span><h2>' + L("Anmelden", "Sign in") + '</h2></div><div class="dbody"><p>'
                           + L("6-stelliger Code aus der Authenticator-App:", "6-digit code from your authenticator app:")
                           + ' <input id="lcode" inputmode="numeric" maxlength="6" style="width:90px;padding:.4rem;font-size:1.1rem;letter-spacing:2px"> '
                           '<button onclick="apost(\'/api/auth/login\',{code:document.getElementById(\'lcode\').value},\'lmsg\')" style="background:#e2001a;color:#fff;border:0;border-radius:8px;padding:.55rem 1.2rem;font-weight:700;cursor:pointer">' + L("Anmelden", "Sign in") + '</button> <span id="lmsg" style="color:#d6202f"></span></p></div></div>')
            out.append('<div class="domain"><div class="dh" style="background:#6c7787"><span class="ic">\u26A0</span><h2>' + L("2FA deaktivieren", "Disable 2FA") + '</h2></div><div class="dbody"><p>'
                       + L("Nur mit aktiver Anmeldung + aktuellem Code:", "Requires active sign-in + current code:")
                       + ' <input id="ocode" inputmode="numeric" maxlength="6" style="width:90px;padding:.4rem"> '
                       '<button onclick="apost(\'/api/auth/off\',{code:document.getElementById(\'ocode\').value},\'omsg\')" style="background:#6c7787;color:#fff;border:0;border-radius:8px;padding:.5rem 1rem;cursor:pointer">' + L("Deaktivieren", "Disable") + '</button> <span id="omsg" style="color:#d6202f"></span></p>'
                       + '<div class="note warn">' + L("Handy verloren? Auf der Pi <code>sudo rm " + P.AUTH + "</code> ausführen und den Dashboard-Dienst neu starten - dann ist der Schutz zurückgesetzt.", "Lost your phone? Run <code>sudo rm " + P.AUTH + "</code> on the Pi and restart the dashboard service to reset protection.") + '</div></div></div>')
        out.append(self.feature_section())
        out.append(js)
        return "".join(out)

    def mcp_section(self):
        import subprocess
        try:
            st = subprocess.run(["systemctl", "is-active", "hoxpi-mcp"], capture_output=True, text=True, timeout=5).stdout.strip()
        except Exception:
            st = "?"
        if st != "active":
            return ""
        pre = ('"hoxpi": {\n  "command": "npx",\n  "args": ["-y", "mcp-remote", "http://HOSTIP:8808/mcp", "--allow-http"]\n}')
        return ('<div class="domain"><div class="dh" style="background:#7c4dbe;background-image:linear-gradient(90deg,rgba(255,255,255,.15),rgba(255,255,255,0))"><span class="ic">\U0001F916</span><h2>'
          + L("KI-Assistent (MCP)", "AI assistant (MCP)") + '</h2></div><div class="dbody">'
          + '<p>' + L("HoxPi hat eine eingebaute <b>KI-Schnittstelle</b>: Ein Assistent wie Claude kann die Anlage live inspizieren, Werte erkl\u00e4ren, die Historie auswerten und Fehler eingrenzen \u2013 in normaler Sprache (\u201eWarum l\u00e4dt das Warmwasser nicht?\u201c). Einzige Voraussetzung auf dem PC: <a href=\"https://nodejs.org\" target=\"_blank\">Node.js</a>.",
              "HoxPi has a built-in <b>AI interface</b>: an assistant like Claude can inspect the system live, explain values, analyse history and narrow down faults \u2013 in plain language. Only requirement on the PC: <a href=\"https://nodejs.org\" target=\"_blank\">Node.js</a>.") + '</p>'
          + '<div style="margin:.6rem 0 1rem">'
          + '<a href="/hoxpi-claude-setup.bat" style="display:inline-block;background:#7c4dbe;color:#fff;font-weight:700;padding:.7rem 1.4rem;border-radius:10px;text-decoration:none">\u2B07 ' + L("Claude-Einrichtung (Windows)", "Claude setup (Windows)") + '</a> '
          + '<a href="/hoxpi-claude-setup.sh" style="display:inline-block;background:#9b7bd4;color:#fff;font-weight:600;padding:.7rem 1.1rem;border-radius:10px;text-decoration:none;margin-left:.4rem">\u2B07 macOS</a>'
          + '</div>'
          + '<p>' + L("Windows: Datei herunterladen, <b>doppelklicken</b> \u2013 sie tr\u00e4gt HoxPi in Claude ein und startet Claude neu. macOS: <code>bash hoxpi-claude-setup.sh</code> im Terminal. Danach in Claude einfach fragen: \u201eWie geht\u2019s meiner Heizung?\u201c",
              "Windows: download the file and <b>double-click</b> \u2013 it registers HoxPi in Claude and restarts Claude. macOS: run <code>bash hoxpi-claude-setup.sh</code>. Then just ask Claude: \u201cHow is my heating doing?\u201d") + '</p>'
          + '<details><summary style="cursor:pointer;color:#5a6675">' + L("Manuell einrichten (Profis)", "Manual setup (pros)") + '</summary>'
          + '<p>' + L("Claude beenden, dann in <code>claude_desktop_config.json</code> unter <code>mcpServers</code>:", "Quit Claude, then add under <code>mcpServers</code> in <code>claude_desktop_config.json</code>:") + '</p>'
          + '<pre id="mcpjson" style="background:#f3f4f7;border:1px solid #e1e5ec;border-radius:8px;padding:.7rem .9rem;font-size:.85rem;overflow:auto">' + html.escape(pre) + '</pre>'
          + '<script>var _mj=document.getElementById("mcpjson");_mj.textContent=_mj.textContent.replace("HOSTIP",location.hostname);</script></details>'
          + '<div class="note" style="margin-top:.8rem">' + L("Werkzeuge: Status, Diagnose, Register lesen/suchen, Historie (Grafana-Daten), Whitelist ansehen. <b>Schreiben ist standardm\u00e4\u00dfig deaktiviert</b> \u2013 aktivierbar in " + P.MCP_CFG + " (enable_write); jede \u00c4nderung braucht zus\u00e4tzlich eine Best\u00e4tigung und l\u00e4uft durch alle Bridge-Sicherungen. Hinweis: Claudes gehostete \u201eCustom Connectors\u201c verlangen eine \u00f6ffentliche https-Adresse \u2013 im Heimnetz ist dieser lokale Weg der richtige.",
              "Tools: status, diagnosis, read/search registers, history (Grafana data), view whitelist. <b>Writing is disabled by default</b> (config.json: enable_write); every change also needs explicit confirmation and passes all bridge safeguards. Note: Claude's hosted \u201cCustom Connectors\u201d require a public https address \u2013 on a home network this local route is the way to go.") + '</div>'
          + '</div></div>')

    def home(self):
        _cs = cache_stale_note()  # R8b
        _stat = (f'<div class="v" style="font-size:1.05rem;color:#b26a00" title="{html.escape(_cs)}">♻️ ' + L("Warm-Cache aktiv", "warm cache active") + f" ({bridge_state().get('stale')})</div>") if _cs else (('<div class="v ok" style="font-size:1.05rem">' + L("aktiv · liest live","active · reading live") + "</div>") if bridge_live() else ('<div class="v" style="font-size:1.05rem;color:#b00020">' + L("keine Daten von der Bridge","no data from the bridge") + "</div>"))
        return f"""<h1>{L("Deine Hoval-Anlage im Netzwerk","Your Hoval system on the network")}</h1>
<p>{L("Dieser Raspberry Pi liest <b>Wärmepumpe</b> und <b>Wohnraumlüftung</b> über den Hoval-CAN-Bus aus und stellt alle Werte als <b>Modbus-TCP</b> bereit — wie der originale Hoval-Gateway. So können <b>Loxone</b> und <b>Home Assistant</b> die Anlage lesen (und gezielt steuern), ganz ohne Cloud.","This Raspberry Pi reads the <b>heat pump</b> and <b>ventilation</b> over the Hoval CAN bus and exposes every value as <b>Modbus-TCP</b> — just like the original Hoval gateway. So <b>Loxone</b> and <b>Home Assistant</b> can read (and selectively control) the system, entirely without cloud.")}</p>
{schema()}
<div class="grid3" style="margin-top:1rem">
  <div class="card"><div class="n">{L("Datenfluss","Data flow")}</div><div class="v" style="font-size:1rem">CAN → Pi → Modbus</div></div>
  <div class="card"><div class="n">{L("Adresse (Modbus-TCP)","Address (Modbus-TCP)")}</div><div class="v" style="font-size:1.05rem">192.0.2.50:502</div></div>
  <div class="card"><div class="n">{L("Status","Status")}</div>{_stat}</div>
</div>
<div class="domain"><div class="dh" style="background:#c2185b;background-image:linear-gradient(90deg,rgba(255,255,255,.15),rgba(255,255,255,0))"><span class="ic">🛒</span><h2>{L("Hardware-Vorschlag","Hardware suggestion")}</h2></div><div class="dbody">
<p>{L("Das braucht man, um HoxPi nachzubauen — günstige Standardteile:","What you need to build HoxPi — inexpensive standard parts:")}</p>
<table><tr><th>{L("Teil","Part")}</th><th>{L("Hinweis","Note")}</th></tr>
<tr><td>{L("Einplatinen-Rechner","Single-board computer")}</td><td>{L("Raspberry Pi 4 (2 GB reichen)","Raspberry Pi 4 (2 GB is enough)")}</td></tr>
<tr><td>{L("USB-CAN-Adapter","USB-CAN adapter")}</td><td>DSD-TECH SH-C30G</td></tr>
<tr><td>{L("PoE-Splitter (optional)","PoE splitter (optional)")}</td><td>{L("5 V, <b>mindestens 3 A</b> (der Pi 4 braucht 5 V/3 A)","5 V, <b>at least 3 A</b> (the Pi 4 needs 5 V/3 A)")}</td></tr>
<tr><td>{L("Gehäuse","Case")}</td><td>{L("passend für Raspberry Pi 4","for Raspberry Pi 4")}</td></tr>
<tr><td>{L("microSD-Karte","microSD card")}</td><td>{L("ab 16 GB","16 GB or more")}</td></tr>
</table>
<div class="note" style="margin-top:.8rem">{L("PoE ist optional — der Pi kann auch per USB-Netzteil (5 V/3 A) laufen. Anschluss am Hoval-CAN erfolgt am <b>WEZ-Modul</b> (Klemme + ⏚ H L). Details auf der Seite <b>Integration</b>.","PoE is optional — the Pi can also run from a USB power supply (5 V/3 A). The Hoval CAN is tapped at the <b>WEZ module</b> (terminal + ⏚ H L). Details on the <b>Integration</b> page.")}</div>
</div></div>
<h2 class="sec">{L("Die Seiten","The pages")}</h2>
<ul>
<li><b>Live</b> \u2013 {L("Live-Werte in Klartext, nach Bereichen gruppiert.","live values in plain text, grouped by area.")}</li>
<li><b>Display</b> \u2013 {L("Ansicht wie am Wandbedienteil und der Parameterkatalog, jeder Wert mit Alter.","wall-panel style view and the parameter catalogue, every value with its age.")}</li>
<li><b>{L("Alle Werte","All values")}</b> \u2013 {L("jeder dekodierte Datenpunkt mit Bezeichnung, Beschreibung (Maus drüber!) und Wert.","every decoded data point with label, description (hover!) and value.")}</li>
<li><b>Register</b> \u2013 {L("alle @@NREG@@ Register, sortier- und durchsuchbar, mit Schreibfreigabe per Haken.","all @@NREG@@ registers, sortable and searchable, with write permission checkboxes.")}</li>
<li><b>Integration</b> \u2013 {L("Loxone, Home Assistant, Statistik (Grafana) und KI-Assistent (MCP) anbinden, komplette Anleitung.","connect Loxone, Home Assistant, statistics (Grafana) and the AI assistant (MCP), full guide.")}</li>
<li><b>{L("Assistent","Wizard")}</b> \u2013 {L("führt Schritt für Schritt durch die Inbetriebnahme.","walks you through commissioning step by step.")}</li>
<li><b>{L("Sicherheit","Security")}</b> \u2013 {L("Zwei-Faktor-Schutz, Funktionen ein- und ausschalten, Störungs-Wächter, Updates.","two-factor protection, switching features on and off, fault watcher, updates.")}</li>
<li><b>{L("Verlauf","History")}</b> \u2013 {L("Diagramme über 24 Stunden, 7 und 30 Tage.","charts over 24 hours, 7 and 30 days.")}</li>
</ul>
<div class="domain"><div class="dh" style="background:#c2185b;background-image:linear-gradient(90deg,rgba(255,255,255,.15),rgba(255,255,255,0))"><span class="ic">\u2764\ufe0f</span><h2>{L("HoxPi unterst\u00fctzen","Support HoxPi")}</h2></div><div class="dbody">
<p>{L("HoxPi ist kostenlos und Open Source \u2013 entwickelt in der Freizeit. Wenn es dir hilft, freue ich mich \u00fcber einen Kaffee oder eine kleine Spende. Das finanziert Test-Hardware und h\u00e4lt das Projekt am Leben.","HoxPi is free and open source \u2013 built in my spare time. If it helps you, a coffee or small donation is much appreciated. It funds test hardware and keeps the project alive.")}</p>
<div style="display:flex;gap:.7rem;flex-wrap:wrap;margin-top:.3rem">
<a href="https://buymeacoffee.com/quantumglitch" target="_blank" style="display:inline-flex;align-items:center;gap:.4rem;background:#ffdd00;color:#1c2531;font-weight:700;padding:.7rem 1.3rem;border-radius:11px;text-decoration:none;box-shadow:0 2px 8px rgba(0,0,0,.12)">\u2615 Buy me a coffee</a>
<a href="https://www.paypal.com/donate/?hosted_button_id=HWBBHDSVD3MCC" target="_blank" style="display:inline-flex;align-items:center;gap:.4rem;background:#0070ba;color:#fff;font-weight:700;padding:.7rem 1.3rem;border-radius:11px;text-decoration:none;box-shadow:0 2px 8px rgba(0,0,0,.12)">{L("PayPal-Spende","PayPal donate")}</a>
</div></div></div>"""

    def werte(self):
        regs = [it[0] for _,_,subs in DOMAINS for _,items in subs for it in items if it[0] is not None]
        vals, ok = read_modbus(regs + [19870, RL_FALLBACK_HI, RL_FALLBACK_LO])
        if not ok:
            return f'<h1>{L("Werte","Values")}</h1><div class="note warn">⚠️ {L("Brücke (Modbus :502) nicht erreichbar.","Bridge (Modbus :502) not reachable.")}</div>'
        out = [f'<h1>{L("Live-Werte","Live values")}</h1>']
        _rl_fb = rl_fallback(vals)  # 1535 stumm (nach Netz-Ein) -> WP-Rücklauf 31894/31895
        _kk_st = kk_stumm(vals)  # fn=7-Kältekreis antwortet nicht (alle fünf 0) -> Karten „—"
        _kw = kuehl_wartet(vals)
        if _kw is not None:
            out.append(f'<div class="note warn">⏳ {html.escape(kuehl_wartet_txt(_kw))}</div>')
        _cs = cache_stale_note()  # R8b: Werte noch aus dem Warm-Cache?
        if _cs:
            out.append(f'<div class="note warn">♻️ {html.escape(_cs)}</div>')
        dcol = {"Wärmepumpe":"#e2001a","Heizung & Kühlung":"#e2001a","Warmwasser":"#c2185b","Wohnraumlüftung":"#69b41e"}
        for title, icon, subs in DOMAINS:
            c = dcol.get(title, "#e2001a")
            out.append(f'<div class="domain"><div class="dh" style="background:{c};background-image:linear-gradient(90deg,rgba(255,255,255,.15),rgba(255,255,255,0))"><span class="ic">{icon}</span><h2>{html.escape(tl(title))}</h2></div><div class="dbody">')
            for subtitle, items in subs:
                if subtitle:
                    out.append(f'<div class="sub">{html.escape(tl(subtitle))}</div>')
                out.append('<div class="cards">')
                for reg, name, unit, dec, signed in items:
                    if reg is None:
                        out.append(f'<div class="note-card">ℹ️ {html.escape(tl(name))}</div>')
                        continue
                    raw = vals.get(reg)
                    if reg in ENUM:
                        txt = enum_txt(reg, raw) if raw is not None else "—"
                        cls = "val" if raw is not None else "muted"
                    else:
                        txt, cls = fmt(raw, unit, dec, signed, reg)
                        if reg in KK_REGS and _kk_st:
                            txt, cls = "—", "muted"
                        if reg == 1539 and _kw is not None:
                            txt += kuehl_wartet_status(_kw)
                    d = html.escape(desc(reg, tl(name), unit))
                    _z = get_labels().get(str(reg))
                    if reg == 1535 and _rl_fb:
                        _z = (_z + " · " if _z else "") + L("WP-Rücklauf (Ersatz)", "HP return (fallback)")
                    if reg in KK_REGS and _kk_st:
                        _z = (_z + " · " if _z else "") + L("Regler antwortet nicht", "controller not answering")
                    _nm = html.escape(tl(name)) + (f'<span class="ze">{html.escape(_z)}</span>' if _z else "")
                    out.append(f'<div class="card" title="{d}"><div class="n">{_nm}</div>'
                               f'<div class="v {cls}">{html.escape(txt)}</div><span class="tt">{d}</span></div>')
                out.append('</div>')
            out.append('</div></div>')
        out.append(f'<div class="note" style="margin-top:1rem">{L("Aktualisiert alle 10 s · — = kein Sensor / nicht belegt.","Updated every 10 s · — = no sensor / not assigned.")}</div>')
        return "".join(out)

    def alle(self):
        m = regmap()
        if not m: return f'<h1>{L("Alle Werte","All values")}</h1><div class="note warn">{L("Register-Map nicht ladbar.","Register map not loadable.")}</div>'
        vals = read_all(sorted(m.keys()))
        if not vals: return f'<h1>{L("Alle Werte","All values")}</h1><div class="note warn">⚠️ {L("Brücke (Modbus :502) nicht erreichbar.","Bridge (Modbus :502) not reachable.")}</div>'
        secs = [(L("Wärmepumpe (UnitId 1)","Heat pump (UnitId 1)"),"🔥",1),(L("Wohnraumlüftung (UnitId 520)","Ventilation (UnitId 520)"),"💨",520)]
        out = [f'<h1>{L("Alle Live-Werte","All live values")}</h1>',
               f'<p>{L("Automatisch aus dem CAN-Bus dekodiert — jeder Datenpunkt mit Register, Hoval-Bezeichnung und Wert. — = kein Sensor / nicht belegt.","Automatically decoded from the CAN bus — every data point with register, Hoval label and value. — = no sensor / not assigned.")}</p>']
        out.append(discovery_card())
        tr=0; ts=0
        for title, icon, uid in secs:
            regs = sorted(r for r in m if m[r]["unit_id"]==uid)
            real=[]
            for reg in regs:
                if reg not in vals: continue
                txt,sent = decode_reg(m[reg], vals[reg])
                if sent: ts+=1; continue
                tr+=1; real.append((reg, rt_name(reg, m[reg]["name"] or ""), txt))
            c = "#69b41e" if uid==520 else "#e2001a"
            out.append(f'<div class="domain"><div class="dh" style="background:{c};background-image:linear-gradient(90deg,rgba(255,255,255,.15),rgba(255,255,255,0))"><span class="ic">{icon}</span><h2>{html.escape(title)} · {len(real)} {L("Werte","values")}</h2></div><div class="dbody">')
            out.append(f'<table><tr><th>{L("Register","Register")}</th><th>{L("Bezeichnung","Label")}</th><th>{L("Wert","Value")}</th></tr>')
            for reg,name,txt in real:
                d = html.escape(rt_desc(reg) or desc(reg, name, m[reg].get("unit",""), m[reg].get("writable")))
                out.append(f'<tr><td><code>{reg}</code></td><td title="{d}" style="cursor:help">{html.escape(name)}</td><td class="val">{html.escape(txt)}</td></tr>')
            out.append('</table></div></div>')
        out.append(f'<div class="note ok" style="margin-top:1rem"><b>{tr}</b> {L("aktive Werte","active values")} · {ts} {L("Register ohne Sensor (—) · aktualisiert alle 10 s.","registers without sensor (—) · updated every 10 s.")}</div>')
        return "".join(out)

    def loxone(self):
        m = regmap()
        regs = [it[0] for _,_,subs in DOMAINS for _,items in subs for it in items if it[0] is not None]
        vals, ok = read_modbus(regs)
        rows=""
        for title,_,subs in DOMAINS:
            for _,items in subs:
                for reg,name,unit,dec,signed in items:
                    if reg is None: continue
                    txt,_c = fmt(vals.get(reg) if ok else None, unit, dec, signed, reg)
                    typ = m.get(reg,{}).get("type","?")
                    d = html.escape(desc(reg, name, unit, m.get(reg,{}).get("writable")))
                    rows += (f"<tr><td><code>{reg}</code></td><td title=\"{d}\" style=\"cursor:help\">{html.escape(name)}</td>"
                             f"<td>{html.escape(txt)}</td><td><span class=pill>{typ}</span></td></tr>")
        return f"""<h1>Anbindung an Loxone</h1>
<p>Der Pi verhält sich wie ein <b>Hoval-Modbus-TCP-Gateway</b>. In Loxone Config ein
<b>Modbus-TCP-Gerät</b> anlegen und die Holding-Register (Funktion 3) lesen. Die Registernummern
entsprechen exakt der offiziellen Hoval-Modbus-Tabelle — die offiziellen Loxone-Hoval-Templates passen 1:1.</p>
<div class="grid3">
 <div class="card"><div class="n">IP-Adresse</div><div class="v" style="font-size:1.05rem">192.0.2.50</div></div>
 <div class="card"><div class="n">Port</div><div class="v" style="font-size:1.05rem">502</div></div>
 <div class="card"><div class="n">Lesen</div><div class="v" style="font-size:1.05rem">FC 3</div></div>
 <div class="card"><div class="n">Schreiben</div><div class="v" style="font-size:1.05rem">gezielt frei</div></div>
</div>
<h2 class="sec">Register-Auswahl (Live-Werte)</h2>
<table><tr><th>Register</th><th>Bedeutung</th><th>Wert</th><th>Typ</th></tr>{rows}</table>
<div class="note" style="margin-top:1rem">Insgesamt <b>439 Register</b> (368 Wärmepumpe + 71 Lüftung). Werte sind
<b>Rohwerte</b> wie beim Hoval-Gateway — Loxone skaliert (z. B. °C ×10) im Template.</div>"""

    def homeassistant(self):
        return f"""<h1>Anbindung an Home Assistant</h1>
<p>HoxPi spricht <b>Modbus-TCP</b>, das Home Assistant von Haus aus unterstützt. Du musst nichts
von Hand abtippen: Lade die fertige Konfiguration herunter, leg sie in den <code>packages</code>-Ordner,
HA neu starten — <b>alle Sensoren erscheinen automatisch</b>, bereits richtig skaliert (°C, %, kW …).</p>
<div style="text-align:center;margin:1.3rem 0">
 <a href="/hoxpi-ha.yaml" download style="display:inline-block;background:#41bdf5;color:#08334a;
  font-weight:700;font-size:1.05rem;padding:.8rem 1.6rem;border-radius:11px;text-decoration:none;
  box-shadow:0 4px 14px rgba(65,189,245,.35)">⬇ hoxpi.yaml herunterladen</a>
 <div style="color:#6c7787;font-size:.85rem;margin-top:.5rem">fertige Modbus-Konfiguration, automatisch aus der Hoval-Tabelle erzeugt</div>
</div>
<div class="domain"><div class="dh" style="background:#41bdf5;background-image:linear-gradient(90deg,rgba(255,255,255,.18),rgba(255,255,255,0))"><span class="ic">🏠</span><h2>In 3 Schritten importieren</h2></div><div class="dbody">
<ol style="line-height:1.8;color:#3a4554">
<li>Datei <code>hoxpi.yaml</code> herunterladen (Button oben) und nach
 <code>&lt;config&gt;/packages/hoxpi.yaml</code> kopieren (Ordner <code>packages</code> ggf. anlegen).</li>
<li>In <code>configuration.yaml</code> einmalig die Packages aktivieren:
<pre style="background:#f3f4f7;border:1px solid #e1e5ec;border-radius:8px;padding:.7rem .9rem;overflow:auto;font-size:.85rem">homeassistant:
  packages: !include_dir_named packages</pre></li>
<li><b>Home Assistant neu starten.</b> Danach findest du alle Werte als <code>sensor.hoxpi_*</code>.</li>
</ol></div></div>
<div class="grid3">
 <div class="card"><div class="n">IP-Adresse</div><div class="v" style="font-size:1.05rem">192.0.2.50</div></div>
 <div class="card"><div class="n">Port</div><div class="v" style="font-size:1.05rem">502</div></div>
 <div class="card"><div class="n">Protokoll</div><div class="v" style="font-size:1.05rem">Modbus-TCP · FC 3</div></div>
</div>
<div class="note ok" style="margin-top:1rem">Anders als bei Loxone sind die Werte hier schon <b>fertig skaliert</b> –
Temperaturen in °C, Leistungen in kW usw. – weil Home Assistant das in der YAML übernimmt.</div>
<div class="note warn" style="margin-top:.8rem">Hinweis: Einen echten „Ein-Klick"-Import gibt es bei Modbus in HA (noch) nicht –
das Herunterladen + Ablegen der Datei ist der schnellste offiziell unterstützte Weg.
Falls deine Pi-IP nicht <code>192.0.2.50</code> ist, in der Datei oben den <code>host:</code> anpassen.</div>"""

    def anleitung(self):
        if curlang() == "en":
            return self.anleitung_en()
        return self.anleitung_de()

    def anleitung_en(self):
        return f"""<h1>Guide — installation &amp; integration</h1>
<p>From wiring to a finished integration in Loxone or Home Assistant. To the outside, HoxPi behaves like an
<b>original Hoval Modbus gateway</b> — which is why the official templates work 1:1.</p>

<div class="domain"><div class="dh" style="background:#c2185b;background-image:linear-gradient(90deg,rgba(255,255,255,.15),rgba(255,255,255,0))"><span class="ic">🔌</span><h2>1 · Connect the hardware</h2></div><div class="dbody">
<ul style="line-height:1.8">
<li>Plug the USB-CAN adapter (DSD-TECH SH-C30G) into the Raspberry Pi.</li>
<li>Connect the three CAN wires <b>in parallel</b> at the Hoval <b>WEZ module</b>, terminal „+ ⏚ H L"
(the existing bus keeps running unchanged): <b>H = blue, L = orange, ⏚ = green</b>.</li>
<li>The WEZ module carries the real <b>TopTronic-E CAN</b> (50 kbit/s, 64 Ω terminated).
<b>Not</b> terminal X4 — that is RS485, not CAN.</li>
<li>Power the Pi (PoE splitter on the network cable or a USB power supply).</li>
</ul></div></div>

<div class="domain"><div class="dh" style="background:#e2001a;background-image:linear-gradient(90deg,rgba(255,255,255,.15),rgba(255,255,255,0))"><span class="ic">💻</span><h2>2 · Software / Pi</h2></div><div class="dbody">
<p>Several services with autostart run on the Pi: <code>can0</code> (CAN interface), the
<b>HoxPi bridge</b> (CAN → Modbus-TCP :502), this dashboard (port 80) and optionally exporter/Prometheus/Grafana for statistics. Once set up,
everything restarts by itself after every power cut.</p>
<div class="note">Pi reachable on the network at <code>192.0.2.50</code> · dashboard: simply this page.
Bridge status: @@BRIDGE_STATUS@@.</div></div></div>

<div class="domain"><div class="dh" style="background:#69b41e;background-image:linear-gradient(90deg,rgba(255,255,255,.15),rgba(255,255,255,0))"><span class="ic">🟩</span><h2>3 · Connect Loxone</h2></div><div class="dbody">
<p>In <b>Loxone Config</b> create a <b>Modbus TCP device</b> → IP <code>192.0.2.50</code>, port <code>502</code>.
Then add the matching Hoval <b>templates</b> from the <b>Loxone Library</b> (that is what the ready-made
device integrations are called there). Which template you need depends on the part of the system:</p>
<table><tr><th>Part of the system</th><th>Loxone template</th><th>when to use</th></tr>
<tr><td>Heat pump<br>(heating, cooling, hot water)</td>
<td><a href="https://library.loxone.com/detail/template-hoval-at-769/overview" target="_blank">Hoval Heating &amp; Cooling</a></td>
<td><b>always</b> — this is the main integration: flow temperatures of the heating circuits and hot water are controlled through it.</td></tr>
<tr><td>Ventilation<br>(HomeVent)</td>
<td><a href="https://library.loxone.com/detail/hoval-template-884/overview" target="_blank">Hoval Ventilation</a></td>
<td>if the <b>ventilation</b> should be visible/controllable in Loxone (stages, humidity, temperatures).</td></tr>
<tr><td>Energy management</td>
<td><a href="https://library.loxone.com/detail/hoval-energy-management-1845/overview" target="_blank">Hoval Energy Management</a></td>
<td><b>optional</b> — only if Loxone should run the heat pump energy-optimised (e.g. PV surplus, load shifting).</td></tr>
</table>
<div class="note" style="margin-top:.8rem">For this system: <b>Heating &amp; Cooling</b> (heat pump) + <b>Ventilation</b> (ventilation unit).
Energy Management only if needed. Each template ships with a (German) „Praxisanleitung Hoval-Loxone" in its download area.</div>
<div class="note ok" style="margin-top:.6rem">The templates expect a <b>Hoval Modbus gateway</b> — exactly what HoxPi emulates.
Register numbers match the Hoval table exactly, so they fit without any adjustment.
Values are <b>raw values</b> (e.g. °C ×10) — the template scales them itself. More on this in the Loxone section above.</div></div></div>

<div class="domain"><div class="dh" style="background:#41bdf5;background-image:linear-gradient(90deg,rgba(255,255,255,.18),rgba(255,255,255,0))"><span class="ic">🏠</span><h2>4 · Connect Home Assistant</h2></div><div class="dbody">
<p>Download the ready-made configuration in the Home Assistant section above
(<code>hoxpi.yaml</code>), put it into the <code>packages</code> folder, restart HA — all sensors
appear automatically and are already scaled (°C, %, kW …).</p></div></div>

<div class="domain"><div class="dh" style="background:#1c2531;background-image:linear-gradient(90deg,rgba(255,255,255,.12),rgba(255,255,255,0))"><span class="ic">💡</span><h2>5 · Tips &amp; notes</h2></div><div class="dbody">
<ul style="line-height:1.8">
<li>The CAN tap is <b>passive &amp; parallel</b> — the existing system stays untouched.</li>
<li>HoxPi starts <b>read-only</b>. Control (changing setpoints) can be enabled selectively,
only for sensible, verified values.</li>
<li>Different Pi IP? Then adjust <code>host:</code> in the Home Assistant file and the device IP in Loxone.</li>
<li>Everything stays <b>local</b>, no cloud access needed.</li>
</ul></div></div>"""

    def anleitung_de(self):
        return f"""<h1>Anleitung — Installation & Anbindung</h1>
<p>Von der Verkabelung bis zur fertigen Anbindung in Loxone oder Home Assistant. HoxPi verhält sich
nach außen wie ein <b>originaler Hoval-Modbus-Gateway</b> — deshalb funktionieren die offiziellen Vorlagen 1:1.</p>

<div class="domain"><div class="dh" style="background:#c2185b;background-image:linear-gradient(90deg,rgba(255,255,255,.15),rgba(255,255,255,0))"><span class="ic">🔌</span><h2>1 · Hardware anschließen</h2></div><div class="dbody">
<ul style="line-height:1.8">
<li>USB-CAN-Adapter (DSD-TECH SH-C30G) in den Raspberry Pi stecken.</li>
<li>Die drei CAN-Adern am Hoval <b>WEZ-Modul</b>, Klemme „+ ⏚ H L", <b>parallel</b> mit aufklemmen
(der bestehende Bus läuft unverändert weiter): <b>H = blau, L = orange, ⏚ = grün</b>.</li>
<li>Am WEZ-Modul liegt der echte <b>TopTronic-E-CAN</b> (50 kbit/s, 64 Ω terminiert).
<b>Nicht</b> an Klemme X4 — das ist RS485, kein CAN.</li>
<li>Pi mit Strom versorgen (PoE-Splitter am Netzwerkkabel oder USB-Netzteil).</li>
</ul></div></div>

<div class="domain"><div class="dh" style="background:#e2001a;background-image:linear-gradient(90deg,rgba(255,255,255,.15),rgba(255,255,255,0))"><span class="ic">💻</span><h2>2 · Software / Pi</h2></div><div class="dbody">
<p>Auf dem Pi laufen mehrere Dienste mit Autostart: <code>can0</code> (CAN-Schnittstelle), die
<b>HoxPi-Brücke</b> (CAN → Modbus-TCP :502) , dieses Dashboard (Port 80) sowie optional Exporter/Prometheus/Grafana für die Statistik. Einmal eingerichtet
startet alles nach jedem Strom-Aus von selbst.</p>
<div class="note">Pi im Netzwerk erreichbar unter <code>192.0.2.50</code> · Dashboard: einfach diese Seite.
Bridge-Status: @@BRIDGE_STATUS@@.</div></div></div>

<div class="domain"><div class="dh" style="background:#69b41e;background-image:linear-gradient(90deg,rgba(255,255,255,.15),rgba(255,255,255,0))"><span class="ic">🟩</span><h2>3 · Loxone anbinden</h2></div><div class="dbody">
<p>In <b>Loxone Config</b> ein <b>Modbus-TCP-Gerät</b> anlegen → IP <code>192.0.2.50</code>, Port <code>502</code>.
Dann die passenden Hoval-<b>Templates</b> aus der <b>Loxone Library</b> einbinden (so heißen die fertigen
Geräte-Integrationen dort — nicht „Vorlagen"). Welches Template du brauchst, hängt vom Anlagenteil ab:</p>
<table><tr><th>Anlagenteil</th><th>Loxone-Template</th><th>wann nehmen</th></tr>
<tr><td>Wärmepumpe<br>(Heizen, Kühlen, Warmwasser)</td>
<td><a href="https://library.loxone.com/detail/template-hoval-at-769/overview" target="_blank">Hoval Heating &amp; Cooling</a></td>
<td><b>immer</b> — das ist die Hauptintegration: Vorlauftemperaturen der Heizkreise und Warmwasser werden hierüber geregelt.</td></tr>
<tr><td>Wohnraumlüftung<br>(HomeVent)</td>
<td><a href="https://library.loxone.com/detail/hoval-template-884/overview" target="_blank">Hoval Ventilation</a></td>
<td>wenn die <b>Lüftung</b> in Loxone sichtbar/steuerbar sein soll (Stufen, Feuchte, Temperaturen).</td></tr>
<tr><td>Energiemanagement</td>
<td><a href="https://library.loxone.com/detail/hoval-energy-management-1845/overview" target="_blank">Hoval Energy Management</a></td>
<td><b>optional</b> — nur wenn Loxone die WP energieoptimiert fahren soll (z. B. PV-Überschuss, Lastverschiebung).</td></tr>
</table>
<div class="note" style="margin-top:.8rem">Für deine Anlage: <b>Heating &amp; Cooling</b> (Wärmepumpe) + <b>Ventilation</b> (Lüftung).
Energy Management nur bei Bedarf. Jedes Template hat im Download-Bereich eine deutsche „Praxisanleitung Hoval-Loxone".</div>
<div class="note ok" style="margin-top:.6rem">Die Templates erwarten einen <b>Hoval-Modbus-Gateway</b> — genau den spielt HoxPi.
Registernummern stimmen exakt mit der Hoval-Tabelle, also passen sie ohne Anpassung.
Werte sind <b>Rohwerte</b> (z. B. °C ×10) — das Template skaliert selbst. Mehr dazu: der Loxone-Abschnitt weiter oben.</div></div></div>

<div class="domain"><div class="dh" style="background:#41bdf5;background-image:linear-gradient(90deg,rgba(255,255,255,.18),rgba(255,255,255,0))"><span class="ic">🏠</span><h2>4 · Home Assistant anbinden</h2></div><div class="dbody">
<p>Fertige Konfiguration im Home-Assistant-Abschnitt weiter oben herunterladen
(<code>hoxpi.yaml</code>), in den <code>packages</code>-Ordner legen, HA neu starten — alle Sensoren
erscheinen automatisch und sind bereits skaliert (°C, %, kW …).</p></div></div>

<div class="domain"><div class="dh" style="background:#1c2531;background-image:linear-gradient(90deg,rgba(255,255,255,.12),rgba(255,255,255,0))"><span class="ic">💡</span><h2>5 · Tipps &amp; Hinweise</h2></div><div class="dbody">
<ul style="line-height:1.8">
<li>Der CAN-Abgriff ist <b>passiv &amp; parallel</b> — die bestehende Anlage bleibt unberührt.</li>
<li>HoxPi startet <b>schreibgeschützt</b>. Steuern (Sollwerte ändern) lässt sich gezielt freischalten,
nur für sinnvolle, geprüfte Werte.</li>
<li>Andere Pi-IP? Dann in der Home-Assistant-Datei den <code>host:</code> und in Loxone die Geräte-IP anpassen.</li>
<li>Alles bleibt <b>lokal</b>, kein Cloud-Zugang nötig.</li>
</ul></div></div>"""

class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

# HOXPI_HTTP_BIND / HOXPI_HTTP_PORT: optional, e.g. 127.0.0.1 / 8080 behind a reverse proxy (default: all interfaces, port 80)
if __name__ == "__main__":
    with Server((os.environ.get("HOXPI_HTTP_BIND", ""), int(os.environ.get("HOXPI_HTTP_PORT", "80"))), H) as s:
        s.serve_forever()
