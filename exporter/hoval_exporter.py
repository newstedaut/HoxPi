#!/usr/bin/env python3
"""HoxPi Prometheus-Exporter: liest kuratierte Register der Bridge (Modbus localhost:502)."""
import http.server, socketserver, socket, struct, threading

def _hoxpi_home():
    """Install directory of HoxPi: $HOXPI_HOME, else HOXPI_HOME= in /etc/default/hoxpi
    (written by install.sh), else /home/admin (old default, unchanged for existing installs)."""
    import os as _o
    h = _o.environ.get("HOXPI_HOME", "").strip()
    if not h:
        try:
            with open("/etc/default/hoxpi", encoding="utf-8") as _f:
                for _l in _f:
                    if _l.startswith("HOXPI_HOME="):
                        h = _l.split("=", 1)[1].strip().strip('"').strip("'")
                        break
        except OSError:
            pass
    return (h or "/home/admin").rstrip("/")


HOXPI_HOME = _hoxpi_home()


# name -> (reg, scale, signed)
R16 = {
 "hoval_aussentemp_c": (1477, 0.1, True),
 "hoval_vorlauf_c": (18760, 0.1, True),
 "hoval_ruecklauf_c": (1535, 0.1, True),
 "hoval_ww_ist_c": (1500, 0.1, True),
 "hoval_ww_soll_c": (1499, 0.1, True),
 "hoval_raum_ist_c": (1510, 0.1, True),
 "hoval_p_el_kw": (25611, 0.01, True),
 "hoval_p_th_kw": (25612, 1, True),
 "hoval_modulation_pct": (18726, 1, False),
 "hoval_hc1_status": (1501, 1, False),
 "hoval_hc2_status": (1502, 1, False),
 "hoval_ww_status": (1504, 1, False),
 "hoval_wp_detailstatus": (18723, 1, False),   # U8 WEZ-Statuscode (Backlog #14: vorher 0,1 -> 5.1/1.6 statt 51/16)
 "hoval_sg_status": (27537, 1, False),
 "hoval_sg_befehl": (27545, 1, False),
 "hoval_offset_ww_k": (27509, 0.1, True),
 "hoval_offset_hk1_k": (27528, 0.1, True),
 "hoval_offset_kk1_k": (27531, 0.1, True),
 "hoval_uka": (19870, 1, False),
 "hoval_kwl_feuchte_abluft_pct": (23627, 1, False),
 "hoval_kwl_temp_abluft_c": (23633, 0.1, True),
 "hoval_kwl_luefter_pct": (23634, 1, False),
 "hoval_kwl_co2_pct": (28940, 1, False),
 # --- KWL/HomeVent erweitert (Loop 06.09.2026, Feld 5): HV-Register aus registers.json ---
 "hoval_kwl_voc_abluft_pct": (23628, 1, False),
 "hoval_kwl_voc_aussenluft_pct": (23629, 1, False),
 "hoval_kwl_temp_aussenluft_c": (23632, 0.1, True),
 "hoval_kwl_modulation_pct": (23625, 1, False),
 "hoval_kwl_modulation_normal_pct": (23623, 1, False),
 "hoval_kwl_modulation_eco_pct": (23624, 1, False),
 "hoval_kwl_feuchte_soll_pct": (23626, 1, False),
 "hoval_kwl_betriebswahl": (23622, 1, False),
 "hoval_kwl_luftqualitaet_regelung": (23630, 1, False),
 "hoval_kwl_status_regelung": (23631, 1, False),
 "hoval_kwl_wartung_konfig": (28934, 1, False),
 "hoval_arbeitszahl": (27467, 0.1, False),   # dp23008 Gesamt-Arbeitszahl (Loop 06.09.2026)
 "hoval_fa_cop": (27490, 0.1, False),
 "hoval_quelle_vl_c": (27491, 0.1, True),
 "hoval_quelle_rl_c": (27492, 0.1, True),
 "hoval_wasserdruck_bar": (1538, 0.1, True),
 "hoval_fa_kuehl_soll_c": (1524, 0.1, True),
 "hoval_fa_wez_temp_c": (1525, 0.1, True),
 "hoval_fa_ruecklauf_c": (1535, 0.1, True),
 # --- FA-Ebene fg=60/fn=254 + Anlageleistung (Backlog #8, 02.09.2026) ---
 "hoval_wez_status": (1539, 1, False),
 "hoval_fehlercode": (1534, 1, False),
 "hoval_stoerungsflag": (1540, 1, False),
 "hoval_leistung_soll_heizen_pct": (18764, 0.1, True),
 "hoval_leistung_soll_ww_pct": (18765, 0.1, True),
 "hoval_leistung_soll_kuehlen_pct": (18766, 0.1, True),
 "hoval_leistung_soll_aktiv_pct": (18767, 0.1, True),
 "hoval_leistung_anforderung": (18768, 1, False),
}
# Rohwerte, die "kein Wert" bedeuten (zusaetzlich zu 0x8000/0xFFFF)
INVALID16 = {
 "hoval_leistung_soll_heizen_pct": {-1270}, "hoval_leistung_soll_ww_pct": {-1270},
 "hoval_leistung_soll_kuehlen_pct": {-1270}, "hoval_leistung_soll_aktiv_pct": {-1270},
 "hoval_fa_ruecklauf_c": {0},  # 0 = kein Wert (FA antwortet nach Netz-Ein nicht)
 # HomeVent ohne CO2-/VOC-Fuehler: der Regler liefert 255 (= kein Wert), nicht 255 %
 "hoval_kwl_co2_pct": {255}, "hoval_kwl_voc_abluft_pct": {255}, "hoval_kwl_voc_aussenluft_pct": {255},
}
# name -> (highreg, scale[, signed])
R32 = {
 "hoval_cop": (31667, 0.1),
 "hoval_energie_el_mwh": (25613, 0.001),
 "hoval_waerme_heizen_mwh": (27484, 0.001),
 "hoval_waerme_kuehlen_mwh": (27486, 0.001),
 "hoval_waerme_ww_mwh": (27488, 0.001),
 "hoval_schaltzyklen": (1518, 1),
 "hoval_betriebsstunden_gesamt_h": (1507, 1),      # dp2081 Betriebsstunden WEZ gesamt (Loop 06.09.2026)
 # --- fg=60/fn=7 Hydraulik + Laufzeitzaehler (Backlog #8, 02.09.2026) ---
 "hoval_betriebsstunden_heizen_h": (31711, 0.1),   # dp1033, Skala 0,1 h
 "hoval_betriebsstunden_kuehlen_h": (31713, 0.1),  # dp1034 (Hovals Name an 31663 ist falsch)
 "hoval_betriebsstunden_ww_h": (31715, 0.1),       # dp1035
 "hoval_wp_vorlauf_c": (31892, 0.1, True),         # dp257 WP-Vorlauf (S32)
 "hoval_wp_ruecklauf_c": (31894, 0.1, True),       # dp258 WP-Ruecklauf (S32)
 "hoval_wp_pumpe_pct": (27495, 1),                 # dp271 Drehzahl WP-Umwaelzpumpe, 0xFFFFFFFF = aus -> 0
 "hoval_volumenstrom_lmin": (31707, 0.1),          # dp302 Volumenstrom gemittelt
 # --- KWL-Zaehler (Loop 06.09.2026): high/low-Paare, Restlaufzeit ist S32 (kann negativ = ueberfaellig werden)
 "hoval_kwl_wartung_rest_wochen": (28937, 1, True),    # dp21058 Restlaufzeit Wartungszaehler
 "hoval_kwl_wartung_intervall_wochen": (28935, 1),     # dp20037 Wartungsintervall
 "hoval_kwl_reinigung_intervall_wochen": (28945, 1),   # dp41613 Reinigungsintervall Vorfilter
}
# --- Hinweis zur Schreibweise "pCO xxxx": das ist NUR der Name des Adressraums im Kaelteregler
#     (vierstellige Seiten-/Offset-Notation). Der Kaelteregler der UltraSource B ist KEIN CAREL pCO,
#     sondern ein HAICO 31.4-S auf NXP LPC1788; nur das EEV-Modul ist ein CAREL EVD mini.
# --- Kaeltekreis fg=60/fn=7 (Backlog R7, 04.09.2026): 16-bit-Einzelwort in der Bridge, gegen pCO-DB 0106/0107/0108/0202/0206 geeicht.
#     Zustandsabhaengig: antwortet der Regler nicht, liefert die Bridge fuer alle fuenf 0 -> Gruppe weglassen (kein 0-Wert publizieren).
KK16 = {
 "hoval_kk_lufteintritt_c": (31903, 0.1, True),    # dp262 Lufteintritt Verdampfer
 "hoval_kk_sauggas_c": (31905, 0.1, True),         # dp263 Sauggas vor Verdichter
 "hoval_kk_heissgas_c": (31907, 0.1, True),        # dp264 Heissgas/Verdichterfuehler
 "hoval_kk_ueberhitzung_k": (31913, 0.01, True),   # dp514 Ueberhitzung 0,01 K
 "hoval_kk_niederdruck_bar": (31915, 0.01, True),  # dp518 Niederdruck relativ 0,01 bar
 "hoval_kk_hochdruck_bar": (31917, 0.01, True),    # dp519 Hochdruck relativ 0,01 bar (pCO 0207, R7b)
 "hoval_kk_drehzahl_pct": (31921, 0.1, False),     # dp1282 Verdichter-Istdrehzahl 0,1 % (R7b, wahrscheinlich)
}
COUNTER32 = ("mwh", "zyklen", "betriebsstunden")
# Loop 06.09.2026: Zaehler duerfen nie zurueckspringen. Belegt im fulllog: 31711/31712 lieferte
# 30.07.-31.08. konstant 6553,7 h (= high 1 / low 1 = Bridge-Artefakt, kein Zaehlerstand) und
# faellt gelegentlich auf 0,0/0,1 -- das erzeugt in Grafana falsche rate()-Spitzen. Wir merken
# uns je Metrik den hoechsten je gesehenen Rohwert und geben nie einen kleineren aus.
# Abschaltbar mit {"counter_monoton": {"enabled": false}} in hoxpi-features.json
# (noetig z. B. nach einem echten Zaehler-Reset, etwa bei Verdichtertausch).
_CNT_MAX = {}
# Keep counter maxima across restarts (otherwise e.g. operating hours fall back to 0 when the
# controller answers 0 after a restart). Stored next to this script.
import os as _os_cm, json as _json_cm, time as _time_cm
_CNT_FILE = _os_cm.path.join(_os_cm.path.dirname(_os_cm.path.abspath(__file__)), "cnt_max.json")
_CNT_SAVE = [0.0]
_CNT_JUMP = {}
try:
    with open(_CNT_FILE) as _fcm:
        _CNT_MAX.update({k: int(v) for k, v in _json_cm.load(_fcm).items()})
