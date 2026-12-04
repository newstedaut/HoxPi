# ANALYSE Karte 3 – Totzone 0,3 K für HK1-Soll Reg 1490 – VORAB (03.12.2026)

Karte: `KARTE_100_Prozent.md` Nr 3 „Heizen: Freigabe + Vorlaufsoll“
Entscheidung: „Loxone-Totzone 0,3 K für 1490 behalten ja/nein“
Vergleich: **02.12.2026 10:00–22:00** (ohne Totzone) gegen **03.12.2026 10:00–22:00** (Totzone aktiv seit 03.12. 09:58)
Erstellt: 03.12.2026 ca. 22:10, nur lesend (keine Register, keine Loxone-Änderung). Abnahme: 04.12.2026 06:53.

## Kurzfazit

- [sicher] Schreibungen 1490 im Fenster: **224 → 144** (roh), **45 → 2** Wertänderungen (ohne identische Folgewerte).
- [sicher] Seit 09:58 steht 1490 durchgehend auf **31,2 °C (raw 312)** – 131 Schreibungen im 5-min-Takt mit identischem Wert, dann 20:54:18 Sprung auf **0**.
- [sicher] Verdichterbild praktisch gleich: Heizstarts 5(+1 offen) → 5, Heiz-Laufzeit 252 → 247 min, E_el 19,4 → 18,7 kWh bei 0,6 K wärmerer Außentemperatur.
- [wahrscheinlich] **Die Totzone hält den Wert fest statt ihn zu glätten** („Hand-Modus Echo“ rastet ein): 11 h exakt 31,2 °C, obwohl am Vortag im selben Fenster 30,4–36,7 °C geschrieben wurden, die Außentemperatur um 4,7 K schwankte und der Raum bis 23,4 °C stieg.
- **Einstufung: Totzone in dieser Form NICHT abnehmen** (Schreiblast-Ziel erreicht, aber Regelfunktion vermutlich ausgehebelt). Morgen 06:53 nur abnehmen, wenn sich 1490 über Nacht/Morgen mindestens einmal auf einen Wert ≠ 31,2 und ≠ 0 bewegt hat und der Loxone-Rechenwert dazu passt.

## Quellen

| Kürzel | Quelle | Stand |
|---|---|---|
| Q1 | Pi `/home/<user>/bridge_setlog/2026-12.log`, `grep -E '^2026-12-0[23]T' … | grep 'SET reg 1490'` (771 Zeilen 02.+03.12.) | Datei mtime 03.12. 21:55 |
| Q2 | Pi `grep -c "^<tag>T.*SET reg 1490" …` (Tageszähler, 0-Zähler) | 03.12. ca. 22:00 |
| Q3 | Prometheus am Pi `localhost:9090/api/v1/query_range`, step 30 s, 10:00–22:00 +01:00, Metriken `hoval_p_el_kw` (25611), `hoval_wez_status` (1539), `hoval_ww_status` (1504), `hoval_uka`, `hoval_modulation_pct`, `hoval_aussentemp_c` (1477), `hoval_raum_ist_c` | Abfrage 03.12. ca. 22:05 |
| Q4 | Volllogger `~/hoxpi_fulllog/2026-12-02.csv` / `2026-12-03.csv`, Spalten zeit,1477,1490,1504,1510,1539,25611 (`cut -d, -f1,2,15,29,35,64,363`), 5 min, ×10 | je 144 Zeilen im Fenster |
| Q5 | Loxone-MCP `control_state` „HK1 Vorlauf soll (Loxone)“ 21fab011-0173-… und „HK1 Vorlauf soll (Hoval)“ 21fab00c-0088-… | 03.12. 21:02 UTC = 22:02 |

Auswerteskripte (Windows, nur lesend): `C:\Users\user\Claude\Projects\Heizung\HoxPi-Doku\_tmp_k3\ana.py`, `ana2.py`, `prom.py`; Rohdaten daneben (`set1490.txt`, `fl.txt`, `prom.json`).

## 1. Schreibungen `SET reg 1490` (Q1)

