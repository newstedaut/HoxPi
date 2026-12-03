# ANALYSE: Gebäudeträgheit UG (Karte 21, Teil „Trägheit“) – 19.11.–03.12.2026

Stand 03.12.2026. Nur lesend. Skript: `C:\Users\user\Claude\Projects\Heizung\HoxPi-Doku\cc_traegheit_20261203.py` (Modi: Pausen, 1490=0-Pausen, Zweiteilung, Verzug, `dump`).
Daten: Volllogger-Kopien `C:\Users\user\Claude\Projects\Heizung\HoxPi-Backups\messdaten\fulllog\2026-11-19.csv.gz` … `2026-12-01.csv.gz`, `2026-12-02.csv`, `2026-12-03.csv` (bis 07:55). 15 Tage, je 288 Zeilen (03.12.: 96), keine Lücken.
Register: 1510 Raum (WZ UG, /10), 1477 außen (int16 /10), 1539 Betriebsart (1 = Heizen, 4 = WW, 8 = Abtauen), 1504 WW-Status, 25611 P_el (/100 kW), 1490 HK1-Soll (/10; 0 = keine HK-Anforderung).
Zählerdifferenzen werden hier **nicht** verwendet, daher war `zaehler_waechter.py` nicht nötig.

## Ergebnis (kurz)
| Größe | Wert | Sicherheit |
|---|---|---|
| Abkühlrate WZ in 2–3-h-Heizpausen nachts (5 saubere Pausen) | 0,07–0,23 K/h, Median **0,18 K/h** bei ΔT innen–außen ≈ 20 K | sicher (gemessen) |
| Abkühlrate je K Differenz | 0,0037–0,0120 K/(h·K), Median **0,0088**, Mittel 0,0082 | wahrscheinlich |
| Zeitkonstante τ (kurzfristig, effektiv, WZ-Fühler) | **≈ 115 h** (Spanne 85–270 h) | wahrscheinlich |
| τ langfristig (8-h-Pause 22./23.10., ANALYSE_Auskuehlung_Heizlast_20261023.md) | ≈ 225 h | wahrscheinlich (n = 1) |
| Speichermasse C = τ · H (H = 144 W/K aus MD-421) | ≈ 16 kWh/K (bis 32 kWh/K mit τ 225 h) | Vermutung |
| Verzug Heizbeginn → Raumminimum (7 saubere Nachtstarts) | 1,2–5,4 h, Median **1,9 h** | wahrscheinlich |
| Verzug Heizbeginn → Raum +0,15 K über Minimum | 2,1–5,9 h, Median **4,9 h** | wahrscheinlich (überschätzt, s. u.) |
| Zulässige Heizpause für ≤ 0,5 K Verlust | bei 0 °C ≈ **2,6 h**, bei −10 °C ≈ 1,8 h, bei +5 °C ≈ 3,4 h (reine Pause; mit Nachlauf nach Neustart ca. 1 h weniger) | wahrscheinlich |

Wichtig: Der WZ-Fühler fällt nicht gleichmäßig, sondern **in Stufen** (z. B. 21.11.: 1 h 45 min flach bei 22,0 °C, dann 0,4 K in 30 min um 00:20–00:50; 30.11.: 0,5 K Abfall 22:25–22:45, danach flach/leicht steigend). Das ist dasselbe Muster wie der „Nachtknick“ in `ANALYSE_1510_Nachtknick_Wiederkehr_20261023.md` (Abbau von Abendgewinnen). Die K/h-Werte sind daher **effektive** Mittel über 2–3 h, kein sauberer Exponentialverlauf [sicher, aus den Rohzeilen].

## Methode
1. **Heizpause** = zusammenhängend 1490 = 0 und 1539 ≠ 1 (keine HK1-Anforderung, kein Heizbetrieb; WW-Ladung zählt als Pause, weil die Heizkreispumpe dann aus ist), Mindestdauer 2 h. Ergebnis: nur 10 solche Pausen in 15 Tagen, alle abends/n [entfernt] 19:55–01:30 außer 24.11. mittags. Die WP heizt bei 0 °C 8–13 h/Tag, längere Pausen gibt es derzeit nicht.
2. **Ausschluss:** Holzofen (1510 > 23 °C in der Pause oder 3 h davor: 20.11., 26.11., 27.11.; 29.11. Anstieg auf 22,9 °C ohne WP), Tagespausen (Sonne), Pausen mit > 30 % WW-Ladung oder Raumanstieg ≥ 0,2 K.
3. **Rate** = (1510 Anfang − 1510 Ende) / Dauer (Endpunkte, da Verlauf stufig); ΔT = Mittel(1510) − Mittel(1477). τ = ΔT / Rate = 1 / (Rate je K). Zusätzlich lineare Regression (Skript, Modus 2) als Gegenprobe.

