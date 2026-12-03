# ANALYSE Abtaukosten 19.11.–03.12.2026 (Karte Nr. 7, Regel Z5)

Stand: 03.12.2026 ~21:00 CET · Claude (Subagent) · nur lesend, an der Anlage nichts verändert.
Vorarbeiten (nicht wiederholt, nur vertieft): `C:\Users\user\Claude\Projects\Heizung\HoxPi-Doku\ARGON_K8_Abtaukosten_20261128.md` (MD-390, 11.–27.11.), `C:\Users\user\Claude\Projects\Heizung\HoxPi-Doku\ARGON_K7_Abtaukosten_20261202.md` (MD-410, 20.11.–02.12.).

## Ergebnis

- **68 Abtauungen** vom 19.11. 00:00 bis 03.12. 20:56 (Prometheus 1-min, `1539 = 8`); davon **64 an den 14 vollen Tagen 19.11.–02.12.** = **4,6 je Tag** im Mittel. Volllogger 5-min sieht 64 statt 68 (4 kurze Abtauungen von 2–5 min fallen zwischen zwei 5-min-Zeilen) [sicher].
- **Kosten je Abtauung (Mittel, n = 68): 0,23 kWh el direkt + 1,62 kWh th entzogen.** Die entzogene Wärme muss die WP mit der gemessenen Heiz-Arbeitszahl 3,83 wieder nachliefern = **0,42 kWh el Nachheizstrom**. **Summe ≈ 0,66 kWh el je Abtauung** [direkt: sicher; Entzug: wahrscheinlich; Summe: wahrscheinlich].
  - Faustregel: **der Direktstrom ist nur ein Drittel der Kosten**; zwei Drittel stecken im Nachheizen der entzogenen Wärme.
- **Anteil am Heizstrom (14 volle Tage): direkt 4,8 %, gesamt 13,4 %** (41,4 kWh el von 308,6 kWh Heizstrom; Anteil am gesamten WP-Strom inkl. WW: 9,0 %) [wahrscheinlich].
- **Nach Tages-Außentemperatur (Tagesmittel 1477):**

| Band | Tage | Abt./Tag | kWh el/Tag direkt | kWh el/Tag gesamt | Anteil gesamt am Heizstrom | Sicherheit |
|---|---:|---:|---:|---:|---:|---|
| < −5 °C | 0 | – | – | – | – | kein Tag im Zeitraum (nur 1 Abtauung bei −5,1 °C) |
| −5..0 °C | 7 | **6,0** | 1,40 | **3,9** | **15,6 %** | wahrscheinlich |
| 0..+3 °C | 4 | 3,8 | 0,85 | 2,4 | 11,4 % | wahrscheinlich (n = 4) |
| > +3 °C | 3 | 2,3 | 0,53 | 1,5 | 9,0 % | Vermutung (n = 3) |

- **Weitere Kennzahlen (n = 68, Median):** Dauer 6 min (2–12), WP-VL-Einbruch −12,6 K, Zeit bis WP-VL wieder ≥ Vorniveau −0,5 K **21 min** (59 von 68 auswertbar), Verdichterlaufzeit seit letzter Abtauung **169 min** (40–479), Kalenderzeit 261 min [sicher].
- **VL-Einbruch ist kein Kostenmaß:** Abtauungen kurz nach WW-Ladung (n = 20) zeigen −27 K VL-Einbruch, entziehen aber praktisch gleich viel Wärme (Median 1,69 kWh th) wie aus dem Heizbetrieb (n = 48: −12,3 K, 1,57 kWh th). Der große Sprung kommt nur vom heißen Ausgangswert [sicher].
- **Selbst nachgerechnet (Abtauung Nr. 60, 02.12.2026 09:47–09:58 CET, −4,6 °C):** 12 Minutenwerte `hoval_p_el_kw` 0,97+0,76+0,85+1,60+1,55+1,58+1,69+2,44+3,06+3,64+3,82+0 = 21,96 kW·min / 60 = **0,366 kWh el** = Skriptwert. Entzug Σ Volumenstrom × (RL−VL) = 2.296,6 l·K × 4,186/3600 = **2,67 kWh th** = Skriptwert. Volllogger `/home/<user>/hoxpi_fulllog/2026-12-02.csv` zeigt `1539 = 8` um 09:50:02 und 09:55:01, `16` um 10:00:02 [sicher].