| Stunde | 02.12. roh | 02.12. Wertänderungen | 03.12. roh | 03.12. Wertänderungen |
|---|---|---|---|---|
| 10 | 17 | 4 | 12 | 1 (erste Zeile im Fenster, 312) |
| 11 | 17 | 4 | 12 | 0 |
| 12 | 20 | 4 | 12 | 0 |
| 13 | 16 | 3 | 12 | 0 |
| 14 | 16 | 1 | 12 | 0 |
| 15 | 23 | 10 | 12 | 0 |
| 16 | 21 | 3 | 12 | 0 |
| 17 | 18 | 3 | 12 | 0 |
| 18 | 19 | 5 | 12 | 0 |
| 19 | 16 | 4 | 12 | 0 |
| 20 | 17 | 2 | 13 | 1 (20:54:18 → 0) |
| 21 | 24 | 2 | 11 | 0 |
| **Summe** | **224** | **45** | **144** | **2** |

- [sicher] 03.12. = exakt 12 Schreibungen/h → reiner 5-min-Herzschlag (z. B. 10:03:13, 10:08:13, 10:13:13 …), keine ereignisgetriebenen Schreibungen mehr (Q1).
- [sicher] Ganzer Tag (Q2): 26.11. 432, 27.11. 450, 28.11. 485, 29.11. 437, 30.11. 430, 01.12. 437, 02.12. 438, **03.12. 334** (bis 21:59, Umstellung 09:58 mitten im Tag). Die Basis „~443/Tag“ passt.
- [wahrscheinlich] Untergrenze mit Totzone ist der Herzschlag: 288/Tag. Weniger geht nur, wenn auch der Herzschlag entfällt (der ist aber als Watchdog sinnvoll).

## 2. Sprünge zwischen aufeinanderfolgenden Schreibwerten (Q1, dedupliziert)

| | 02.12. | 03.12. |
|---|---|---|
| Wertänderungen (Paare) | 44 | 1 |
| Sprünge > 1 K | 5 | 1 (nur der Sprung auf 0) |
| Sprünge > 2 K | 4 | 1 (nur der Sprung auf 0) |
| größter Sprung ohne 0-Werte | 6,3 K (13:51:43 30,4 → 13:55:03 36,7; 15:11:04 36,8 → 15:13:59 30,5) | – |
| weitere | 2,5 K (19:01 33,5 → 19:25 31,0; 19:42 31,0 → 20:08 33,5), 1,9 K | – |
| Schrittweite häufigste | 0,1 K (36×) | – |
| Wertebereich (>0) | 30,4–36,7 °C, Mittel 32,08 °C (Q4) | **31,2–31,2 °C** (131 Q4-Zeilen) |

- [sicher] 02.12.: 36 der 44 Änderungen sind 0,1-K-Zittern – genau das, was die Totzone wegfiltern soll.
- [Vermutung] Die 6,3-K-Sprünge 13:55/15:13 am 02.12. sind eine Überhöhung während/nach WW-Ladung bzw. Smart-Grid-Logik in Loxone (zeitlich nahe WW-Lauf 13:17–14:53), nicht die Heizkurve – Loxone-Logik dazu nicht geprüft. Am 03.12. kam bei WW-Läufen (14:13, 15:27, 19:19) **keine** solche Überhöhung mehr durch.
- [sicher] Sprung auf 0 (03.12. 20:54:18) ist kein Totzonen-Effekt: 0-Schreibungen gab es abends auch an allen Vortagen (26.11. 16×, 29.11. 40×, 30.11. 35×, 01.12. 17×, Q2) → [wahrscheinlich] Freigabe-/Heizgrenzenlogik in Loxone. Loxone-Rechenwert „HK1 Vorlauf soll (Loxone)“ stand 22:02 auf 13,52 °C, „HK1 Vorlauf soll (Hoval)“ auf 0 (Q5).

## 3. Verdichter im Fenster (Q3, P_el > 0,15 kW = läuft, 30-s-Raster)

