# ANALYSE Karte Nr 5 (Verdichter-Leistungsregelung): Absenksprünge von 1490 > 2 K, 19.11.–03.12.2026

Stand: 03.12.2026 ca. 22:30 MEZ, Claude-Subagent im Auftrag des HoxPi-Orchestrators. **Nur gelesen.** An Anlage, Pi, Loxone, Hoval nichts geändert.
Entscheidungsfrage (Karte `C:\Users\user\Claude\Projects\Heizung\HoxPi-Doku\KARTE_100_Prozent.md`, Zeile 5): Loxone-Absenkrampe in 1-K-Schritten einführen ja/nein.
Vorlauf: `C:\Users\user\Claude\Projects\Heizung\HoxPi-Doku\ARGON_PRUEF_MD-389_20261203.md` (14/18 Stopps bei > 2 K, 0/11 bei 1–2 K, 11.–27.11.), `ANALYSE_F95_1490_Stufen_20261102.md` (Vorbereitungs-Anhebung PrevInc 2 K).

## Kurzantwort
1. **Zeitraum 19.11. 00:00 – 03.12. 22:00 (14,92 Tage): 68 Absenkschritte > 2 K mit Ziel > 0, davon 45 im Heizlauf; 24 davon (53 %) mit Verdichterstopp ≤ 15 min, 14 (31 %) ≤ 5 min.** Grundrate in Heizlauf-Minuten ohne 1490-Änderung: 15,8 % bzw. 7,0 %. Absenkungen 1–2 K: 3/15 (20 %) bzw. 1/15 (7 %) = Grundrate. [sicher, Zählung]
2. **Herkunft:** Die Sprünge sind **keine** Raumkorrektur-Reaktion auf warme Räume und **kein** Betriebsartwechsel. Sie sind Stufenwechsel des Loxone-Vorlauftemperaturreglers, zeitlich gehäuft an Schaltuhrgrenzen (09:25–09:40, 04:00–04:30, 02:30–02:55, 06:55–08:00) – passt zum Ende der Vorbereitungsphase (PrevInc 2 K) aus F95. [wahrscheinlich] Dazu zwei Sonderfälle: Flattern zwischen zwei Werten (26.11. 16:06–16:28, 02.12. 22:03–22:05) [sicher als Daten, Ursache Vermutung] und −6,3-K-Sprünge mittags von ~37 auf ~30,5 °C [Ursache Vermutung].
3. **Kosten je Stopp:** Neustart nach Median **48 min** (n = 24, Spanne 6–164 min). Neustart-Spitze 0–10 min Median ~2,1 kW gegen ~1,86 kW vorher, also normaler Anlauf, **kein** Neustart mit dauerhaft höherer Leistung. [sicher für die Spitze; Dauerleistung nicht ausgewertet]
4. **Rampe 1 K je 5 min hätte ~0,7–1,1 Starts/Tag vermieden** (von 19,4 Starts/Tag gesamt, 4–6 %). [wahrscheinlich, Hochrechnung aus n = 45]

## Quellen und Methode
- Bridge-Log `/home/<user>/bridge_setlog/2026-11.log` und `2026-12.log` (Pi 192.0.2.168, gelesen per `hoxpi_ssh.py "grep -h 'SET reg 1490 ' ..."`), 9.406 SET-Zeilen ab 11.11., im Zeitraum 1.260 Wertwechsel. Kopie: `C:\Users\user\Claude\Projects\Heizung\HoxPi-Doku\_tmp_k5\set1490.txt`.
- Volllogger `~/hoxpi_fulllog/2026-11-18.csv.gz` … `2026-12-03.csv`, Spalten 1477 (AT), 1490, 1510 (Raum), 1525 (WP-VL), 1529 (WEZ-Soll), 19870, 25611 (P_el), Rohwert ×10 bzw. ×100, int16. Kopie `...\_tmp_k5\full.csv`.
- Prometheus `hoval_p_el_kw` 1-min-Raster (`query_range ... step=60`) 18.11.–03.12., Kopie `...\_tmp_k5\pel.csv`. Zeitstempel UTC → MEZ +1 h.
- Skripte `...\_tmp_k5\ana.py`, `...\_tmp_k5\ana2.py`, Ausgabe `...\_tmp_k5\ana2.out`.
- Definitionen: **Lauf** = P_el > 0,3 kW. **Heizlauf** = Lauf 1 min vor und beim Sprung, und weder 1529 ≥ 45 °C noch 1525 ≥ 45 °C (sonst WW-Ladung). Reg 19870 stand im Volllogger durchgehend auf 0 (4.297 Zeilen) und taugt hier nicht zur WW-Erkennung [sicher]. **Stopp** = erste Minute mit P_el ≤ 0,3 innerhalb 15 min nach dem SET.
- Loxone-MCP `control_history` (Raumregler, Klimacontroller): Ringpuffer reicht nur bis 03.12. ca. 19:00 MEZ, deckt keinen der Sprünge ab. Klimacontroller UG hat kein Aktivitätslog.