except Exception:
    pass
HELP = {
 "hoval_hc1_status": "0=Aus 1..3=Heizen 9..11=Kuehlen 12=Stoerung 26=SmartGrid",
 "hoval_wp_detailstatus": "Register 18723 FA-Status = WEZ-Statuscode wie hoval_wez_status (0/1/2/4/16/17/51/98), seit 03.09.2026 Faktor 1",
 "hoval_wez_status": "0=Aus 1=Heizen 2=Kuehlen 4=Warmwasser 16=Wiedereinschaltsperre 17=Verriegelung(Stoerung) 51=Startvorbereitung 98=Startphase(W:61)",
 "hoval_fehlercode": "255=OK, 0=kein Wert (FA antwortet nicht, z. B. nach Netz-Ein), sonst gepackt: code+1 = Klasse*64+Nr (Klasse 1=W 2=B 3=E), Klartext in hoval_fehlercode_info",
 "hoval_fehlercode_info": "aktiver Hoval-Fehler als Label code=W/B/E:nn (nur wenn 1534 != 255)",
 "hoval_stoerungsflag": "Register 1540: 0=keine, 8=Blockierung/Verriegelung aktiv",
 "hoval_leistung_soll_aktiv_pct": "aktiver Leistungs-Sollwert (-100=keine Anforderung; -127=ungueltig wird unterdrueckt)",
 "hoval_wp_pumpe_pct": "Drehzahl WP-Umwaelzpumpe (0=aus)",
 "hoval_ruecklauf_c": "Ruecklauf 1535 (Kaeltekreisregler); liefert 1535 nach Netz-Ein 0, wird der WP-Ruecklauf 60-7-258 (31894/31895) ausgegeben",
 "hoval_fa_ruecklauf_c": "Ruecklauf 1535 roh (60-254-29), fehlt solange die FA nach Netz-Ein nicht antwortet",
 "hoval_kk_lufteintritt_c": "Kaeltekreis Lufteintritt Verdampfer 60-7-262 (pCO 0106); Gruppe fehlt, wenn der Regler die fn=7-Punkte nicht beantwortet",
 "hoval_kk_sauggas_c": "Kaeltekreis Sauggas vor Verdichter 60-7-263 (pCO 0107)",
 "hoval_kk_heissgas_c": "Kaeltekreis Heissgas/Verdichterfuehler 60-7-264 (pCO 0108)",
 "hoval_kk_ueberhitzung_k": "Kaeltekreis Ueberhitzung Sauggas 60-7-514 (pCO 0202), 0,01 K",
 "hoval_kk_niederdruck_bar": "Kaeltekreis Niederdruck relativ 60-7-518 (pCO 0206), 0,01 bar",
 "hoval_kk_hochdruck_bar": "Kaeltekreis Hochdruck relativ 60-7-519 (pCO 0207), 0,01 bar",
 "hoval_kk_drehzahl_pct": "Verdichter-Istdrehzahl 60-7-1282 in % (= Modulation der Ausseneinheit, 0 im Stillstand)",
 "hoval_kuehl_phase": "Kuehlen: 0 keine Anforderung, 1 angefordert + Kaeltekreisregler wartet (Ruecklauf < 19,0 C oder Vorlauf < 18,0 C), 2 Bedingung erfuellt (Ruecklauf >= 19,0 C und Vorlauf >= 18,0 C, pCO-Timer 15 min laeuft), 3 Kuehlen aktiv (WEZ-Status != 0)",
 "hoval_kuehl_wartet": "1 = Kuehlen angefordert, Verdichter steht noch (Phase 1 oder 2); kein Fehler, der Regler startet erst, wenn Ruecklauf >= 19,0 C und Vorlauf >= 18,0 C 15 min lang gelten (Firmware-Kuehlregel, HV022/HV014/HKA60)",
 "hoval_ww_status": "0=Aus 1=Laden 8=Laden reduziert 12=SmartGrid",
 "hoval_kwl_wartung_rest_wochen": "HomeVent: Restlaufzeit bis zur faelligen Wartung in Betriebswochen (Intervall hoval_kwl_wartung_intervall_wochen); < 2 = Wartung vorbereiten, negativ = ueberfaellig",
 "hoval_kwl_wartung_intervall_wochen": "HomeVent: eingestelltes Wartungsintervall in Betriebswochen (dp 20037)",
 "hoval_kwl_reinigung_intervall_wochen": "HomeVent: Intervall Vorfilter-Reinigung in Betriebswochen (dp 41613)",
 "hoval_kwl_wartung_konfig": "HomeVent: Wartungsmeldung aktiv (0=AUS, 1=EIN)",
 "hoval_kwl_betriebswahl": "HomeVent Betriebswahl Lueftung (dp 40650): 0=Standby 1=Woche1 2=Woche2 4=Konstant 5=Sparbetrieb",
 "hoval_kwl_modulation_pct": "HomeVent Ist-Lueftungsmodulation (dp 38606); Sollwerte: hoval_kwl_modulation_normal_pct (40651) / _eco_pct (40686)",
 "hoval_kwl_status_regelung": "HomeVent Status Lueftungsregelung (dp 39652)",
 "hoval_kwl_luftqualitaet_regelung": "HomeVent Luftqualitaetsregelung (dp 39600, 0=AUS)",
 "hoval_kwl_temp_aussenluft_c": "HomeVent Aussenlufttemperatur (fg 50 dp 0) - Fuehler im Geraet, nicht der Anlagenaussenfuehler AF1",
 "hoval_sg_status": "0=Normal 1=Vorzug 2=Gesperrt 3=Abnahmezwang",
 "hoval_arbeitszahl": "Gesamt-Arbeitszahl der WP seit Inbetriebnahme (Regler-dp 23008, U8 x0,1); Gegenprobe aus den Zaehlern: (waerme_heizen+_kuehlen+_ww)/energie_el",
 "hoval_betriebsstunden_gesamt_h": "Betriebsstunden Waermeerzeuger gesamt (dp 2081); liegt systematisch ueber der Summe Heizen+Kuehlen+WW - die Differenz (rund 1 %) ist Abtauung/Sonderbetrieb",
 "hoval_waerme_gesamt_mwh": "Summe der drei Waermezaehler heizen+kuehlen+ww (nur wenn alle drei gelesen wurden)",
 "hoval_arbeitszahl_gerechnet": "aus den Zaehlern gerechnete Arbeitszahl = waerme_gesamt / energie_el; unabhaengige Gegenprobe zu hoval_arbeitszahl",
 "hoval_takt_minuten_pro_start": "mittlere Verdichterlaufzeit je Start ueber die Lebensdauer = betriebsstunden_gesamt*60/schaltzyklen (kurzfristige Taktung zeigt Grafanas rate())",
 "hoxpi_cache_stale": "R8b: Registerwoerter, die nach dem Bridge-Neustart noch aus dem Warm-Cache stammen (vom CAN noch nicht bestaetigt); 0 = alles live",
 "hoxpi_cache_loaded": "R8b: beim Bridge-Start aus cache_last.json vorbelegte Registerwoerter",
 "hoxpi_can_registers_seen": "R8b: Register, die seit dem Bridge-Start mindestens einmal vom CAN dekodiert wurden",
 "hoxpi_bridge_uptime_seconds": "R8b: Laufzeit des Bridge-Prozesses",
    "hoxpi_reg_polled": "R86: Anzahl der Register, die die Bridge ueberhaupt pollt",
    "hoxpi_reg_never_count": "R86: Register, die gepollt werden, seit dem Bridge-Start aber NIE geantwortet haben",
    "hoxpi_reg_frozen_count": "R86: Register, die geantwortet haben und dann verstummt sind (Alter > 4x Sweep)",
}
_tid = [0]
_conn = {"sock": None}
_lock = threading.Lock()
def _sock():
    if _conn["sock"] is None:
        s = socket.create_connection(("127.0.0.1", 502), 3); s.settimeout(3)
        _conn["sock"] = s
    return _conn["sock"]