| | 02.12. | 03.12. |
|---|---|---|
| Starts gesamt | 14 | 11 |
| davon Heizen (1539 = 1) | 5 (+1 Start 21:41, Lauf über 22:00 hinaus) | 5 |
| davon WW (1539 = 4 / 1504 = 1) | 4 | 3 |
| davon Kurzläufe Status 8 (5–8 min, Modulation 65 %) | 4 | 3 |
| Heiz-Laufzeit (Status 1) | 252 min (+ offen) | 247 min |
| mittlere Heiz-Lauflänge | 50 min | 49 min |
| WW-Laufzeit | 232 min | 212 min |
| E_el (Integral P_el) | 19,36 kWh | 18,74 kWh |
| Außentemp. 1477 Mittel (Q3 / Q4) | −1,70 / −1,68 °C (min −4,3, max 0,3) | −1,10 / −1,08 °C (min −3,3, max 1,4) |

Heizläufe 02.12.: 10:03–11:45, 12:37–13:05, 15:13–16:06, 17:16–18:18, 21:22–21:29 (+21:41 offen).
Heizläufe 03.12.: 10:31–11:45, 12:31–13:15, 16:22–18:08, 18:55–19:05, 21:28–21:41.

- [sicher] Anzahl Heizstarts und Heiz-Laufzeit sind praktisch gleich; Außentemperatur 0,6 K wärmer am 03.12. → Vergleich fair genug für eine Vorab-Aussage.
- [Vermutung] Status 8 nach Läufen mit 65 % Modulation = Abtauung; zählt nicht als Taktung durch 1490.
- [sicher] Die Totzone hat die Taktung **weder verbessert noch verschlechtert** – erwartbar, weil die WP auf 0,1-K-Zittern ohnehin nicht reagiert (Hoval +3 K Überhöhung, Hysterese).

## 4. Raumtemperatur 1510 (Q3 und Q4 übereinstimmend)

| | 02.12. | 03.12. |
|---|---|---|
| min | 21,0 °C | 21,7 °C |
| max | 22,6 °C | **23,4 °C** |
| Mittel | 22,03 °C | 22,49 °C |
| Stundenmittel 12–14 h | 22,2 / 22,3 / 22,4 | 23,0 / 23,3 / 23,1 |

- [sicher] 03.12. im Mittel 0,46 K wärmer, Spitze 23,4 °C um 13 h.
- [Vermutung] Mitursache Sonne/Holzofen – nicht geprüft. Aber: Bei 23,4 °C Raum hätte die Loxone-Raumkorrektur das Soll senken müssen; 1490 blieb trotzdem 31,2 °C.

## 5. Hauptbefund: 1490 eingefroren auf 31,2 °C