## 1. Woher kommen die großen Absenkschritte?

### Zählung (19.11. 00:00 – 03.12. 22:00, Bridge-Log)
| Klasse | n | Quelle |
|---|---|---|
| Wertwechsel 1490 gesamt | 1.260 | set1490.txt |
| Absenkung < 1 K | 512 | dto. |
| Absenkung 1–2 K | 18 (15 im Heizlauf) | dto. |
| **Absenkung > 2 K, Ziel > 0** | **68 (45 im Heizlauf)** | dto. |
| Sprung auf 0 (Klimacontroller ohne Anforderung, eigene Klasse) | 30 | dto. |
Verteilung der > 2-K-Schritte (gerundet): −2 K 24×, −3 K 18×, −4 K 16×, −5 K 4×, −6 K 6× [sicher]. Typischer Schritt: −2,4 bis −2,6 K, Ziel 30,5–31,5 °C, z. B. `33,9 → 31,4` [sicher].

### Tagesprofil (> 2 K, n = 68, Stunde MEZ)
`01:1 02:4 04:5 05:2 06:2 07:5 08:3 09:9 11:2 12:3 14:2 15:4 16:7 17:1 18:2 19:5 20:4 21:2 22:3 23:2` [sicher, ana.py].
Fenster: 09:25–09:40 **9×** (19.11. 09:30:30, 20.11. 09:34:05, 22.11. 09:27:20, 23.11. 09:31:36, 25.11. 09:30:56, 27.11. 09:30:58, 29.11. 09:31:10, 02.12. 09:32:01, 03.12. 09:32:10); 15:55–16:30 8× (davon 6 aus einer Flatter-Episode 26.11.); 06:55–08:00 5×; 02:30–02:55 4×; 04:00–04:30 4× (27.11. 04:24:52, 29.11. 04:21:08, 02.12. 04:22:02, 03.12. 04:08:06). 30 von 68 Schritten liegen in rund 2,5 h des Tages (≈ 10 % der Zeit) [sicher als Zählung].

### Hypothesenprüfung
| Hypothese | Befund | Einstufung |
|---|---|---|
| Raumkorrektur, weil 1510 ≥ Soll | 1510 beim Sprung Median **21,6 °C** (n = 68), in allen Heizlauf-5-min-Zeilen Median **21,5 °C** (P25 21,3 / P75 21,8). Kein Unterschied. | Hypothese **verworfen** [wahrscheinlich; 1510 ist nur ein Raum (UG), andere Räume nicht geprüft] |
| Außentemperatur-Sprung | 1477 beim Sprung Median −0,9 °C, gesamt −0,1 °C; 1477 ändert sich in 5 min um ≤ 0,1 K. | verworfen [sicher] |
| Klimacontroller/Betriebsartwechsel | Diese Wechsel schreiben **0** (30 Fälle, eigene Klasse, siehe `ANALYSE_1490_Null_Volllogger_20261031.md`). Die 68 Schritte gehen auf 26–34 °C, nicht auf 0. | verworfen für die > 2-K-Klasse [sicher] |
| Nachtabsenkung / Schaltuhr-Zeitpunkt (Ende Vorbereitungsphase, PrevInc 2 K) | Häufung 09:30 deckt sich mit Schaltuhr Technikraum/Büro Komfort ab 09:30 (F95: `Fam Betreiber UMBAU.Loxone` Z. 10346 ff., Z. 7136 ff.). Schrittgröße −2,4…−2,6 K ≈ 2 K PrevInc × Kurvenfaktor. | **wahrscheinlich** für 09:30 und 07:xx; für 02:30–02:55 und 04:00–04:30 nur [Vermutung] (welcher Raum dort Vorbereitung beendet, ungeprüft) |

### Wann stoppt er, wann nicht (Abstand WP-VL zum neuen Soll)
Stopp-Fälle haben fast immer 1525 ≈ 39–40 °C bei neuem 1490 ≈ 30,7–31,4 (+3 K Überhöhung → WEZ-Soll ≈ 34): Abstand **≥ ~5 K** (z. B. 03.12. 04:08:06, 1525 = 40,0; 02.12. 04:22:02, 1525 = 39,5; 01.12. 02:48:48, 1525 = 39,0). Laufende Fälle hatten 1525 33,5–38,5 °C, Abstand ≤ ~4 K (z. B. 03.12. 09:32:10: 1525 = 38,5, neu 31,5 → ≈ 4,0 K, kein Stopp; 02.12. 22:03:03: 1525 = 34,5, neu 29,8 → ≈ 1,7 K, kein Stopp). Deckt sich mit MD-389 (≥ ~5 K Stopp). [wahrscheinlich; Abstand aus 5-min-Raster, nicht exakt]
**Hinweis zum Beispiel aus dem Auftrag:** Der Sprung 02.12. 22:03:03 (33,6 → 29,8) hat laut P_el **keinen** Stopp ausgelöst (P_el vorher 2,94 kW, ≤ 15 min durchgehend > 0,3 kW) [sicher, pel.csv].