## Methode

- **Daten (nur lesend):** Prometheus am Pi, 1-min-Raster, 19.11.2026 00:00 – 03.12.2026 20:56 CET, geholt mit `C:\Users\user\Claude\Projects\Heizung\HoxPi-Doku\_tmp_md\cc_abtaukosten_holen_20261203.py` (curl auf `localhost:9090` über `hoxpi_ssh.py`). Reihen: `hoval_wez_status` (1539), `hoval_p_el_kw` (25611), `hoval_wp_vorlauf_c` (1525), `hoval_wp_ruecklauf_c`, `hoval_aussentemp_c` (1477), `hoval_ww_status` (1504), `hoval_volumenstrom_lmin`. Rohkopien: `C:\Users\user\Claude\Projects\Heizung\HoxPi-Doku\_tmp_md\abtk1203\*.json`.
- **Gegenprobe:** Volllogger `/home/<user>/hoxpi_fulllog/2026-11-19.csv.gz` … `2026-12-03.csv` (Kopien unter `C:\Users\user\Claude\Projects\Heizung\HoxPi-Doku\_tmp_md\abtk1203\fl\`), Skript `cc_abtaukosten_fl_20261203.py`: Tagesstrom aus 25611 (×0,01 kW, 5 min) weicht je Tag 0,1–3 % von Prometheus ab; Abtau-Episoden 64 statt 68 (fehlend: 25.11. 14:56, 28.11. 14:28, 30.11. 20:57, 02.12. 14:54 – alle 2–5 min kurz) [sicher].
- **Hinweis Werkzeug:** `ww_hires.csv` enthält 1539 nicht (siehe MD-390); `cc_abtau.py` (`/home/<user>/cc_tmp_skripte/cc_abtau.py`) nutzt `verdichter_catch/runs` und prüft Firmware-Regeln (V1a/V1b/V25) – für Kosten nicht nötig, daher nicht neu laufen lassen.
- **Abtauung** = zusammenhängende Minuten mit `1539 = 8`. Rechnung in `C:\Users\user\Claude\Projects\Heizung\HoxPi-Doku\_tmp_md\cc_abtaukosten_rechnen_20261203.py`, Summen in `cc_abtaukosten_summe_20261203.py`.
  - **kWh el direkt** = Σ P_el / 60 über die Minuten mit `1539 = 8`.
  - **kWh th entzogen** = Σ Volumenstrom [l/min] × (WP-RL − WP-VL) × 4,186/3600 über [Beginn, Ende + 5 min], nur Minuten mit RL > VL (Kreislaufumkehr + Auskühlen des kalten Wärmetauschers danach).
  - **Nachheizstrom** = entzogene Wärme / Heiz-Arbeitszahl. Die Heiz-AZ 3,83 ist aus denselben Fühlern gerechnet (alle Minuten `1539 = 1`, WW aus, P_el > 0,3 kW: 1.202,7 kWh th / 313,8 kWh el). Dadurch kürzt sich ein Kalibrierfehler des Volumenstroms heraus: Nachheizstrom = Entzug × (Heizstrom/Heizwärme).
  - **kWh el gesamt¹** = direkt + Nachheizstrom.
  - **VL-Einbruch** = Max WP-VL in den 5 min vor Beginn − Min WP-VL bis Ende + 10 min. **Erholung** = Minuten ab Abtauende, bis WP-VL ≥ Vorniveau − 0,5 K (Suchfenster 90 min; „–“ = nicht erreicht, meist weil das Vorniveau ein WW-Wert war).
  - **Laufzeit seit letzter Abtauung** = Minuten mit P_el > 0,3 kW zwischen Ende der vorigen und Beginn dieser Abtauung. **min seit Start** = ununterbrochene Verdichterminuten vor Beginn (Pausen ≤ 3 min überbrückt).
  - **Heizstrom²** = gesamter WP-Strom ohne die Minuten mit WW-Ladung (`1504 = 1`); Abtauminuten zählen immer zum Heizstrom.
  - **Band** nach Tagesmittel 1477; die 14 vollen Tage (19.11.–02.12.) gehen in die Bandwerte, der 03.12. ist nur in der Tabelle.
- **Band nach Minutenwert der Außentemperatur (Ergänzung, alle 68):** −5..0 °C: 35 Abt. in 167,8 h (5,0 je 24 h, 0,29 je Verdichterstunde); 0..+3 °C: 25 in 108,0 h (5,6 je 24 h, **0,40 je Verdichterstunde**); > +3 °C: 7 in 71,1 h (2,4 je 24 h, 0,20 je Verdichterstunde); < −5 °C: 1 in 5,9 h [sicher als Zählung; Deutung siehe Offen].

## Tabelle

### Je Tag

| Tag | Ø Außen °C | Band | n Abt. | kWh el direkt | kWh th entzogen | kWh el gesamt¹ | Heizstrom kWh² | WP-Strom gesamt kWh | Anteil gesamt am Heizstrom |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 2026-11-19 | 3,9 | > +3 | 2 | 0,45 | 3,2 | 1,30 | 16,5 | 24,6 | 7,9 % |
| 2026-11-20 | 4,2 | > +3 | 2 | 0,44 | 3,0 | 1,23 | 17,4 | 24,5 | 7,1 % |
| 2026-11-21 | 4,1 | > +3 | 3 | 0,70 | 4,7 | 1,94 | 15,6 | 27,2 | 12,4 % |
| 2026-11-22 | 2,5 | 0..+3 | 4 | 1,00 | 7,1 | 2,84 | 17,7 | 27,4 | 16,0 % |
| 2026-11-23 | 1,3 | 0..+3 | 4 | 0,88 | 6,2 | 2,48 | 22,3 | 30,2 | 11,1 % |
| 2026-11-24 | -0,3 | −5..0 | 7 | 1,57 | 10,3 | 4,26 | 24,0 | 35,5 | 17,7 % |
| 2026-11-25 | 0,8 | 0..+3 | 3 | 0,58 | 3,5 | 1,49 | 20,1 | 28,8 | 7,4 % |
| 2026-11-26 | 0,1 | 0..+3 | 4 | 0,93 | 6,6 | 2,66 | 23,3 | 35,0 | 11,4 % |
| 2026-11-27 | -0,8 | −5..0 | 5 | 1,13 | 7,3 | 3,03 | 22,3 | 31,1 | 13,6 % |
| 2026-11-28 | -2,9 | −5..0 | 7 | 1,63 | 11,2 | 4,54 | 28,8 | 46,9 | 15,8 % |
| 2026-11-29 | -2,6 | −5..0 | 5 | 1,18 | 8,7 | 3,45 | 24,2 | 40,3 | 14,3 % |
| 2026-11-30 | -0,5 | −5..0 | 7 | 1,53 | 10,8 | 4,35 | 23,0 | 34,2 | 18,9 % |
| 2026-12-01 | -1,1 | −5..0 | 5 | 1,24 | 9,0 | 3,60 | 25,5 | 34,3 | 14,1 % |
| 2026-12-02 | -2,9 | −5..0 | 6 | 1,49 | 10,3 | 4,17 | 27,8 | 39,1 | 15,0 % |
| 2026-12-03 (bis 20:56) | -2,4 | −5..0 | 4 | 1,18 | 8,2 | 3,33 | 23,2 | 35,0 | 14,3 % |

Summe 14 volle Tage (19.11.–02.12.): 64 Abtauungen, 14,75 kWh el direkt, 102,0 kWh th entzogen → 26,6 kWh el Nachheizen, **41,4 kWh el gesamt (2,95 kWh/Tag)**, Heizstrom 308,6 kWh, WP-Strom gesamt 459,0 kWh. Quelle: Prometheus 1-min, `tage.json` [direkt sicher, gesamt wahrscheinlich].

¹ direkt + entzogene Wärme / 3,83. ² WP-Strom ohne WW-Lademinuten.

### Je Abtauung (Prometheus 1-min, Zeiten CET)

| Nr | Beginn (CET) | Dauer min | Außen °C | kWh el direkt | kWh th entzogen | kWh el gesamt¹ | WP-VL vor→min (K) | Erholung min | Verdichter-min seit letzter Abt. (Kalender-min) | min seit Start | WW ±30 min |
|---:|---|---:|---:|---:|---:|---:|---|---:|---|---:|:-:|
| 1 | 2026-11-19 07:57 | 6 | 3,5 | 0,204 | 1,51 | 0,60 | 34,5→23,0 (-11,5) | 18 | – (–) | 6 | ja |
| 2 | 2026-11-19 21:37 | 6 | 2,8 | 0,246 | 1,74 | 0,70 | 35,5→23,0 (-12,5) | 18 | 404 (815) | 6 |  |
| 3 | 2026-11-20 07:07 | 5 | 3,4 | 0,206 | 1,80 | 0,68 | 56,4→28,1 (-28,3) | – | 306 (565) | 78 | ja |
| 4 | 2026-11-20 14:24 | 5 | 6,8 | 0,229 | 1,25 | 0,55 | 35,0→23,3 (-11,7) | 22 | 198 (433) | 12 |  |
| 5 | 2026-11-21 04:20 | 7 | 4,1 | 0,258 | 1,84 | 0,74 | 36,1→23,7 (-12,4) | 24 | 330 (832) | 9 |  |
| 6 | 2026-11-21 18:51 | 5 | 3,8 | 0,217 | 1,35 | 0,57 | 33,3→21,8 (-11,5) | 19 | 479 (865) | 7 |  |
| 7 | 2026-11-21 21:30 | 6 | 2,4 | 0,227 | 1,53 | 0,63 | 49,2→23,9 (-25,3) | 13 | 84 (155) | 18 | ja |
| 8 | 2026-11-22 07:16 | 8 | 1,9 | 0,277 | 2,14 | 0,84 | 38,3→24,1 (-14,2) | 35 | 320 (581) | 28 |  |
| 9 | 2026-11-22 11:05 | 7 | 2,6 | 0,252 | 1,76 | 0,71 | 55,2→23,5 (-31,7) | – | 143 (222) | 46 | ja |
| 10 | 2026-11-22 17:16 | 5 | 3,2 | 0,202 | 1,44 | 0,58 | 33,5→21,5 (-12,0) | 19 | 170 (365) | 7 |  |
| 11 | 2026-11-22 22:38 | 7 | 2,2 | 0,264 | 1,72 | 0,71 | 41,6→22,6 (-19,0) | 13 | 91 (318) | 10 | ja |
| 12 | 2026-11-23 04:50 | 8 | 1,6 | 0,248 | 1,82 | 0,72 | 40,6→26,1 (-14,5) | 55 | 301 (366) | 79 |  |
| 13 | 2026-11-23 06:31 | 6 | 1,2 | 0,198 | 1,50 | 0,59 | 40,9→27,4 (-13,5) | 29 | 87 (94) | 87 |  |
| 14 | 2026-11-23 14:15 | 6 | 2,7 | 0,185 | 1,39 | 0,55 | 34,3→22,9 (-11,4) | 26 | 255 (459) | 11 |  |
| 15 | 2026-11-23 17:55 | 6 | 0,9 | 0,246 | 1,45 | 0,62 | 34,2→22,8 (-11,4) | 6 | 112 (215) | 7 |  |
| 16 | 2026-11-24 01:15 | 6 | -0,8 | 0,229 | 1,59 | 0,65 | 34,6→22,3 (-12,3) | 20 | 170 (435) | 6 |  |
| 17 | 2026-11-24 02:57 | 6 | -0,9 | 0,215 | 1,37 | 0,57 | 39,6→26,8 (-12,8) | – | 90 (97) | 90 |  |
| 18 | 2026-11-24 08:17 | 8 | -0,6 | 0,277 | 1,91 | 0,78 | 35,3→22,5 (-12,8) | 22 | 275 (315) | 7 |  |
| 19 | 2026-11-24 10:36 | 7 | -0,4 | 0,232 | 1,65 | 0,66 | 40,1→26,2 (-13,9) | 47 | 125 (132) | 125 |  |
| 20 | 2026-11-24 16:21 | 5 | 0,9 | 0,217 | 1,09 | 0,50 | 33,5→23,5 (-10,0) | 16 | 114 (339) | 8 |  |
| 21 | 2026-11-24 19:09 | 5 | -0,6 | 0,163 | 1,18 | 0,47 | 33,7→23,9 (-9,8) | 16 | 96 (164) | 5 |  |
| 22 | 2026-11-24 23:47 | 7 | -1,9 | 0,237 | 1,51 | 0,63 | 33,7→21,4 (-12,3) | 18 | 177 (274) | 7 |  |
| 23 | 2026-11-25 01:46 | 7 | -1,9 | 0,258 | 1,60 | 0,67 | 38,9→26,0 (-12,9) | 66 | 105 (113) | 105 |  |
| 24 | 2026-11-25 14:56 | 4 | 4,0 | 0,111 | 0,77 | 0,31 | 33,3→23,9 (-9,4) | 15 | 473 (784) | 8 |  |
| 25 | 2026-11-25 18:41 | 5 | 2,0 | 0,212 | 1,12 | 0,50 | 32,7→22,9 (-9,8) | 6 | 99 (222) | 7 |  |
| 26 | 2026-11-26 06:33 | 8 | 0,4 | 0,214 | 1,79 | 0,68 | 50,4→25,1 (-25,3) | 13 | 373 (708) | 60 | ja |
| 27 | 2026-11-26 11:16 | 8 | 0,0 | 0,244 | 1,72 | 0,69 | 37,1→23,9 (-13,2) | 48 | 212 (276) | 52 |  |
| 28 | 2026-11-26 15:44 | 7 | 0,2 | 0,237 | 1,63 | 0,66 | 33,8→22,2 (-11,6) | 27 | 165 (261) | 10 |  |
| 29 | 2026-11-26 17:39 | 6 | -0,2 | 0,234 | 1,51 | 0,63 | 45,6→25,6 (-20,0) | 16 | 80 (109) | 45 | ja |
| 30 | 2026-11-27 01:10 | 6 | -1,1 | 0,197 | 1,59 | 0,61 | 35,5→22,9 (-12,6) | 20 | 261 (446) | 7 |  |
| 31 | 2026-11-27 05:25 | 7 | -2,6 | 0,243 | 1,60 | 0,66 | 32,8→21,0 (-11,8) | 16 | 176 (250) | 8 |  |
| 32 | 2026-11-27 10:28 | 6 | -0,3 | 0,196 | 1,50 | 0,59 | 33,7→21,5 (-12,2) | 25 | 226 (297) | 9 |  |
| 33 | 2026-11-27 13:13 | 6 | 1,7 | 0,249 | 1,45 | 0,63 | 35,4→23,3 (-12,1) | 30 | 98 (160) | 26 |  |
| 34 | 2026-11-27 15:49 | 5 | 0,1 | 0,247 | 1,16 | 0,55 | 33,0→23,6 (-9,4) | 18 | 103 (151) | 6 |  |
| 35 | 2026-11-28 00:11 | 6 | -1,6 | 0,209 | 1,56 | 0,62 | 34,6→22,4 (-12,2) | 22 | 231 (498) | 10 |  |
| 36 | 2026-11-28 03:54 | 6 | -2,5 | 0,221 | 1,46 | 0,60 | 32,9→21,3 (-11,6) | 21 | 131 (218) | 6 |  |
| 37 | 2026-11-28 05:47 | 8 | -5,1 | 0,257 | 1,89 | 0,75 | 36,9→23,0 (-13,9) | 34 | 101 (108) | 101 |  |
| 38 | 2026-11-28 11:38 | 6 | -1,7 | 0,235 | 1,66 | 0,67 | 56,7→23,1 (-33,6) | – | 289 (344) | 108 | ja |
| 39 | 2026-11-28 14:28 | 3 | 0,0 | 0,098 | 0,77 | 0,30 | 39,2→30,2 (-9,0) | 35 | 131 (165) | 29 |  |
| 40 | 2026-11-28 19:47 | 9 | -2,9 | 0,383 | 2,65 | 1,07 | 55,3→22,4 (-32,9) | 17 | 247 (317) | 85 | ja |
| 41 | 2026-11-28 21:03 | 5 | -3,1 | 0,227 | 1,17 | 0,53 | 31,0→21,1 (-9,9) | 16 | 40 (68) | 9 |  |
| 42 | 2026-11-29 00:29 | 7 | -3,9 | 0,223 | 1,66 | 0,66 | 55,1→24,8 (-30,3) | – | 195 (202) | 195 | ja |
| 43 | 2026-11-29 10:28 | 11 | -3,3 | 0,390 | 2,68 | 1,09 | 34,5→20,6 (-13,9) | 19 | 459 (593) | 6 | ja |
| 44 | 2026-11-29 14:05 | 6 | 0,0 | 0,183 | 1,44 | 0,56 | 37,3→24,6 (-12,7) | 19 | 169 (207) | 10 |  |
| 45 | 2026-11-29 18:17 | 5 | -1,6 | 0,166 | 1,32 | 0,51 | 55,3→25,5 (-29,8) | – | 197 (247) | 68 | ja |
| 46 | 2026-11-29 23:45 | 6 | -2,3 | 0,221 | 1,61 | 0,64 | 33,7→22,1 (-11,6) | 20 | 131 (324) | 7 |  |
| 47 | 2026-11-30 05:03 | 8 | -2,0 | 0,291 | 1,90 | 0,79 | 33,7→21,2 (-12,5) | 23 | 208 (313) | 7 |  |
| 48 | 2026-11-30 08:26 | 7 | -1,3 | 0,268 | 1,73 | 0,72 | 34,4→22,2 (-12,2) | 28 | 168 (196) | 6 | ja |
| 49 | 2026-11-30 10:06 | 7 | -0,4 | 0,265 | 1,71 | 0,71 | 38,4→25,0 (-13,4) | 50 | 87 (94) | 87 |  |
| 50 | 2026-11-30 15:41 | 6 | 0,9 | 0,198 | 1,43 | 0,57 | 34,2→22,6 (-11,6) | 23 | 209 (329) | 11 |  |
| 51 | 2026-11-30 17:51 | 7 | 0,2 | 0,262 | 1,67 | 0,70 | 34,1→22,2 (-11,9) | 24 | 74 (125) | 13 |  |
| 52 | 2026-11-30 20:03 | 7 | 0,1 | 0,188 | 1,59 | 0,60 | 56,4→26,4 (-30,0) | 27 | 119 (126) | 119 | ja |
| 53 | 2026-11-30 20:57 | 2 | 0,2 | 0,061 | 0,76 | 0,26 | 58,0→29,9 (-28,1) | – | 41 (48) | 41 | ja |
| 54 | 2026-12-01 06:15 | 10 | -1,9 | 0,320 | 2,27 | 0,91 | 36,4→22,6 (-13,8) | 10 | 287 (557) | 36 |  |
| 55 | 2026-12-01 10:27 | 9 | -1,2 | 0,297 | 2,13 | 0,85 | 38,4→23,2 (-15,2) | 58 | 215 (243) | 133 |  |
| 56 | 2026-12-01 15:38 | 6 | 0,6 | 0,232 | 1,44 | 0,61 | 33,0→22,0 (-11,0) | 18 | 169 (303) | 6 |  |
| 57 | 2026-12-01 17:10 | 6 | -0,4 | 0,146 | 1,35 | 0,50 | 38,0→25,5 (-12,5) | 54 | 80 (87) | 80 |  |
| 58 | 2026-12-01 20:16 | 7 | -1,4 | 0,249 | 1,84 | 0,73 | 34,0→21,2 (-12,8) | 20 | 125 (181) | 8 | ja |
| 59 | 2026-12-02 01:18 | 9 | -2,8 | 0,306 | 2,18 | 0,87 | 37,9→22,9 (-15,0) | 48 | 137 (296) | 44 |  |
| 60 | 2026-12-02 09:47 | 12 | -4,6 | 0,366 | 2,67 | 1,06 | 38,4→22,4 (-16,0) | 75 | 414 (501) | 156 |  |
| 61 | 2026-12-02 13:06 | 6 | -0,6 | 0,193 | 1,41 | 0,56 | 36,5→24,2 (-12,3) | 28 | 128 (188) | 27 |  |
| 62 | 2026-12-02 14:54 | 2 | 0,3 | 0,044 | 0,43 | 0,15 | 57,2→31,2 (-26,0) | – | 96 (103) | 96 | ja |
| 63 | 2026-12-02 20:08 | 8 | -2,6 | 0,302 | 2,00 | 0,82 | 55,2→24,7 (-30,5) | 18 | 211 (313) | 62 | ja |
| 64 | 2026-12-02 21:30 | 7 | -2,6 | 0,278 | 1,58 | 0,69 | 32,2→21,4 (-10,8) | 16 | 47 (75) | 7 | ja |
| 65 | 2026-12-03 01:45 | 9 | -3,5 | 0,281 | 2,04 | 0,81 | 40,9→25,9 (-15,0) | – | 218 (249) | 174 |  |
| 66 | 2026-12-03 07:22 | 11 | -4,3 | 0,410 | 2,62 | 1,09 | 34,5→19,6 (-14,9) | 23 | 241 (329) | 8 |  |
| 67 | 2026-12-03 15:17 | 5 | 0,9 | 0,223 | 1,72 | 0,67 | 56,2→24,8 (-31,4) | 18 | 311 (465) | 62 | ja |
| 68 | 2026-12-03 19:07 | 7 | -2,2 | 0,264 | 1,85 | 0,75 | 34,4→22,0 (-12,4) | 24 | 152 (226) | 10 |  |

## Was bringt uns das

- **KPI_Wirkungsgrad / Karte Nr. 7 (Ziel a „Kosten je Tag nach Wetter auf ±20 %“):** Als Posten gilt ab jetzt **0,66 kWh el je Abtauung** bzw. **≈ 3,9 kWh el/Tag bei Tagesmittel −5..0 °C, ≈ 2,4 bei 0..+3 °C, ≈ 1,5 bei > +3 °C**. Die bisher genannten 5,1 % (MD-410, nur Direktstrom) unterschätzen die Abtaukosten um den Faktor ~2,8. Die MD-390-Schätzung (0,71 kWh mit AZ 3,1) wird bestätigt, mit gemessener AZ etwas niedriger.
- **Vergleich mit anderen Hebeln (Rechnung, wahrscheinlich):** Eine vermiedene Abtauung (0,66 kWh) wiegt so viel wie ~2,5 K weniger WP-Vorlauf für einen ganzen Tag (0,26 kWh/Tag je K, MD-383 Karte Zeile 19) oder ~4 vermiedene Verdichterstarts (0,15 kWh je Start, MD-383). **Damit lohnt jeder Eingriff, der Abtauungen nachweislich vermeidet, mehr als kleine Vorlauf-Feinjustagen.**
- **Entscheidung „Abtau-vermeidende Fahrweise“ (Schwelle 3 % Heizstrom):** Mit 13 % Gesamtanteil (bei Frost 15–19 % je Tag) klar über der Schwelle → **ja, weiterverfolgen** [wahrscheinlich]. Ansatzpunkt aus den Daten: 35 von 68 Abtauungen kamen ≤ 12 min nach einem Verdichterstart (passt zu `ARGON_Abtauung_nach_Start_Nov2026.md`); ob längere Läufe/weniger Starts diese Abtauungen wirklich vermeiden oder nur verschieben, ist **nicht belegt** (Vermutung).
- **Nicht ändern:** WW-Ladungen erzeugen keine teureren Abtauungen (Entzug ≈ gleich, nur der VL-Sprung wirkt größer). Der VL-Einbruch allein ist kein Grund für Eingriffe.
- **Geld (Annahme, kein Tarif im Projekt geprüft):** bei angenommen 0,25 €/kWh kosten die Abtauungen ≈ 0,74 €/Tag bzw. ≈ 1 €/Tag bei Frost.

## Offen

1. **Volumenstrom 1-min-Wert während der Abtauung** (~40 l/min statt ~34 l/min im Heizen) ist nicht unabhängig geprüft. Ein Kalibrierfehler kürzt sich im Nachheizstrom heraus; Fühlerträgheit/Lage von WP-VL/RL nicht [wahrscheinlich].
2. **Abtauungen bei/nach WW-Ladung (n = 20)** entziehen teils dem Speicher statt dem Heizkreis; Nachheizen dann mit WW-AZ ~3,0 statt 3,83 → je solche Abtauung ~+0,1 kWh el mehr. Nicht eingerechnet (Vermutung, klein).
3. **Neustart nach der Abtau-Sperre (`1539 = 16`, 4–5 min)** kostet vermutlich zusätzlich einen Anlaufverlust (~0,15 kWh, MD-383); nicht eingerechnet → Obergrenze ~0,8 kWh je Abtauung [Vermutung].
4. **Band < −5 °C:** kein voller Tag im Zeitraum; erst mit Dezember/Januar-Daten belegbar.
5. **0..+3 °C:** je Verdichterstunde mehr Abtauungen (0,40) als bei −5..0 °C (0,29) – passt zu „feuchte Luft um 0 °C bereift am stärksten“, aber ohne Außenfeuchte-Fühler nicht prüfbar [Vermutung].
6. **Folgeprüfung:** dieselben Skripte nach 2–3 Wochen Frost erneut laufen lassen (Eingabe: Zeitraum in `cc_abtaukosten_holen_20261203.py`) und Bandwerte mit n ≥ 5 Tagen je Band festschreiben.