def _drop():
    try: _conn["sock"].close()
    except Exception: pass
    _conn["sock"] = None
KUEHL_START_RL, KUEHL_START_VL_MIN = 19.0, 18.0  # kw3: Soll 18,0 (HV022) + HV014 1,0; Vorlauf-Minimum
def rd(addr, words=1):
    # Persistente Modbus-Verbindung wiederverwenden (verhindert TIME_WAIT-Anhaeufung).
    # Bei Fehler Verbindung verwerfen und einmal neu versuchen.
    with _lock:
        _tid[0] = (_tid[0] + 1) & 0xFFFF
        for _ in range(2):
            try:
                s = _sock()
                s.sendall(struct.pack(">HHHBBHH", _tid[0], 0, 6, 1, 3, addr, words))
                r = s.recv(260)
                if not r or (r[7] & 0x80): return None
                return [struct.unpack(">H", r[9+2*i:11+2*i])[0] for i in range(words)]
            except Exception:
                _drop()
        return None

def metrics():
    out = []
    import json as _j
    _c32 = {}
    try: _mono = _j.load(open(HOXPI_HOME + "/hoxpi-features.json")).get("counter_monoton",{}).get("enabled",True)
    except Exception: _mono = True
    try: _copf = _j.load(open(HOXPI_HOME + "/hoxpi-features.json")).get("cop_filter",{}).get("enabled",True)
    except Exception: _copf = True
    # COP-Startfilter: dp 45 liefert in den ersten ~25 s eines Laufs Unsinn (Pel ~0) -> COP = 0, solange Pel < 0,5 kW
    _pel = rd(25611)
    _cop_ok = (not _copf) or (bool(_pel) and _pel[0] not in (0x8000, 0xFFFF) and _pel[0] >= 50)
    for name, (reg, sc, sg) in R16.items():
        w = rd(reg)
        if not w: continue
        v = w[0]
        if v in (0x8000, 0xFFFF): continue
        if name == "hoval_ruecklauf_c" and v == 0:  # 1535 nach Netz-Ein stumm (0 = kein Wert) -> WP-Ruecklauf 60-7-258 (S32)
            w2 = rd(31894, 2)
            if not w2 or len(w2) < 2: continue
            v = (w2[0] << 16) | w2[1]
            if v in (0xFFFFFFFF, 0x80000000): continue
            if v > 0x7FFFFFFF: v -= 0x100000000
            if not -500 <= v <= 1500: continue
        if sg and v > 32767: v -= 65536
        if v in INVALID16.get(name, ()): continue
        if _copf and name in ("hoval_fa_cop",) and not (0 <= v*sc <= 20): continue  # COP-Plausibilitaet
        if name == "hoval_fa_cop" and not _cop_ok: v = 0  # COP-Startfilter
        if name in HELP: out.append(f"# HELP {name} {HELP[name]}")
        out.append(f"# TYPE {name} gauge")
        out.append(f"{name} {round(v*sc, 3)}")
        if name == "hoval_fehlercode" and v not in (0, 255):  # 0 = kein Wert (FA antwortet nicht, z. B. nach Netz-Ein)
            # gepackter Hoval-Code: code+1 = Klasse*64 + Nr  (W/B/E = Warnung/Blockierung/Verriegelung)
            c = int(v) + 1
            out.append(f"# HELP hoval_fehlercode_info {HELP['hoval_fehlercode_info']}")
            out.append("# TYPE hoval_fehlercode_info gauge")
            out.append('hoval_fehlercode_info{code="%s:%02d"} 1' % ("IWBE"[(c >> 6) & 3], c & 63))
    # Backlog 15c: Kuehl-Phase (Wartezustand des Kaeltekreisreglers, Kriterium wie Dashboard #15b)
    #   0 keine Kuehlanforderung | 1 angefordert, wartet | 2 RL >= 19,0 und VL >= 18,0 (pCO-Timer 15 min) | 3 Kuehlen aktiv
    try:
        _hk, _uka, _wez, _vl = rd(1501), rd(19870), rd(1539), rd(1525)
        _ph = None
        if _hk and _uka and _wez:
            if _hk[0] != 22: _ph = 0
            elif _wez[0] != 0 or (_pel and _pel[0] not in (0x8000, 0xFFFF) and _pel[0] >= 50): _ph = 3  # F1: 1539 stumm -> Pel
            elif _uka[0] != 1: _ph = 0
            elif _vl and _vl[0] not in (0x8000, 0xFFFF):
                _v = (_vl[0] - 65536 if _vl[0] > 32767 else _vl[0]) / 10.0
                # kw3 06.09.: pCO-Kuehlregel = Ruecklauf (1535, Fallback 31894/31895) >= 19,0 UND Vorlauf >= 18,0 fuer 15 min
                _r = rd(1535); _rv = None
                if _r and _r[0] not in (0, 0x8000, 0xFFFF): _rv = (_r[0] - 65536 if _r[0] > 32767 else _r[0]) / 10.0
                else:
                    _w2 = rd(31894, 2)
                    if _w2 and len(_w2) >= 2:
                        _x = (_w2[0] << 16) | _w2[1]
                        if _x not in (0xFFFFFFFF, 0x80000000):
                            if _x > 0x7FFFFFFF: _x -= 0x100000000
                            if -500 <= _x <= 1500: _rv = _x / 10.0
                _ph = 2 if (_rv is not None and _rv >= KUEHL_START_RL and _v >= KUEHL_START_VL_MIN) else 1
        if _ph is not None:
            out.append(f"# HELP hoval_kuehl_phase {HELP['hoval_kuehl_phase']}")
            out.append("# TYPE hoval_kuehl_phase gauge")
            out.append(f"hoval_kuehl_phase {_ph}")
            out.append(f"# HELP hoval_kuehl_wartet {HELP['hoval_kuehl_wartet']}")
            out.append("# TYPE hoval_kuehl_wartet gauge")
            out.append(f"hoval_kuehl_wartet {1 if _ph in (1, 2) else 0}")
    except Exception:
        pass
    # Kaeltekreis-Gruppe (R7): nur ausgeben, wenn mindestens ein Punkt antwortet (alle 0 = Regler stumm)
    _kk = {}
    for name, (reg, sc, sg) in KK16.items():
        w = rd(reg)
        _kk[name] = None if (not w or w[0] in (0x8000, 0xFFFF)) else w[0]
    if any(v not in (None, 0) for v in _kk.values()):
        for name, (reg, sc, sg) in KK16.items():
            v = _kk[name]
            if v is None: continue
            if sg and v > 32767: v -= 65536
            if name in HELP: out.append(f"# HELP {name} {HELP[name]}")
            out.append(f"# TYPE {name} gauge")
            out.append(f"{name} {round(v*sc, 3)}")
    for name, spec in R32.items():
        reg, sc = spec[0], spec[1]; sg = len(spec) > 2 and spec[2]
        w = rd(reg, 2)
        if name == "hoval_cop" and (not w or len(w) < 2 or w[0] in (0x8000, 0xFFFF) or ((w[0] << 16) | w[1]) == 0):
            # F3 04.09.: 31667 antwortet nach Netz-Ein nicht mehr (0) -> FA-COP dp 45 (27490, U8, 0,1) wie MCP/MQTT
            _fa = rd(27490)
            w = [0, _fa[0]] if (_fa and _fa[0] not in (0x8000, 0xFFFF) and _fa[0] <= 200) else [0, 0]  # sonst 0 statt Luecke
        if not w or len(w) < 2: continue
        v = (w[0] << 16) | w[1]
        if v == 0xFFFFFFFF:
            if name == "hoval_wp_pumpe_pct": v = 0
            else: continue
        if v == 0x80000000: continue
        if sg and v > 0x7FFFFFFF: v -= 0x100000000
        if _copf and name == "hoval_cop" and not (0 <= v*sc <= 20): continue  # COP-Plausibilitaet
        if name == "hoval_cop" and not _cop_ok: v = 0  # COP-Startfilter
        typ = "counter" if any(k in name for k in COUNTER32) else "gauge"
        if typ == "counter" and _mono:
            _prev = _CNT_MAX.get(name)
            # Placeholder low word 0xFFFF or a jump > 1000 raw per poll is a read error, not a counter
            # step; without this the monotonic clamp would keep a single bad read forever.
            # A real jump (e.g. after the exporter was down for days) is accepted once it is read
            # 3 times in a row.
            _bad = (v & 0xFFFF) == 0xFFFF
            if not _bad and _prev and v - _prev > 1000:
                _CNT_JUMP[name] = _CNT_JUMP.get(name, 0) + 1
                _bad = _CNT_JUMP[name] < 3
            else:
                _CNT_JUMP.pop(name, None)
            if _bad:
                if not _prev: continue
                v = _prev
            if v <= 0 and _prev:            # 0 = kein Wert, nie als Zaehlerstand ausgeben
                v = _prev
            elif _prev is not None and v < _prev:
                v = _prev                   # Rueckfall (Bridge-Artefakt) unterdruecken
            else:
                _CNT_MAX[name] = v
                if _time_cm.time() - _CNT_SAVE[0] > 300:
                    _CNT_SAVE[0] = _time_cm.time()
                    try:
                        with open(_CNT_FILE + ".tmp", "w") as _fcm2:
                            _json_cm.dump(_CNT_MAX, _fcm2)
                        _os_cm.replace(_CNT_FILE + ".tmp", _CNT_FILE)
                    except Exception:
                        pass
            _c32[name] = v * sc
        if name in HELP: out.append(f"# HELP {name} {HELP[name]}")
        out.append(f"# TYPE {name} {typ}")
        out.append(f"{name} {round(v*sc, 4)}")
    # Loop 06.09.2026 (Feld 5): abgeleitete Kennzahlen aus den Zaehlern
    try:
        _wg = [_c32.get(k) for k in ("hoval_waerme_heizen_mwh", "hoval_waerme_kuehlen_mwh", "hoval_waerme_ww_mwh")]
        _el = _c32.get("hoval_energie_el_mwh")
        _bh = _c32.get("hoval_betriebsstunden_gesamt_h")
        _zy = _c32.get("hoval_schaltzyklen")
        _abl = {}
        if all(x is not None for x in _wg):
            _abl["hoval_waerme_gesamt_mwh"] = round(sum(_wg), 3)
            if _el and _el > 0:
                _abl["hoval_arbeitszahl_gerechnet"] = round(sum(_wg) / _el, 3)
        if _bh and _zy and _zy > 0:
            _abl["hoval_takt_minuten_pro_start"] = round(_bh * 60.0 / _zy, 1)
        for _m, _v in _abl.items():
            if _m in HELP: out.append(f"# HELP {_m} {HELP[_m]}")
            out.append(f"# TYPE {_m} gauge")
            out.append(f"{_m} {_v}")
    except Exception:
        pass
    # R8b (05.09.2026): Warm-Cache-Zustand der Bridge aus bridge_state.json (alle 15 s geschrieben)
    try:
        import os as _o, time as _t
        _sf = HOXPI_HOME + "/hoval-bridge/bridge_state.json"
        if _o.path.exists(_sf) and _t.time() - _o.path.getmtime(_sf) < 180:
            _st = _j.load(open(_sf))
            _vals = {"hoxpi_cache_stale": _st.get("stale"), "hoxpi_cache_loaded": _st.get("cache_loaded"),
                     "hoxpi_can_registers_seen": _st.get("seen_can"),
                     "hoxpi_reg_polled": _st.get("polled"),
                     "hoxpi_reg_never_count": _st.get("never"),
                     "hoxpi_reg_frozen_count": _st.get("frozen"),
                     "hoxpi_bridge_uptime_seconds": (int(_t.time() - float(_st["start"])) if "start" in _st else None)}
            for _m, _v in _vals.items():
                if _v is None: continue
                out.append(f"# HELP {_m} {HELP.get(_m, _m)}")
                out.append(f"# TYPE {_m} gauge")
                out.append(f"{_m} {int(_v)}")
            # --- R86 (12.09.2026, Top-10 Punkt 4): Freshness je einzelnem Register ---
            _age = _st.get("reg_age_s") or {}
            if _age:
                out.append("# HELP hoxpi_reg_age_seconds R86: Sekunden seit der letzten CAN-Bestaetigung dieses Registers")
                out.append("# TYPE hoxpi_reg_age_seconds gauge")
                for _r, _a in sorted(_age.items(), key=lambda _x: int(_x[0])):
                    out.append('hoxpi_reg_age_seconds{reg="%s"} %s' % (_r, _a))
            _nv = _st.get("never_regs") or []
            out.append("# HELP hoxpi_reg_never R86: 1 = wird gepollt, hat seit dem Bridge-Start NIE geantwortet")
            out.append("# TYPE hoxpi_reg_never gauge")
            for _r in sorted(_nv, key=int):
                out.append('hoxpi_reg_never{reg="%s"} 1' % _r)
            _dg = _st.get("display_gated_regs") or []
            out.append("# HELP hoxpi_reg_display_gated 1 = nie beantwortet, Datenpunkt liefert der Regler erst nach Display-Abfrage (Issue #1), kein Polling-Fehler")
            out.append("# TYPE hoxpi_reg_display_gated gauge")
            for _r in sorted(_dg, key=int):
                out.append('hoxpi_reg_display_gated{reg="%s"} 1' % _r)
            _fz = _st.get("frozen_regs") or []
            out.append("# HELP hoxpi_reg_frozen R86: 1 = hat geantwortet und ist dann verstummt (Alter > 4x Sweep)")
            out.append("# TYPE hoxpi_reg_frozen gauge")
            for _r in sorted(_fz, key=int):
                out.append('hoxpi_reg_frozen{reg="%s"} 1' % _r)
            _sw = _st.get("sweep_s") or {}
            if _sw:
                out.append("# HELP hoxpi_bridge_sweep_seconds R86: GEMESSENE Dauer eines Polldurchlaufs je Bahn")
                out.append("# TYPE hoxpi_bridge_sweep_seconds gauge")
                for _lane in sorted(_sw):
                    out.append('hoxpi_bridge_sweep_seconds{lane="%s"} %s' % (_lane, _sw[_lane]))
            if _st.get("frozen_threshold_s") is not None:
                out.append("# HELP hoxpi_reg_frozen_threshold_seconds R86: Altersschwelle, ab der ein Register frozen heisst")
                out.append("# TYPE hoxpi_reg_frozen_threshold_seconds gauge")
                out.append("hoxpi_reg_frozen_threshold_seconds %s" % _st["frozen_threshold_s"])
    except Exception:
        pass
    return "\n".join(out) + "\n"

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path != "/metrics":
            self.send_response(404); self.end_headers(); return
        data = metrics().encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers(); self.wfile.write(data)

class Srv(socketserver.ThreadingTCPServer):
    allow_reuse_address = True; daemon_threads = True

with Srv(("", 9101), H) as s:
    s.serve_forever()