## Tabelle der Pausen (1490 = 0 und 1539 ≠ 1, ≥ 2 h)
Quelle jeweils Volllogger-Kopie des Tages (`...\fulllog\2026-MM-TT.csv[.gz]`), Zeiten lokal.
| Start | Ende | h | 1510 Anf → Ende | Ta Mittel | ΔT | Rate K/h (Endpunkt) | Rate je K | τ h | Regression K/h | WW-Anteil | genutzt |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 19.11. 22:15 | 20.11. 00:30 | 2,25 | 21,8 → 21,3 | 3,0 | 18,5 | 0,222 | 0,0120 | 83 | 0,150 | 0 | ja |
| 21.11. 22:35 | 22.11. 00:50 | 2,25 | 22,0 → 21,6 | 1,7 | 20,3 | 0,178 | 0,0088 | 114 | 0,116 | 0,07 | ja |
| 22.11. 19:55 | 22.11. 23:55 | 4,00 | 22,0 → 21,8 | 2,3 | 19,9 | – | – | – | 0,087 | 0,31 | nein (WW, Anstieg 22,4) |
| 23.11. 22:10 | 24.11. 00:45 | 2,58 | 22,4 → 21,8 | −0,5 | 22,6 | 0,233 | 0,0103 | 97 | 0,209 | 0 | ja (Start nach Abendanstieg, eher zu hoch) |
| 24.11. 12:05 | 24.11. 14:25 | 2,33 | 22,4 → 22,4 | 1,9 | 20,6 | – | – | – | 0,011 | 0 | nein (Tag/Sonne) |
| 24.11. 21:10 | 24.11. 23:10 | 2,00 | 21,8 → 21,9 | −1,7 | 23,6 | – | – | – | −0,041 | 0,84 | nein (WW) |
| 25.11. 20:35 | 25.11. 23:20 | 2,75 | 21,4 → 21,2 | 1,8 | 19,7 | 0,073 | 0,0037 | 270 | 0,052 | 0 | ja (anfangs Anstieg 21,7) |
| 30.11. 21:35 | 30.11. 23:50 | 2,25 | 21,7 → 21,4 | 0,1 | 21,5 | 0,133 | 0,0062 | 161 | 0,240 | 0 | ja |

Mittel der 5 genutzten: Rate je K = (0,0120 + 0,0088 + 0,0103 + 0,0037 + 0,0062) / 5 = 0,0410 / 5 = **0,0082** → τ ≈ 122 h; Median 0,0088 → τ ≈ 114 h. Mittlere Rate 0,168 K/h, Median 0,178 K/h [wahrscheinlich].

**Selbst nachgerechnet (Rohzeilen gedumpt):** 21.11. 22:35 → 22.11. 00:50, `...\fulllog\2026-11-21.csv.gz` / `2026-11-22.csv.gz`: 1510 = 220 → 216 (×0,1 °C), Δ = 0,4 K in 2,25 h = 0,178 K/h; 1477 2,2 → 1,4 °C, ΔT 20,3 K → 0,178 / 20,3 = 0,00876 K/(h·K) → τ = 114 h. Ebenso 19.11. 22:15 (218) → 20.11. 00:30 (213) geprüft [sicher].

## Tabelle Verzug (Heizstart nach ≥ 1,5 h Pause, ≥ 3 h Heizen in den folgenden 6 h)
Quelle: Skript Modus „Verzug“, Volllogger-Kopien wie oben.
| Heizstart | 1510 Start | Ta | Pause davor h | Heizen in 6 h | Raumminimum | Zeit bis Minimum h | Zeit bis Min + 0,15 K h | genutzt |
|---|---|---|---|---|---|---|---|---|
| 21.11. 01:35 | 21,8 | 3,6 | 3,5 | 3,2 | 21,0 | 5,42 | 5,92 | ja |
| 22.11. 01:10 | 21,5 | 1,9 | 4,8 | 4,3 | 21,2 | 2,75 | 5,25 | ja |
| 23.11. 00:15 | 21,7 | 2,1 | 4,4 | 5,3 | 21,4 | 1,92 | 3,25 | ja |
| 24.11. 01:10 | 21,6 | −0,8 | 3,2 | 5,4 | 21,1 | 3,17 | 4,50 | ja |
| 24.11. 23:40 | 21,8 | −2,0 | 2,6 | 4,8 | 21,5 | 1,25 | 5,25 | ja |
| 25.11. 23:30 | 21,2 | 1,5 | 4,9 | 3,5 | 20,8 | 1,17 | 2,08 | ja |
| 01.12. 00:10 | 21,3 | −0,4 | 2,7 | 4,4 | 21,0 | 1,33 | kein Anstieg in 8 h | ja |
| 7 Tagstarts (24.11.–02.12.) | | | | | | 0,0–4,2 | 0,5–7,9 | nein (Sonne, Personen) |