## 2. Was kostet ein Stopp?
| Größe | Wert | Quelle |
|---|---|---|
| Stopps nach > 2-K-Absenkung im Heizlauf | 24 von 45 (≤ 15 min), 14 von 45 (≤ 5 min); Stopp-Minute Median 3–4 (n = 24, 8 × bei 1–2 min) | ana2.out |
| Zeit bis Neustart | **Median 48 min** (n = 24), Spanne 6–164 min; nur Heiz-Neustarts (n = 22) Median 51 min | ana2.out |
| Neustart-Art | 22 × Heizen, 2 × direkt WW (23.11. 18:00:37 nach 6 min, 29.11. 09:31:10 nach 25 min) | ana2.out |
| Leistung vor Sprung | Median ~1,86 kW (Minimum-Modulation) | pel.csv |
| Spitze 0–10 min nach Neustart | Median ~2,10 kW; 18 von 22 Heiz-Neustarts ≤ 2,8 kW; 3 Ausreißer 3,8–5,4 kW (24.11. 21:00:45 → 4,43; 28.11. 18:00:32 → 5,38; 02.12. 09:32:01 → 3,82) | pel.csv |
| Heizläufe gesamt (Vergleich) | 257 Heizstarts, Laufdauer Median 37 min | ana2.out |
| Starts gesamt | 290 in 14,92 Tagen = **19,4/Tag** | pel.csv |
Bewertung: Der Stopp kostet **einen zusätzlichen Start und ~50 min Pause**; der Neustart läuft mit der normalen Anlaufspitze (+0,2–0,3 kW für einige Minuten), nicht mit dauerhaft höherer Leistung [sicher für die Spitze; ob die 3 Ausreißer WW, Abtauung oder echte Mehrleistung sind: Vermutung, nicht geprüft]. Die Wärme wird nicht „verloren“, sie wird später nachgeholt; der Schaden ist der Zusatzstart (Anlaufverlust, Verschleiß) [wahrscheinlich]. Laut Projektbasis sind ~3.000 Starts/Jahr bauartbedingt unkritisch.

## 3. Größenordnung: Was hätte eine 1-K-Rampe (max. 1 K je 5 min) vermieden?
- Stopps nach > 2 K im Heizlauf: 24 (≤ 15 min). Erwartet bei Grundrate 15,8 %: 0,158 × 45 = 7,1. **Überschuss ≈ 17 Stopps / 14,92 Tage = 1,1/Tag.** [sicher als Rechnung]
- Enges Fenster ≤ 5 min: 14 gegen 0,070 × 45 = 3,2 → **Überschuss ≈ 11 / 14,92 Tage = 0,7/Tag.** [sicher als Rechnung]
- Mit Rampe läge jeder Teilschritt ≤ 1 K; 1–2-K-Schritte zeigten 20 % / 7 % Stopps = Grundrate (n = 15). Annahme: die Rampe senkt die Stopp-Rate auf Grundrate [wahrscheinlich; n klein, und der WP-VL fällt in 10–15 min Rampe auch nur teilweise nach].
- Abzug: 3 der 24 Stopps stammen aus der einen Flatter-Episode 26.11. 16:19–16:28; eine Rampe würde dort helfen, aber die eigentliche Korrektur wäre das Flattern selbst [Vermutung].
- **Ergebnis: ~0,7–1,1 vermiedene Starts/Tag**, das sind 4–6 % der 19,4 Starts/Tag bzw. 4–6 % der 17,2 Heizstarts/Tag. Hochgerechnet auf ~150 Heiztage ≈ 100–165 Starts/Saison [Vermutung, Extrapolation aus 15 Tagen bei −5…+4 °C]. Passt zu MD-389 (0,8/Tag).