- [sicher] Letzte Wertänderungen vor/um die Umstellung (Q1): 09:47:08 313 → 09:52:42 312; ab 09:52:42 bis 20:53:23 nur noch 312.
- [sicher] Volllogger-Rücklesung 1490 (Q4): 131 von 144 Zeilen = 312, Rest = 0 (ab 20:55). Die Hoval hat also tatsächlich 11 h lang 31,2 °C bekommen.
- [wahrscheinlich] Eine korrekte 0,3-K-Totzone hätte bei 4,7 K Außentemperatur-Spanne und 1,7 K Raum-Spanne mehrere Nachführungen erzeugt (Vortag: Bereich 30,4–33,6 °C ohne WW-Spitzen). Dass es exakt **null** gab, passt zu einem Einrasten des „Hand-Modus Echo“ (Vergleich gegen den eigenen Ausgang statt gegen den zuletzt geschriebenen Wert, oder Echo-Eingang = Ausgang).
- [Vermutung] Gegenhypothese: Der Loxone-Rechenwert lag tatsächlich 11 h innerhalb 31,2 ± 0,3 K. Nicht belegbar, weil „HK1 Vorlauf soll (Loxone)“ keine Statistik hat (Q5: `control_statistics` → „isn't chartable“) und der MCP-Verlauf leer ist. Der Sprung des Rechenwerts auf 13,5 °C um 22:02 zeigt aber, dass er sich bewegt.

## Was bringt uns das

- [sicher] Schreiblast-Ziel erreicht: −36 % Schreibungen roh, −96 % Wertänderungen; Hoval/CAN wird nicht mehr mit 0,1-K-Zittern beschickt.
- [sicher] Kein messbarer Nutzen bei Verdichterstarts (5 → 5 Heizstarts) – der war auch nicht zu erwarten.
- [wahrscheinlich] Nebenwirkung: Das Heizungssoll folgt Außentemperatur und Raumkorrektur nicht mehr. Heute unkritisch (Raum eher zu warm, 23,4 °C), bei Kälteeinbruch aber Risiko „zu kalt“, weil 1490 nicht steigt.
- **Vorschlag (kein Umbau, nur Entscheidungsvorlage):**
  1. Totzone **nicht** in der jetzigen Form abnehmen, bevor belegt ist, dass sie nachführt.
  2. Prüfen im Loxone-Projekt: Totzonenvergleich muss gegen den **zuletzt gesendeten** Wert laufen (Speicherbaustein/Analogspeicher mit Trigger bei Überschreitung), Eingang = ungefilterter Rechenwert „HK1 Vorlauf soll (Loxone)“. Doku Formel: https://www.loxone.com/dede/kb/formel/ , Analogspeicher: https://www.loxone.com/dede/kb/analogspeicher/
  3. Alternativ sicherer: statt Totzone den Rechenwert auf 0,5 K runden (Formel `ROUND(x*2)/2`) – kein Gedächtnis, kann nicht einrasten, Zittern 0,1 K verschwindet ebenso.
  4. Für die Abnahme einen schreibfreien Beleg einbauen: Loxone-Rechenwert per Statistik aufzeichnen (Merker mit Statistik), damit „Rechenwert vs. gesendet“ vergleichbar ist.

## Offen

- [offen] Verlauf des Loxone-Rechenwerts 09:58–20:54 (keine Statistik vorhanden) → ohne ihn bleibt „eingefroren“ [wahrscheinlich], nicht [sicher].
- [offen] Bedeutung WEZ-Status 8 (Abtauung?) – Hoval-Datenpunktliste im Vault prüfen.
- [offen] Ursache der 36,6–36,8-°C-Spitzen am 02.12. 13:55–15:11 (WW-/SG-Überhöhung in Loxone?) – Einstufung oben nur [Vermutung].
- [offen] Nacht 03./04.12.: Sobald Loxone die Freigabe wieder gibt, muss 1490 einen neuen Wert ≠ 31,2 bekommen. Für die Abnahme 06:53 prüfen: `grep '^2026-12-04T0[0-6].*SET reg 1490' /home/<user>/bridge_setlog/2026-12.log | awk '{print $NF, $(NF-1)}' | uniq -c`.
- [offen] Raum 23,4 °C um 13 h: Sonne/Ofen nicht geprüft.

## Stichproben (roh)

Q1, 02.12. (ohne Totzone, Wert wechselt laufend):
```
2026-12-02T10:00:44+01:00 hoval-pi python[1094399]: 2026-12-02 10:00:44,054 INFO SET reg 1490 (Flow setpoint constant req. heating) <- 317 (raw)
```
Q1, 03.12. (mit Totzone, 5-min-Herzschlag, Wert fest 312):
```
2026-12-03T10:03:13+01:00 hoval-pi python[1291633]: 2026-12-03 10:03:13,111 INFO SET reg 1490 (Flow setpoint constant req. heating) <- 312 (raw)
```
Q1, 03.12. (Freigabe weg):
```
2026-12-03T21:54:19+01:00 hoval-pi python[1291633]: 2026-12-03 21:54:19,306 INFO SET reg 1490 (Flow setpoint constant req. heating) <- 0 (raw)
```
Q4, Volllogger (zeit,1477,1490,1504,1510,1539,25611):
```
2026-12-02 10:00:02,65493,317,0,210,16,0
2026-12-03 10:00:02,65503,312,0,222,0,0
```