Median Zeit bis Minimum (7 Werte: 1,17 / 1,25 / 1,33 / 1,92 / 2,75 / 3,17 / 5,42) = **1,9 h**; bis +0,15 K (6 Werte) = (4,50 + 5,25) / 2 = **4,9 h** [wahrscheinlich]. Beide Werte sind eher **zu lang**, weil nachts gleichzeitig der Gewinnabbau („Nachtknick“ 01–04 Uhr) weiterläuft. Der reine Estrich-Verzug liegt vermutlich bei 1–2 h bis zur Trendwende [Vermutung].
Passt zur Karte 21 („Wiederaufheizen 7–10 h“): Nach der Trendwende steigt der Raum bei Dauerlauf nur ~0,15 K/h (z. B. 24.11. 04:50 21,1 → 07:35 21,6 °C, Dauerlauf ~1,9 kW el.) [sicher, Rohzeilen].

## Was bringt uns das
- **Pausendauer für ≤ 0,5 K Raumverlust** (Rate je K 0,0088, Raum 21,5 °C, reine Pause) [wahrscheinlich]:

| Außen | ΔT | Rate | max. Pause |
|---|---|---|---|
| +5 °C | 16,5 K | 0,15 K/h | 3,4 h |
| 0 °C | 21,5 K | 0,19 K/h | 2,6 h |
| −5 °C | 26,5 K | 0,23 K/h | 2,1 h |
| −10 °C | 31,5 K | 0,28 K/h | 1,8 h |
| −15 °C | 36,5 K | 0,32 K/h | 1,6 h |

  Nach dem Neustart fällt der Raum noch ~1–2 h weiter → praktisch ca. 1 h kürzer planen. Mit τ 225 h (Oktober-Messung, ruhige Nacht) wären die Zeiten etwa doppelt so lang – die Spanne ist ehrlich gesagt groß.
- **Nachtabsenkung:** lohnt kaum. 2–3 h Pause kosten schon 0,2–0,6 K, das Zurückholen dauert danach 5–10 h. Die Nächte haben bereits heute 2–3 h Pausen (1490 = 0 ca. 22–01 Uhr, siehe Tabelle) – mehr ist ohne Komfortverlust nicht drin.
- **PV-Verschiebung:** Statt „nachts aus“ besser „tagsüber vorladen“: +0,5 K Raum-Soll 11–16 Uhr, Wärme sitzt dann im Estrich (C ≈ 16 kWh/K → 0,5 K ≈ 8 kWh Wärme ≈ gut 1 h WP-Lauf bei ~7 kW thermisch). Danach darf die Heizung ca. 2,5–3,5 h zusätzlich pausieren. [Vermutung, nicht getestet]
- **Regelung:** Bei 2 h Verzug bis zur Trendwende reagiert die Raumkorrektur der Loxone-Heizkurve zwangsläufig spät – Raumkorrektur nicht zu stark machen (sonst Schwingen) [wahrscheinlich].

## Offen
- Nur 5 brauchbare Pausen, alle 2–3 h lang, Fühlerauflösung 0,1 K → Unsicherheit je Pause ±0,05 K/h. Eine geplante 4–6-h-Pause in einer ofenfreien Nacht bei < 0 °C (nur mit des Betreibers Freigabe) würde τ sauber festlegen.
- 1510 ist der WZ-Fühler (Ofenraum, Abendgewinne). Loxone-Raumregler (Büro, WC UG, Bad) haben **keine** Statistik (Loxone-MCP `control_statistics`: „not chartable“, geprüft 03.12.) – Vergleich mit einem zweiten UG-Raum fehlt.
- Ofenbetrieb nur über Temperaturkriterium erkannt; ein Loxone-Ofen-Nachlauf-Zustand wurde per `control_find` nicht als eigenes Objekt gefunden (nur Licht „Ofen“ im WZ).
- Bedeutung des stufigen Abfalls 22:30 / 00:30 (KWL-Stufe, Licht/TV aus, Personen) unklar [Vermutung].
- OG (HK2 aus) nicht erfasst.