## Stichproben (roh)
1. Stopp-Fall 03.12.2026 04:08:06 MEZ:
   - Bridge-Log `/home/<user>/bridge_setlog/2026-12.log`:
     `2026-12-03T04:03:31+01:00 hoval-pi python[1291633]: 2026-12-03 04:03:31,473 INFO SET reg 1490 (Flow setpoint constant req. heating) <- 339 (raw)`
     `2026-12-03T04:08:06+01:00 hoval-pi python[1291633]: 2026-12-03 04:08:06,614 INFO SET reg 1490 (Flow setpoint constant req. heating) <- 314 (raw)`
   - Volllogger `~/hoxpi_fulllog/2026-12-03.csv` (Spalten zeit,1477,1490,1510,1525,1529,25611):
     `2026-12-03 04:05:02,65496,339,215,400,355,188` → `2026-12-03 04:10:02,65496,314,215,370,0,0`
   - Prometheus `hoval_p_el_kw` (UTC 03:05–03:09 = 04:05–04:09 MEZ): `1.88, 1.89, 1.88, 1.89, 1.89`, ab 03:10 UTC (04:10 MEZ) `0`. Neustart 05:10 MEZ (+62 min, ana2.out).
2. Kein-Stopp-Fall 02.12.2026 22:03:03 MEZ (Auftragsbeispiel):
     `2026-12-02T22:03:03+01:00 hoval-pi python[1291633]: 2026-12-02 22:03:03,353 INFO SET reg 1490 (Flow setpoint constant req. heating) <- 298 (raw)`
     `2026-12-02T22:04:58+01:00 hoval-pi python[1291633]: 2026-12-02 22:04:58,330 INFO SET reg 1490 (Flow setpoint constant req. heating) <- 331 (raw)`
     `2026-12-02T22:05:14+01:00 hoval-pi python[1291633]: 2026-12-02 22:05:14,416 INFO SET reg 1490 (Flow setpoint constant req. heating) <- 298 (raw)`
   P_el vorher 2,94 kW, kein Wert ≤ 0,3 kW bis 22:18 (pel.csv); 1525 = 34,5 °C (Volllogger 22:00).

## Was bringt uns das
- Die Entscheidung „Absenkrampe ja/nein“ hat jetzt eine Zahl: **~1 Start/Tag weniger (4–6 %)**, sonst nichts – kein Effizienzgewinn, keine höhere Neustartleistung zu vermeiden [wahrscheinlich].
- Die Ursache sitzt an wenigen, festen Uhrzeiten (v. a. 09:30, 04:00–04:30, 02:30–02:55). Statt einer allgemeinen Rampe kann man auch die Quelle entschärfen (PrevInc 2 → 1 K oder 0, siehe F95) – das würde dieselben Stopps vermeiden, ohne neue Loxone-Logik [Vermutung, ungetestet].
- Das Flattern 26.11./02.12. ist ein eigener kleiner Fehler in der Loxone-Kette, unabhängig von der Rampe [Vermutung zur Ursache].

## Vorschlag (nicht umgesetzt, Entscheidung Betreiber)
1. **Rampe: ja, aber niedrige Priorität.** Nur beim Absenken, max. 1 K je 5 min, Anheben unverändert (MD-389: Anheben stoppt nie). Umsetzung erst nach Backup und Skill `loxone-xml-umbau`; Baustein z. B. [Rampe](https://www.loxone.com/dede/kb/rampe/) bzw. Formel vor dem AMQ 1490. Rückweg: Baustein überbrücken.
2. **Alternative (einfacher):** `PrevInc` im [Vorlauftemperaturregler](https://www.loxone.com/dede/kb/vorlauftemperaturregler/) (Projektdatei Z. 13225) von 2 auf 1 K. Rückweg: 2. Risiko: Räume erreichen Komfort später.
3. Erfolgskriterium (rücklesen, 14 Tage): Stopps ≤ 15 min nach Absenkung im Heizlauf auf Grundrate (~16 %), Starts/Tag −0,7…−1,1 bei vergleichbarer AT.

## Offen
- Welcher Raum beendet um 02:30–02:55 und 04:00–04:30 die Vorbereitungsphase? Loxone-`control_history` reicht nur ~20 Einträge (03.12. ab ~19:00 MEZ); Prüfweg: 04.12. 04:00–04:30 und 09:25–09:40 `control_state` prepareState aller Raumregler lesen (nur lesen).
- Ursache des Flatterns 26.11. 16:03–16:30 und 02.12. 22:03–22:05 (zwei Schreiber auf AMQ 1490?) – Loxone-Config ansehen.
- Ursache der −6,3-K-Mittagssprünge (36,5–37,3 → ~30,5).
- Die 3 Neustart-Ausreißer 3,8–5,4 kW (WW, Abtauung oder Mehrleistung?).
- Raumtemperatur nur 1510 (UG) geprüft; Bad/Technikraum-Ist nicht im Volllogger.
- Abstandsschwelle ~5 K nur aus 5-min-Raster; exakter mit 1-min-1525 aus Prometheus.

Rohdaten/Skripte: `C:\Users\user\Claude\Projects\Heizung\HoxPi-Doku\_tmp_k5\` (set1490.txt, full.csv, pel.csv, ana.py, ana2.py, ana2.out, ctx.py, fetch_pel.py).